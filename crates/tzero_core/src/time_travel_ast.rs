// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Toprak Ahmet Aydoğmuş (Siber Akademi)

//! Time-Travel AST Snapshots (Copy-on-Write Delta Branching).
//! Allows multiple parallel agents to experiment on isolated delta layers without
//! mutating the base AST graph or disk files until `commit_mutation`, while
//! failing branches drop cleanly with zero I/O via `rollback_branch`.

use std::collections::HashMap;
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum BranchStatus {
    Open,
    Committed,
    RolledBack,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CoWBranch {
    pub branch_id: String,
    pub agent_id: String,
    pub base_revision: u64,
    pub status: BranchStatus,
    pub deltas: HashMap<String, String>,
    pub checkpoints: Vec<HashMap<String, String>>,
    pub notes: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CommitOutcome {
    pub committed: bool,
    pub branch_id: String,
    pub new_revision: u64,
    pub conflict_modules: Vec<String>,
    pub merged_modules: Vec<String>,
    pub message: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BranchDiffItem {
    pub module_path: String,
    pub base_lines: usize,
    pub branch_lines: usize,
    pub line_delta: isize,
}

#[derive(Debug, Clone, Default)]
pub struct TimeTravelAstStore {
    revision: u64,
    base_modules: HashMap<String, String>,
    module_revisions: HashMap<String, u64>,
    branches: HashMap<String, CoWBranch>,
}

impl TimeTravelAstStore {
    pub fn new(initial_modules: HashMap<String, String>) -> Self {
        let module_revisions = initial_modules.keys().map(|k| (k.clone(), 0u64)).collect();
        Self {
            revision: 0,
            base_modules: initial_modules,
            module_revisions,
            branches: HashMap::new(),
        }
    }

    pub fn current_revision(&self) -> u64 {
        self.revision
    }

    pub fn create_branch(&mut self, branch_id: &str, agent_id: &str) -> Result<CoWBranch, String> {
        if self.branches.contains_key(branch_id) {
            return Err(format!("Branch '{branch_id}' already exists."));
        }
        let branch = CoWBranch {
            branch_id: branch_id.to_string(),
            agent_id: agent_id.to_string(),
            base_revision: self.revision,
            status: BranchStatus::Open,
            deltas: HashMap::new(),
            checkpoints: vec![HashMap::new()],
            notes: Vec::new(),
        };
        self.branches.insert(branch_id.to_string(), branch.clone());
        Ok(branch)
    }

    pub fn mutate_plan(
        &mut self,
        branch_id: &str,
        module_path: &str,
        proposed_source: &str,
        note: &str,
    ) -> Result<usize, String> {
        let br = self
            .branches
            .get_mut(branch_id)
            .ok_or_else(|| format!("Unknown branch '{branch_id}'."))?;
        if br.status != BranchStatus::Open {
            return Err(format!("Branch '{branch_id}' is not Open."));
        }
        br.deltas.insert(module_path.to_string(), proposed_source.to_string());
        let snapshot = br.deltas.clone();
        br.checkpoints.push(snapshot);
        if !note.trim().is_empty() {
            br.notes.push(format!("{module_path}: {}", note.trim()));
        }
        Ok(br.deltas.len())
    }

    pub fn inspect_branch_view(&self, branch_id: &str, module_path: &str) -> Option<&str> {
        if let Some(br) = self.branches.get(branch_id) {
            if let Some(delta) = br.deltas.get(module_path) {
                return Some(delta.as_str());
            }
        }
        self.base_modules.get(module_path).map(|s| s.as_str())
    }

    pub fn diff_branch(&self, branch_id: &str) -> Result<Vec<BranchDiffItem>, String> {
        let br = self
            .branches
            .get(branch_id)
            .ok_or_else(|| format!("Unknown branch '{branch_id}'."))?;
        let mut items = Vec::with_capacity(br.deltas.len());
        for (path, next_src) in &br.deltas {
            let base_lines = self.base_modules.get(path).map(|s| s.lines().count()).unwrap_or(0);
            let branch_lines = next_src.lines().count();
            items.push(BranchDiffItem {
                module_path: path.clone(),
                base_lines,
                branch_lines,
                line_delta: branch_lines as isize - base_lines as isize,
            });
        }
        items.sort_by(|a, b| a.module_path.cmp(&b.module_path));
        Ok(items)
    }

    pub fn commit_mutation(&mut self, branch_id: &str) -> Result<CommitOutcome, String> {
        let br = self
            .branches
            .get(branch_id)
            .ok_or_else(|| format!("Unknown branch '{branch_id}'."))?
            .clone();
        if br.status != BranchStatus::Open {
            return Err(format!("Branch '{branch_id}' is already finalized."));
        }

        let mut conflicts = Vec::new();
        for path in br.deltas.keys() {
            let mod_rev = self.module_revisions.get(path).copied().unwrap_or(0);
            if mod_rev > br.base_revision {
                conflicts.push(path.clone());
            }
        }
        conflicts.sort();
        if !conflicts.is_empty() {
            return Ok(CommitOutcome {
                committed: false,
                branch_id: branch_id.to_string(),
                new_revision: self.revision,
                conflict_modules: conflicts.clone(),
                merged_modules: Vec::new(),
                message: format!(
                    "CoW conflict on {:?}: module modified after branch base revision {}.",
                    conflicts, br.base_revision
                ),
            });
        }

        self.revision += 1;
        let mut merged = Vec::with_capacity(br.deltas.len());
        for (path, src) in &br.deltas {
            self.base_modules.insert(path.clone(), src.clone());
            self.module_revisions.insert(path.clone(), self.revision);
            merged.push(path.clone());
        }
        merged.sort();
        if let Some(slot) = self.branches.get_mut(branch_id) {
            slot.status = BranchStatus::Committed;
        }

        Ok(CommitOutcome {
            committed: true,
            branch_id: branch_id.to_string(),
            new_revision: self.revision,
            conflict_modules: Vec::new(),
            merged_modules: merged,
            message: format!("Committed CoW branch '{branch_id}' -> revision {}.", self.revision),
        })
    }

    pub fn rollback_branch(&mut self, branch_id: &str) -> Result<usize, String> {
        let br = self
            .branches
            .get_mut(branch_id)
            .ok_or_else(|| format!("Unknown branch '{branch_id}'."))?;
        let dropped = br.deltas.len();
        br.deltas.clear();
        br.status = BranchStatus::RolledBack;
        Ok(dropped)
    }

    pub fn rewind_steps(&mut self, branch_id: &str, steps_back: usize) -> Result<usize, String> {
        let br = self
            .branches
            .get_mut(branch_id)
            .ok_or_else(|| format!("Unknown branch '{branch_id}'."))?;
        if br.status != BranchStatus::Open {
            return Err(format!("Branch '{branch_id}' is not Open."));
        }
        let target_idx = br.checkpoints.len().saturating_sub(1 + steps_back);
        if let Some(prev) = br.checkpoints.get(target_idx).cloned() {
            br.deltas = prev;
            br.checkpoints.truncate(target_idx + 1);
        }
        Ok(br.deltas.len())
    }

    pub fn three_way_merge_branches(
        &mut self,
        branch_a: &str,
        branch_b: &str,
        merged_branch_id: &str,
    ) -> Result<CommitOutcome, String> {
        let a = self
            .branches
            .get(branch_a)
            .ok_or_else(|| format!("Unknown branch '{branch_a}'."))?
            .clone();
        let b = self
            .branches
            .get(branch_b)
            .ok_or_else(|| format!("Unknown branch '{branch_b}'."))?
            .clone();

        let mut merged_deltas: HashMap<String, String> = HashMap::new();
        let mut conflicts = Vec::new();
        let mut all_paths: Vec<String> = a.deltas.keys().chain(b.deltas.keys()).cloned().collect();
        all_paths.sort();
        all_paths.dedup();

        for path in all_paths {
            match (a.deltas.get(&path), b.deltas.get(&path)) {
                (Some(sa), None) => {
                    merged_deltas.insert(path, sa.clone());
                }
                (None, Some(sb)) => {
                    merged_deltas.insert(path, sb.clone());
                }
                (Some(sa), Some(sb)) => {
                    if sa == sb {
                        merged_deltas.insert(path, sa.clone());
                    } else if let Some(base) = self.base_modules.get(&path) {
                        if let Some(combined) = merge_disjoint_lines(base, sa, sb) {
                            merged_deltas.insert(path, combined);
                        } else {
                            conflicts.push(path);
                        }
                    } else {
                        conflicts.push(path);
                    }
                }
                (None, None) => {}
            }
        }

        if !conflicts.is_empty() {
            return Ok(CommitOutcome {
                committed: false,
                branch_id: merged_branch_id.to_string(),
                new_revision: self.revision,
                conflict_modules: conflicts,
                merged_modules: Vec::new(),
                message: "Overlapping edits detected during 3-way AST merge.".to_string(),
            });
        }

        let merged_list: Vec<String> = merged_deltas.keys().cloned().collect();
        self.branches.insert(
            merged_branch_id.to_string(),
            CoWBranch {
                branch_id: merged_branch_id.to_string(),
                agent_id: format!("{}+{}", a.agent_id, b.agent_id),
                base_revision: self.revision,
                status: BranchStatus::Open,
                checkpoints: vec![merged_deltas.clone()],
                deltas: merged_deltas,
                notes: vec![format!("3-way merge of {branch_a} + {branch_b}")],
            },
        );
        Ok(CommitOutcome {
            committed: true,
            branch_id: merged_branch_id.to_string(),
            new_revision: self.revision,
            conflict_modules: Vec::new(),
            merged_modules: merged_list,
            message: format!("Merged non-overlapping deltas into CoW branch '{merged_branch_id}'."),
        })
    }
}

fn merge_disjoint_lines(base: &str, a: &str, b: &str) -> Option<String> {
    let base_lines: Vec<&str> = base.lines().collect();
    let a_lines: Vec<&str> = a.lines().collect();
    let b_lines: Vec<&str> = b.lines().collect();
    if a_lines.len() != base_lines.len() || b_lines.len() != base_lines.len() {
        return None;
    }
    let mut out = Vec::with_capacity(base_lines.len());
    for i in 0..base_lines.len() {
        let orig = base_lines[i];
        let la = a_lines[i];
        let lb = b_lines[i];
        if la == orig && lb == orig {
            out.push(orig);
        } else if la != orig && lb == orig {
            out.push(la);
        } else if lb != orig && la == orig {
            out.push(lb);
        } else if la == lb {
            out.push(la);
        } else {
            return None;
        }
    }
    let mut joined = out.join("\n");
    if base.ends_with('\n') {
        joined.push('\n');
    }
    Some(joined)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_parallel_cow_branches_commit_winner_and_rollback_loser() {
        let mut store = TimeTravelAstStore::new(HashMap::from([(
            "auth.py".to_string(),
            "def auth(): return False\n".to_string(),
        )]));

        store.create_branch("fix-a", "agent-a").unwrap();
        store.create_branch("fix-b", "agent-b").unwrap();

        store.mutate_plan("fix-a", "auth.py", "def auth(): return True\n", "Verified fix").unwrap();
        store.mutate_plan("fix-b", "auth.py", "def auth(): raise RuntimeError()\n", "Broken attempt").unwrap();

        // Isolated views do not leak into each other or base
        assert_eq!(store.inspect_branch_view("fix-a", "auth.py"), Some("def auth(): return True\n"));
        assert_eq!(store.inspect_branch_view("fix-b", "auth.py"), Some("def auth(): raise RuntimeError()\n"));

        // Rollback failing branch cleanly at zero I/O cost
        let dropped = store.rollback_branch("fix-b").unwrap();
        assert_eq!(dropped, 1);

        // Commit winning branch
        let outcome = store.commit_mutation("fix-a").unwrap();
        assert!(outcome.committed);
        assert_eq!(outcome.new_revision, 1);
    }

    #[test]
    fn test_cow_conflict_prevents_stale_overwrite() {
        let mut store = TimeTravelAstStore::new(HashMap::from([(
            "core.py".to_string(),
            "def f(): return 1\n".to_string(),
        )]));
        store.create_branch("b1", "a1").unwrap();
        store.create_branch("b2", "a2").unwrap();
        store.mutate_plan("b1", "core.py", "def f(): return 2\n", "").unwrap();
        store.mutate_plan("b2", "core.py", "def f(): return 3\n", "").unwrap();

        assert!(store.commit_mutation("b1").unwrap().committed);
        let stale = store.commit_mutation("b2").unwrap();
        assert!(!stale.committed);
        assert_eq!(stale.conflict_modules, vec!["core.py".to_string()]);
    }

    #[test]
    fn test_cow_rewind_and_three_way_disjoint_merge() {
        let mut store = TimeTravelAstStore::new(HashMap::from([(
            "app.py".to_string(),
            "def f1(): return 1\ndef f2(): return 2\n".to_string(),
        )]));
        store.create_branch("a", "agent-a").unwrap();
        store.create_branch("b", "agent-b").unwrap();

        store.mutate_plan("a", "app.py", "def f1(): return 10\ndef f2(): return 2\n", "edit f1").unwrap();
        store.mutate_plan("b", "app.py", "def f1(): return 1\ndef f2(): return 20\n", "edit f2").unwrap();

        let merged = store.three_way_merge_branches("a", "b", "merged").unwrap();
        assert!(merged.committed);
        assert_eq!(
            store.inspect_branch_view("merged", "app.py"),
            Some("def f1(): return 10\ndef f2(): return 20\n")
        );

        store.mutate_plan("a", "extra.py", "x = 1", "step 2").unwrap();
        let remaining = store.rewind_steps("a", 1).unwrap();
        assert_eq!(remaining, 1);
    }
}
