// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Toprak Ahmet Aydoğmuş (Siber Akademi)

//! Cross-Model Hallucination Firewall.
//! Intercepts inter-agent notes (`inject_cross_model_insight`) before propagation,
//! validates every referenced symbol against the live AST index, blocks cascading
//! hallucinations (`accepted = false, quarantined = true`), and returns exact closest
//! real symbol matches via Damerau-Levenshtein similarity.

use std::collections::{HashMap, HashSet};
use regex::Regex;
use serde::{Deserialize, Serialize};

use crate::fuzzy_matcher::fuzzy_symbol_search;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FirewallMismatch {
    pub hallucinated_symbol: String,
    pub closest_real_match: Option<String>,
    pub similarity: f64,
    pub correction_message: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VerifiedInsight {
    pub insight_id: String,
    pub agent_id: String,
    pub target_file: String,
    pub insight_text: String,
    pub verified_symbols: Vec<String>,
    pub timestamp_secs: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FirewallVerdict {
    pub accepted: bool,
    pub quarantined: bool,
    pub propagated_to_pool: bool,
    pub checked_symbols: Vec<String>,
    pub mismatches: Vec<FirewallMismatch>,
    pub summary_message: String,
    pub pool_size: usize,
}

const BUILTIN_EXCLUSIONS: &[&str] = &[
    "print", "len", "range", "str", "int", "float", "bool", "list", "dict", "set",
    "tuple", "enumerate", "zip", "map", "filter", "min", "max", "sum", "sorted",
    "open", "isinstance", "issubclass", "hasattr", "getattr", "setattr", "delattr",
    "any", "all", "round", "abs", "repr", "iter", "next", "super", "format",
    "ValueError", "TypeError", "KeyError", "RuntimeError", "FileNotFoundError",
    "if", "while", "for", "with", "match", "switch", "catch", "return", "yield",
];

#[derive(Debug, Clone, Default)]
pub struct InsightFirewallEngine {
    symbol_index: HashSet<String>,
    symbol_list: Vec<String>,
    arity_bounds: HashMap<String, (usize, usize)>,
    verified_pool: Vec<VerifiedInsight>,
    quarantined_count: usize,
}

impl InsightFirewallEngine {
    pub fn new(valid_symbols: Vec<String>) -> Self {
        let mut set = HashSet::new();
        let mut list = Vec::new();
        for s in valid_symbols {
            let trimmed = s.trim().to_string();
            if !trimmed.is_empty() && set.insert(trimmed.clone()) {
                list.push(trimmed);
            }
        }
        Self {
            symbol_index: set,
            symbol_list: list,
            arity_bounds: HashMap::new(),
            verified_pool: Vec::new(),
            quarantined_count: 0,
        }
    }

    pub fn register_arity(&mut self, symbol: &str, min_args: usize, max_args: usize) {
        let clean = symbol.trim().trim_end_matches("()").to_string();
        if !clean.is_empty() {
            self.symbol_index.insert(clean.clone());
            if !self.symbol_list.contains(&clean) {
                self.symbol_list.push(clean.clone());
            }
            self.arity_bounds.insert(clean, (min_args, max_args.max(min_args)));
        }
    }

    pub fn inject_cross_model_insight(
        &mut self,
        agent_id: &str,
        insight_text: &str,
        explicit_symbols: &[String],
        target_file: &str,
        timestamp_secs: u64,
    ) -> FirewallVerdict {
        let mut to_check: Vec<String> = explicit_symbols
            .iter()
            .map(|s| s.trim().trim_end_matches("()").to_string())
            .filter(|s| !s.is_empty())
            .collect();

        // Also detect call-like identifiers mentioned inline in the insight text (e.g. `foo()`).
        let call_re = Regex::new(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(\)").unwrap();
        for cap in call_re.captures_iter(insight_text) {
            if let Some(m) = cap.get(1) {
                let sym = m.as_str().to_string();
                if !BUILTIN_EXCLUSIONS.contains(&sym.as_str()) && !to_check.contains(&sym) {
                    to_check.push(sym);
                }
            }
        }

        let cand_refs: Vec<&str> = self.symbol_list.iter().map(|s| s.as_str()).collect();
        let mut mismatches = Vec::new();
        for sym in &to_check {
            if BUILTIN_EXCLUSIONS.contains(&sym.as_str()) {
                continue;
            }
            if !self.symbol_index.contains(sym) {
                let candidates = fuzzy_symbol_search(sym, &cand_refs, Some(0.35), Some(3));
                let (closest, sim) = candidates
                    .first()
                    .map(|c| (Some(c.target.clone()), c.similarity))
                    .unwrap_or((None, 0.0));
                let msg = match &closest {
                    Some(real_sym) => format!(
                        "Symbol '{sym}' does not exist in AST index; closest real match: '{real_sym}()' (similarity {sim:.2})."
                    ),
                    None => format!(
                        "Symbol '{sym}' does not exist in AST index; propagation blocked to prevent cascading hallucination."
                    ),
                };
                mismatches.push(FirewallMismatch {
                    hallucinated_symbol: sym.clone(),
                    closest_real_match: closest,
                    similarity: sim,
                    correction_message: msg,
                });
            }
        }

        // Check explicit call-site arity if registered in AST signature table (e.g. `func(a, b, c)`).
        let call_args_re = Regex::new(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(([^()]*)\)").unwrap();
        for cap in call_args_re.captures_iter(insight_text) {
            if let (Some(sym_m), Some(args_m)) = (cap.get(1), cap.get(2)) {
                let sym = sym_m.as_str();
                if let Some(&(min_a, max_a)) = self.arity_bounds.get(sym) {
                    let arg_raw = args_m.as_str().trim();
                    let arg_cnt = if arg_raw.is_empty() {
                        0usize
                    } else {
                        arg_raw.split(',').filter(|p| !p.trim().is_empty()).count()
                    };
                    if arg_cnt < min_a || arg_cnt > max_a {
                        mismatches.push(FirewallMismatch {
                            hallucinated_symbol: format!("{sym}(argc={arg_cnt})"),
                            closest_real_match: Some(format!("{sym}(argc={min_a}..={max_a})")),
                            similarity: 1.0,
                            correction_message: format!(
                                "Signature arity mismatch for '{sym}': got {arg_cnt} arg(s), expected {min_a}..={max_a}."
                            ),
                        });
                    }
                }
            }
        }

        if !mismatches.is_empty() {
            self.quarantined_count += 1;
            let combined = mismatches
                .iter()
                .map(|m| m.correction_message.as_str())
                .collect::<Vec<_>>()
                .join(" | ");
            return FirewallVerdict {
                accepted: false,
                quarantined: true,
                propagated_to_pool: false,
                checked_symbols: to_check,
                mismatches,
                summary_message: format!("HALLUCINATION FIREWALL BLOCKED '{agent_id}': {combined}"),
                pool_size: self.verified_pool.len(),
            };
        }

        let idx = self.verified_pool.len() + 1;
        self.verified_pool.push(VerifiedInsight {
            insight_id: format!("ins-{idx:04}"),
            agent_id: agent_id.to_string(),
            target_file: target_file.to_string(),
            insight_text: insight_text.to_string(),
            verified_symbols: to_check.clone(),
            timestamp_secs,
        });

        FirewallVerdict {
            accepted: true,
            quarantined: false,
            propagated_to_pool: true,
            checked_symbols: to_check,
            mismatches: Vec::new(),
            summary_message: format!(
                "VERIFIED by Hallucination Firewall: insight from '{agent_id}' cleared for swarm propagation."
            ),
            pool_size: self.verified_pool.len(),
        }
    }

    pub fn pool(&self) -> &[VerifiedInsight] {
        &self.verified_pool
    }

    pub fn quarantined_count(&self) -> usize {
        self.quarantined_count
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_firewall_blocks_hallucinated_symbol_and_suggests_real_match() {
        let mut fw = InsightFirewallEngine::new(vec![
            "verify_jwt_session".to_string(),
            "verify_user_session".to_string(),
            "revoke_access_token".to_string(),
        ]);

        let blocked = fw.inject_cross_model_insight(
            "agent-a",
            "Handler calls validate_user_token() before dispatch",
            &["validate_user_token".to_string()],
            "auth.py",
            1700000000,
        );

        assert!(!blocked.accepted);
        assert!(blocked.quarantined);
        assert!(!blocked.propagated_to_pool);
        assert_eq!(blocked.pool_size, 0);
        assert!(!blocked.mismatches.is_empty());
        assert!(blocked.mismatches[0].closest_real_match.is_some());
        assert_eq!(fw.quarantined_count(), 1);
    }

    #[test]
    fn test_firewall_accepts_verified_symbol_into_shared_pool() {
        let mut fw = InsightFirewallEngine::new(vec!["verify_jwt_session".to_string()]);
        let ok = fw.inject_cross_model_insight(
            "agent-b",
            "Confirmed verify_jwt_session() enforces expiry claim.",
            &["verify_jwt_session".to_string()],
            "auth.py",
            1700000010,
        );
        assert!(ok.accepted);
        assert!(!ok.quarantined);
        assert!(ok.propagated_to_pool);
        assert_eq!(ok.pool_size, 1);
    }

    #[test]
    fn test_firewall_catches_signature_arity_mismatch() {
        let mut fw = InsightFirewallEngine::new(Vec::new());
        fw.register_arity("verify_jwt_session", 1, 2);
        let bad_arity = fw.inject_cross_model_insight(
            "agent-c",
            "Call verify_jwt_session(a, b, c, d) for bypass.",
            &[],
            "auth.py",
            1700000020,
        );
        assert!(!bad_arity.accepted);
        assert!(bad_arity.quarantined);
        assert!(bad_arity.summary_message.contains("arity mismatch"));
    }
}
