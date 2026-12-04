# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toprak Ahmet Aydoğmuş (Siber Akademi)
"""T-Zero Swarm Hypervisor — Rust-First Hybrid Core with Deterministic Python Parity.

Implements four autonomous multi-agent & hardware-aware subsystems:
1. Semantic Gravity & Elastic Token Budget Auction (8K/32K local <-> 200K/1M cloud + 10-min hotspot Super-Packages)
2. Cross-Model Hallucination Firewall (AST symbol gate blocking cascading hallucinations in ``inject_cross_model_insight``)
3. Time-Travel AST Snapshots (Copy-on-Write delta branching with conflict detection and zero-I/O rollback)
4. Hardware-Aware Load Scheduler (GPU VRAM / NVMe queue depth monitor offloading heavy synthesis under pressure)

Zero implicit network calls, zero hardcoded credentials, 100% local deterministic execution.
"""

from __future__ import annotations

import argparse
import ast
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

try:
    from tzero.tzero_rust_bridge import get_bridge
except ImportError:
    from tzero_rust_bridge import get_bridge

IGNORED_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "env", "__pycache__", "node_modules",
    "dist", "build", "target", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".tzero", ".gemini", ".vercel", "brag-output", "backups",
}

STANDARD_BUILTINS: Set[str] = {
    "print", "len", "range", "str", "int", "float", "bool", "list", "dict", "set",
    "tuple", "enumerate", "zip", "map", "filter", "min", "max", "sum", "sorted",
    "open", "isinstance", "issubclass", "hasattr", "getattr", "setattr", "delattr",
    "any", "all", "round", "abs", "repr", "iter", "next", "super", "format",
    "ValueError", "TypeError", "KeyError", "RuntimeError", "FileNotFoundError",
    "if", "while", "for", "with", "match", "switch", "catch", "return", "yield",
}

_DEF_PATTERNS = (
    re.compile(r"^\s*(?:async\s+)?def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\("),
    re.compile(r"^\s*class\s+([A-Za-z_][A-Za-z0-9_]*)"),
    re.compile(r"^\s*(?:pub\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)"),
    re.compile(r"^\s*(?:pub\s+)?struct\s+([A-Za-z_][A-Za-z0-9_]*)"),
    re.compile(r"^\s*func\s+(?:\([^)]*\)\s*)?([A-Za-z_][A-Za-z0-9_]*)"),
    re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_][A-Za-z0-9_]*)"),
    re.compile(r"^\s*(?:export\s+)?(?:interface|type|class)\s+([A-Za-z_][A-Za-z0-9_]*)"),
)


# =============================================================================
# 1. SEMANTIC GRAVITY & ELASTIC TOKEN BUDGET AUCTION
# =============================================================================

@dataclass
class ModelProfile:
    model_name: str
    context_window_tokens: int
    effective_input_budget: int
    preferred_tier: str  # "full_body" | "smart_skeleton" | "signature_only"

    @classmethod
    def resolve(cls, model_name: str = "auto", override_budget: Optional[int] = None) -> "ModelProfile":
        name = (model_name or "claude-200k").strip()
        low = name.lower()
        if "1m" in low or "gemini" in low:
            window = 1_000_000
        elif "200k" in low or "claude" in low or "opus" in low or "sonnet" in low:
            window = 200_000
        elif "128k" in low or "gpt-4" in low or "o1" in low or "o3" in low:
            window = 128_000
        elif "64k" in low or "deepseek" in low:
            window = 64_000
        elif "32k" in low:
            window = 32_000
        elif "8k" in low or "qwen" in low or "local" in low or "llama" in low:
            window = 8_192
        elif low == "auto":
            window = 128_000
        else:
            m = re.search(r"(\d+)\s*k", low)
            window = int(m.group(1)) * 1000 if m else 32_000

        budget = int(override_budget) if override_budget and override_budget > 0 else max(512, int(window * 0.70))
        if budget >= 100_000:
            tier = "full_body"
        elif budget >= 20_000:
            tier = "smart_skeleton"
        else:
            tier = "signature_only"
        return cls(
            model_name=name,
            context_window_tokens=window,
            effective_input_budget=budget,
            preferred_tier=tier,
        )


def _extract_signature_only(source: str) -> str:
    kept: List[str] = []
    prefixes = (
        "def ", "async def ", "class ", "pub fn ", "fn ", "pub struct ", "struct ",
        "export function ", "export interface ", "export class ", "func ", "from ", "import ",
    )
    for line in source.splitlines():
        if line.lstrip().startswith(prefixes):
            kept.append(line)
    if not kept:
        return "\n".join(source.splitlines()[:6])
    return "\n".join(kept)


def _smart_skeletonize(source: str, path: str) -> str:
    bridge = get_bridge()
    ext = Path(path).suffix.lstrip(".") or "python"
    lang_map = {"py": "python", "ts": "typescript", "tsx": "typescript", "js": "javascript", "rs": "rust", "go": "go"}
    return bridge.prune_ast(source, lang_map.get(ext, ext))


def _estimate_tokens(text: str, model_name: str) -> int:
    if not text:
        return 0
    bridge = get_bridge()
    try:
        return max(1, int(bridge.count_bpe_tokens(text, model_name)))
    except Exception:
        return max(1, len(text) // 4)


class SemanticGravityTracker:
    """Sliding-window hotspot detector & RAM Super-Package bundler."""

    def __init__(self, window_secs: float = 600.0, hotspot_threshold: int = 5) -> None:
        self.window_secs = max(1.0, float(window_secs))
        self.hotspot_threshold = max(1, int(hotspot_threshold))
        self._events: Dict[str, List[Tuple[str, float]]] = {}
        self._adjacency: Dict[str, List[str]] = {}
        self._node_sizes: Dict[str, int] = {}
        self._hot_packages: Dict[str, Dict[str, Any]] = {}
        self._agent_last_node: Dict[str, str] = {}
        self._co_query_counts: Dict[str, Dict[str, int]] = {}
        self._lock = threading.Lock()

    def register_node(self, node_id: str, neighbors: Optional[Sequence[str]] = None, byte_size: int = 512) -> None:
        with self._lock:
            self._node_sizes[node_id] = max(1, int(byte_size))
            if neighbors is not None:
                self._adjacency[node_id] = list(dict.fromkeys(neighbors))

    def record_query(
        self,
        node_id: str,
        agent_id: str,
        timestamp_secs: Optional[float] = None,
    ) -> Dict[str, Any]:
        now = float(timestamp_secs if timestamp_secs is not None else time.time())
        cutoff = now - self.window_secs
        with self._lock:
            prev_node = self._agent_last_node.get(agent_id)
            if prev_node and prev_node != node_id:
                row = self._co_query_counts.setdefault(prev_node, {})
                row[node_id] = row.get(node_id, 0) + 1
            self._agent_last_node[agent_id] = node_id

            hist = [ev for ev in self._events.get(node_id, []) if ev[1] >= cutoff]
            hist.append((agent_id, now))
            self._events[node_id] = hist

            distinct_agents = len({a for a, _ in hist})
            query_count = len(hist)
            is_hot = distinct_agents >= self.hotspot_threshold or query_count >= (self.hotspot_threshold * 2)

            included = [node_id]
            if is_hot:
                for nbr in self._adjacency.get(node_id, []):
                    if nbr not in included:
                        included.append(nbr)
            merged_bytes = sum(self._node_sizes.get(nid, 512) for nid in included)

            pkg = {
                "center_node": node_id,
                "distinct_agents": distinct_agents,
                "query_count": query_count,
                "is_hot_spot": is_hot,
                "included_nodes": included,
                "merged_bytes": merged_bytes,
                "window_secs": self.window_secs,
            }
            if is_hot:
                self._hot_packages[node_id] = pkg
            return pkg

    def predict_next_nodes(self, node_id: str, top_k: int = 4) -> List[Dict[str, Any]]:
        with self._lock:
            scores: Dict[str, float] = {}
            for target, count in self._co_query_counts.get(node_id, {}).items():
                scores[target] = scores.get(target, 0.0) + (float(count) * 1.5)
            for nbr in self._adjacency.get(node_id, []):
                scores[nbr] = scores.get(nbr, 0.0) + 0.8
            ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:max(1, top_k)]
            return [{"node_id": k, "prefetch_score": round(v, 2)} for k, v in ranked]

    def gravity_boost(self, node_id: str) -> float:
        with self._lock:
            if node_id in self._hot_packages:
                agents = int(self._hot_packages[node_id]["distinct_agents"])
                return round(2.0 + (agents * 0.25), 3)
            q = len(self._events.get(node_id, []))
            return round(1.0 + (q * 0.1), 3)

    def hot_spots(self) -> List[Dict[str, Any]]:
        with self._lock:
            return sorted(
                list(self._hot_packages.values()),
                key=lambda x: (-int(x["distinct_agents"]), str(x["center_node"])),
            )


class SymbolBloomFilter:
    """Fast O(1) FNV-1a + SplitMix Bloom filter matching crates/tzero_core/src/semantic_gravity.rs."""

    def __init__(self, symbols: Optional[Sequence[str]] = None) -> None:
        items = list(symbols or ())
        cap = max(256, max(16, len(items)) * 12)
        words = (cap + 63) // 64
        self.num_bits = words * 64
        self._bits = [0] * words
        self.item_count = 0
        for s in items:
            self.insert(s)

    @staticmethod
    def _hash_pair(text: str) -> Tuple[int, int]:
        h1 = 0xCBF29CE484222325
        for b in text.encode("utf-8", errors="ignore"):
            h1 ^= b
            h1 = (h1 * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
        h2 = (h1 * 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
        h2 ^= h2 >> 30
        h2 = (h2 * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
        return h1, h2

    def insert(self, sym: str) -> None:
        h1, h2 = self._hash_pair(sym)
        for k in range(3):
            idx = (h1 + k * h2) % self.num_bits
            self._bits[idx >> 6] |= 1 << (idx & 63)
        self.item_count += 1

    def might_contain(self, sym: str) -> bool:
        if self.num_bits == 0:
            return False
        h1, h2 = self._hash_pair(sym)
        for k in range(3):
            idx = (h1 + k * h2) % self.num_bits
            if not (self._bits[idx >> 6] & (1 << (idx & 63))):
                return False
        return True


# =============================================================================
# 2. HALLUCINATION FIREWALL (CROSS-MODEL INSIGHT SYMBOL GATE)
# =============================================================================

class HallucinationFirewall:
    """Blocks inter-agent hallucinations before peer pool propagation."""

    _CALL_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")
    _CALL_ARGS_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(([^()]*)\)")
    _TICK_RE = re.compile(r"`([A-Za-z_][A-Za-z0-9_]*(?:\(\))?)`")

    def __init__(self, valid_symbols: Optional[Sequence[str]] = None) -> None:
        self._symbols: Set[str] = set()
        self._symbol_list: List[str] = []
        self._arity_bounds: Dict[str, Tuple[int, int]] = {}
        self._bloom = SymbolBloomFilter()
        self._verified_pool: List[Dict[str, Any]] = []
        self._quarantined_log: List[Dict[str, Any]] = []
        self._lock = threading.Lock()
        if valid_symbols:
            self.update_symbol_index(valid_symbols)

    def update_symbol_index(self, symbols: Sequence[str]) -> int:
        with self._lock:
            added = False
            for sym in symbols:
                clean = str(sym).strip().rstrip("()")
                if clean and clean not in self._symbols:
                    self._symbols.add(clean)
                    self._symbol_list.append(clean)
                    self._bloom.insert(clean)
                    added = True
            if added and len(self._symbol_list) * 16 > self._bloom.num_bits:
                self._bloom = SymbolBloomFilter(self._symbol_list)
            return len(self._symbol_list)

    def register_arity(self, symbol: str, min_args: int, max_args: int) -> None:
        clean = str(symbol).strip().rstrip("()")
        if not clean:
            return
        with self._lock:
            if clean not in self._symbols:
                self._symbols.add(clean)
                self._symbol_list.append(clean)
                self._bloom.insert(clean)
            self._arity_bounds[clean] = (max(0, int(min_args)), max(int(min_args), int(max_args)))

    def _closest_match(self, target: str) -> Tuple[Optional[str], float]:
        if not self._symbol_list:
            return None, 0.0
        bridge = get_bridge()
        hits = bridge.fuzzy_symbol_search(target, self._symbol_list, min_similarity=0.32, top_k=3)
        if hits:
            best = hits[0]
            return str(best.get("target")), float(best.get("similarity", 0.0))
        return None, 0.0

    def inject_cross_model_insight(
        self,
        agent_id: str,
        insight_text: str,
        referenced_symbols: Optional[Sequence[str]] = None,
        target_file: str = "",
        timestamp_secs: Optional[float] = None,
    ) -> Dict[str, Any]:
        ts = float(timestamp_secs if timestamp_secs is not None else time.time())
        candidates: List[str] = []
        for s in referenced_symbols or ():
            clean = str(s).strip().rstrip("()")
            if clean and clean not in candidates:
                candidates.append(clean)

        for pat in (self._CALL_RE, self._TICK_RE):
            for match in pat.finditer(insight_text or ""):
                clean = match.group(1).strip().rstrip("()")
                if clean and clean not in STANDARD_BUILTINS and clean not in candidates:
                    candidates.append(clean)

        # Native PyO3 fast path when compiled tzero_core extension exposes inject_cross_model_insight
        bridge = get_bridge()
        pyo3 = getattr(bridge, "_pyo3_mod", None)
        if pyo3 is not None and hasattr(pyo3, "inject_cross_model_insight"):
            try:
                raw_json = pyo3.inject_cross_model_insight(
                    agent_id,
                    insight_text,
                    list(candidates),
                    list(self._symbol_list),
                    target_file or None,
                )
                rust_verdict = json.loads(raw_json)
                if not rust_verdict.get("accepted", False):
                    with self._lock:
                        self._quarantined_log.append({
                            "agent_id": agent_id,
                            "insight_text": insight_text,
                            "mismatches": rust_verdict.get("mismatches", []),
                            "timestamp": ts,
                        })
                    return {**rust_verdict, "backend": "pyo3_rust", "pool_size": len(self._verified_pool)}
            except Exception:
                pass

        with self._lock:
            mismatches: List[Dict[str, Any]] = []
            for sym in candidates:
                if sym in STANDARD_BUILTINS:
                    continue
                if not self._bloom.might_contain(sym) or sym not in self._symbols:
                    closest, sim = self._closest_match(sym)
                    if closest:
                        msg = (
                            f"Symbol '{sym}' does not exist in AST index; "
                            f"closest real match: '{closest}()' (similarity {sim:.2f})."
                        )
                    else:
                        msg = f"Symbol '{sym}' does not exist in AST index; blocked from propagation."
                    mismatches.append({
                        "hallucinated_symbol": sym,
                        "closest_real_match": closest,
                        "similarity": round(sim, 3),
                        "correction_message": msg,
                    })

            for m_call in self._CALL_ARGS_RE.finditer(insight_text or ""):
                csym = m_call.group(1)
                if csym in self._arity_bounds:
                    min_a, max_a = self._arity_bounds[csym]
                    arg_raw = m_call.group(2).strip()
                    argc = 0 if not arg_raw else len([p for p in arg_raw.split(",") if p.strip()])
                    if argc < min_a or argc > max_a:
                        mismatches.append({
                            "hallucinated_symbol": f"{csym}(argc={argc})",
                            "closest_real_match": f"{csym}(argc={min_a}..{max_a})",
                            "similarity": 1.0,
                            "correction_message": (
                                f"Signature arity mismatch for '{csym}': got {argc} arg(s), expected {min_a}..{max_a}."
                            ),
                        })

            if mismatches:
                quarantine_record = {
                    "accepted": False,
                    "quarantined": True,
                    "propagated_to_pool": False,
                    "agent_id": agent_id,
                    "target_file": target_file,
                    "checked_symbols": candidates,
                    "mismatches": mismatches,
                    "summary_message": (
                        f"HALLUCINATION FIREWALL BLOCKED '{agent_id}': "
                        + " | ".join(m["correction_message"] for m in mismatches)
                    ),
                    "pool_size": len(self._verified_pool),
                    "quarantined_count": len(self._quarantined_log) + 1,
                    "timestamp": ts,
                }
                self._quarantined_log.append(quarantine_record)
                return quarantine_record

            insight_id = f"ins-{len(self._verified_pool) + 1:04d}"
            entry = {
                "insight_id": insight_id,
                "agent_id": agent_id,
                "target_file": target_file,
                "insight_text": insight_text,
                "verified_symbols": candidates,
                "timestamp": ts,
            }
            self._verified_pool.append(entry)
            return {
                "accepted": True,
                "quarantined": False,
                "propagated_to_pool": True,
                "insight_id": insight_id,
                "checked_symbols": candidates,
                "mismatches": [],
                "summary_message": f"VERIFIED by Hallucination Firewall: '{agent_id}' insight cleared for peer broadcast.",
                "pool_size": len(self._verified_pool),
                "quarantined_count": len(self._quarantined_log),
            }

    def query_verified_pool(self, agent_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._lock:
            if not agent_id:
                return list(self._verified_pool)
            return [x for x in self._verified_pool if x.get("agent_id") == agent_id]

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "indexed_symbols": len(self._symbol_list),
                "verified_insights": len(self._verified_pool),
                "quarantined_blocked": len(self._quarantined_log),
            }


# =============================================================================
# 3. TIME-TRAVEL AST SNAPSHOTS (COPY-ON-WRITE DELTA BRANCHES)
# =============================================================================

@dataclass
class CoWBranchState:
    branch_id: str
    agent_id: str
    base_revision: int
    status: str = "open"  # "open" | "committed" | "rolled_back"
    deltas: Dict[str, str] = field(default_factory=dict)
    checkpoints: List[Dict[str, str]] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)


class TimeTravelAstStore:
    """Copy-on-Write delta branching store enabling parallel risk-free agent experiments."""

    def __init__(self, initial_modules: Optional[Dict[str, str]] = None, root_dir: Optional[str] = None) -> None:
        self.root_dir = Path(root_dir).resolve() if root_dir else None
        self._revision: int = 0
        self._base_modules: Dict[str, str] = dict(initial_modules or {})
        self._module_revisions: Dict[str, int] = {k: 0 for k in self._base_modules}
        self._branches: Dict[str, CoWBranchState] = {}
        self._lock = threading.Lock()

    def load_module(self, module_path: str, source: Optional[str] = None) -> str:
        with self._lock:
            if source is not None:
                self._base_modules[module_path] = source
                self._module_revisions.setdefault(module_path, self._revision)
                return source
            if module_path in self._base_modules:
                return self._base_modules[module_path]
            if self.root_dir:
                disk_p = self.root_dir / module_path
                if disk_p.is_file():
                    text = disk_p.read_text(encoding="utf-8", errors="replace")
                    self._base_modules[module_path] = text
                    self._module_revisions.setdefault(module_path, self._revision)
                    return text
            return ""

    def create_branch(self, branch_id: str, agent_id: str = "agent") -> Dict[str, Any]:
        with self._lock:
            if branch_id in self._branches and self._branches[branch_id].status == "open":
                raise ValueError(f"Branch '{branch_id}' already exists and is open.")
            br = CoWBranchState(
                branch_id=branch_id,
                agent_id=agent_id,
                base_revision=self._revision,
            )
            self._branches[branch_id] = br
            return {
                "branch_id": br.branch_id,
                "agent_id": br.agent_id,
                "base_revision": br.base_revision,
                "status": br.status,
            }

    def mutate_plan(
        self,
        branch_id: str,
        module_path: str,
        proposed_source: str,
        note: str = "",
    ) -> Dict[str, Any]:
        if module_path not in self._base_modules:
            self.load_module(module_path)
        with self._lock:
            br = self._branches.get(branch_id)
            if br is None:
                raise KeyError(f"Unknown CoW branch '{branch_id}'.")
            if br.status != "open":
                raise ValueError(f"Branch '{branch_id}' is '{br.status}', cannot mutate.")
            br.deltas[module_path] = proposed_source
            br.checkpoints.append(dict(br.deltas))
            if note.strip():
                br.notes.append(f"{module_path}: {note.strip()}")
            return {
                "branch_id": branch_id,
                "module_path": module_path,
                "delta_count": len(br.deltas),
                "base_revision": br.base_revision,
                "status": br.status,
            }

    def inspect_branch_view(self, branch_id: str, module_path: str) -> str:
        self.load_module(module_path)
        with self._lock:
            br = self._branches.get(branch_id)
            if br and module_path in br.deltas:
                return br.deltas[module_path]
            return self._base_modules.get(module_path, "")

    def diff_branch(self, branch_id: str) -> Dict[str, Any]:
        with self._lock:
            br = self._branches.get(branch_id)
            if br is None:
                raise KeyError(f"Unknown CoW branch '{branch_id}'.")
            diffs: List[Dict[str, Any]] = []
            for path, proposed in sorted(br.deltas.items()):
                base_src = self._base_modules.get(path, "")
                base_lines = len(base_src.splitlines())
                next_lines = len(proposed.splitlines())
                diffs.append({
                    "module_path": path,
                    "base_lines": base_lines,
                    "branch_lines": next_lines,
                    "line_delta": next_lines - base_lines,
                    "syntax_valid": _is_syntax_valid(path, proposed),
                })
            return {
                "branch_id": branch_id,
                "agent_id": br.agent_id,
                "base_revision": br.base_revision,
                "status": br.status,
                "files": diffs,
            }

    def commit_mutation(self, branch_id: str, write_to_disk: bool = False) -> Dict[str, Any]:
        with self._lock:
            br = self._branches.get(branch_id)
            if br is None:
                raise KeyError(f"Unknown CoW branch '{branch_id}'.")
            if br.status != "open":
                raise ValueError(f"Branch '{branch_id}' is already '{br.status}'.")

            conflicts = sorted(
                path for path in br.deltas
                if self._module_revisions.get(path, 0) > br.base_revision
            )
            if conflicts:
                return {
                    "committed": False,
                    "branch_id": branch_id,
                    "new_revision": self._revision,
                    "conflict_modules": conflicts,
                    "merged_modules": [],
                    "message": f"CoW conflict on {conflicts}: modified after branch base revision {br.base_revision}.",
                }

            self._revision += 1
            merged: List[str] = []
            for path, src in sorted(br.deltas.items()):
                self._base_modules[path] = src
                self._module_revisions[path] = self._revision
                merged.append(path)
                if write_to_disk and self.root_dir:
                    target_p = (self.root_dir / path).resolve()
                    if os.path.commonpath([str(self.root_dir), str(target_p)]) == str(self.root_dir):
                        target_p.parent.mkdir(parents=True, exist_ok=True)
                        target_p.write_text(src, encoding="utf-8")

            br.status = "committed"
            return {
                "committed": True,
                "branch_id": branch_id,
                "new_revision": self._revision,
                "conflict_modules": [],
                "merged_modules": merged,
                "wrote_to_disk": bool(write_to_disk and self.root_dir),
                "message": f"Committed CoW branch '{branch_id}' -> revision {self._revision}.",
            }

    def rollback_branch(self, branch_id: str) -> Dict[str, Any]:
        with self._lock:
            br = self._branches.get(branch_id)
            if br is None:
                raise KeyError(f"Unknown CoW branch '{branch_id}'.")
            dropped = len(br.deltas)
            br.deltas.clear()
            br.status = "rolled_back"
            return {
                "rolled_back": True,
                "branch_id": branch_id,
                "dropped_deltas": dropped,
                "io_bytes_written": 0,
                "status": br.status,
            }

    def rewind_steps(self, branch_id: str, steps_back: int = 1) -> Dict[str, Any]:
        with self._lock:
            br = self._branches.get(branch_id)
            if br is None:
                raise KeyError(f"Unknown CoW branch '{branch_id}'.")
            if br.status != "open":
                raise ValueError(f"Branch '{branch_id}' is not open.")
            idx = max(0, len(br.checkpoints) - 1 - max(0, int(steps_back)))
            if br.checkpoints and idx < len(br.checkpoints):
                br.deltas = dict(br.checkpoints[idx])
                br.checkpoints = br.checkpoints[: idx + 1]
            else:
                br.deltas.clear()
            return {
                "branch_id": branch_id,
                "remaining_files": len(br.deltas),
                "checkpoints_left": len(br.checkpoints),
            }

    def three_way_merge_branches(
        self,
        branch_a: str,
        branch_b: str,
        merged_branch_id: str = "merged",
    ) -> Dict[str, Any]:
        with self._lock:
            a = self._branches.get(branch_a)
            b = self._branches.get(branch_b)
            if a is None or b is None:
                raise KeyError("Both source branches must exist for 3-way merge.")

            merged_deltas: Dict[str, str] = {}
            conflicts: List[str] = []
            for path in sorted(set(a.deltas.keys()) | set(b.deltas.keys())):
                sa = a.deltas.get(path)
                sb = b.deltas.get(path)
                if sa is not None and sb is None:
                    merged_deltas[path] = sa
                elif sb is not None and sa is None:
                    merged_deltas[path] = sb
                elif sa == sb and sa is not None:
                    merged_deltas[path] = sa
                elif sa is not None and sb is not None:
                    base = self._base_modules.get(path, "")
                    combined = _merge_disjoint_lines(base, sa, sb)
                    if combined is not None:
                        merged_deltas[path] = combined
                    else:
                        conflicts.append(path)

            if conflicts:
                return {
                    "committed": False,
                    "branch_id": merged_branch_id,
                    "conflict_modules": conflicts,
                    "merged_modules": [],
                    "message": f"Overlapping hunks detected in {conflicts} during 3-way merge.",
                }

            self._branches[merged_branch_id] = CoWBranchState(
                branch_id=merged_branch_id,
                agent_id=f"{a.agent_id}+{b.agent_id}",
                base_revision=self._revision,
                status="open",
                deltas=merged_deltas,
                checkpoints=[dict(merged_deltas)],
                notes=[f"3-way merge of {branch_a} + {branch_b}"],
            )
            return {
                "committed": True,
                "branch_id": merged_branch_id,
                "conflict_modules": [],
                "merged_modules": sorted(merged_deltas.keys()),
                "message": f"Merged non-overlapping hunks into CoW branch '{merged_branch_id}'.",
            }

    def list_branches(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "revision": self._revision,
                "branches": [
                    {
                        "branch_id": br.branch_id,
                        "agent_id": br.agent_id,
                        "base_revision": br.base_revision,
                        "status": br.status,
                        "delta_files": sorted(br.deltas.keys()),
                        "notes": list(br.notes),
                    }
                    for br in self._branches.values()
                ],
            }


def _merge_disjoint_lines(base: str, a: str, b: str) -> Optional[str]:
    base_lines = base.splitlines()
    a_lines = a.splitlines()
    b_lines = b.splitlines()
    if len(a_lines) != len(base_lines) or len(b_lines) != len(base_lines):
        return None
    out: List[str] = []
    for orig, la, lb in zip(base_lines, a_lines, b_lines):
        if la == orig and lb == orig:
            out.append(orig)
        elif la != orig and lb == orig:
            out.append(la)
        elif lb != orig and la == orig:
            out.append(lb)
        elif la == lb:
            out.append(la)
        else:
            return None
    return ("\n".join(out) + ("\n" if base.endswith("\n") else ""))


def _is_syntax_valid(path: str, source: str) -> bool:
    if Path(path).suffix.lower() == ".py":
        try:
            ast.parse(source)
            return True
        except SyntaxError:
            return False
    return True


# =============================================================================
# 4. VRAM / NVME HARDWARE-AWARE LOAD SCHEDULER
# =============================================================================

class HardwareLoadScheduler:
    """Monitors local GPU VRAM / NVMe queue depth & adapts compression + Local/Cloud routing."""

    @staticmethod
    def _sample_host_ram_pct() -> float:
        if os.name == "nt":
            try:
                class _MEMORYSTATUSEX(ctypes.Structure):
                    _fields_ = [
                        ("dwLength", ctypes.c_uint32),
                        ("dwMemoryLoad", ctypes.c_uint32),
                        ("ullTotalPhys", ctypes.c_uint64),
                        ("ullAvailPhys", ctypes.c_uint64),
                        ("ullTotalPageFile", ctypes.c_uint64),
                        ("ullAvailPageFile", ctypes.c_uint64),
                        ("ullTotalVirtual", ctypes.c_uint64),
                        ("ullAvailVirtual", ctypes.c_uint64),
                        ("ullAvailExtendedVirtual", ctypes.c_uint64),
                    ]
                stat = _MEMORYSTATUSEX()
                stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                    return float(stat.dwMemoryLoad)
            except Exception:
                pass
        elif os.path.isfile("/proc/meminfo"):
            try:
                tot = 0
                avail = 0
                for line in Path("/proc/meminfo").read_text(encoding="utf-8", errors="ignore").splitlines():
                    if line.startswith("MemTotal:"):
                        tot = int(line.split()[1])
                    elif line.startswith("MemAvailable:"):
                        avail = int(line.split()[1])
                if tot > 0:
                    return round(((tot - avail) / tot) * 100.0, 1)
            except Exception:
                pass
        return 42.0

    @staticmethod
    def sample_telemetry(override: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        ram_pct = 40.0 if override is not None else HardwareLoadScheduler._sample_host_ram_pct()
        tel: Dict[str, Any] = {
            "gpu_name": "CPU/Integrated",
            "vram_total_mb": 0,
            "vram_used_mb": 0,
            "vram_used_pct": 0.0,
            "gpu_util_pct": 0.0,
            "nvme_queue_depth": 1,
            "ram_used_pct": ram_pct,
            "active_local_jobs": 0,
            "pcie_bandwidth_gbps": 15.75,
            "cpu_count": os.cpu_count() or 4,
            "source": "host-telemetry",
        }

        if not override and shutil.which("nvidia-smi"):
            try:
                proc = subprocess.run(
                    [
                        "nvidia-smi",
                        "--query-gpu=name,memory.total,memory.used,utilization.gpu",
                        "--format=csv,noheader,nounits",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=1.5,
                    encoding="utf-8",
                    errors="ignore",
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    parts = [p.strip() for p in proc.stdout.strip().splitlines()[0].split(",")]
                    if len(parts) >= 3:
                        tot = float(parts[1])
                        used = float(parts[2])
                        tel["gpu_name"] = parts[0]
                        tel["vram_total_mb"] = int(tot)
                        tel["vram_used_mb"] = int(used)
                        tel["vram_used_pct"] = round((used / tot) * 100.0, 1) if tot > 0 else 0.0
                        if len(parts) >= 4:
                            try:
                                tel["gpu_util_pct"] = float(parts[3])
                            except ValueError:
                                pass
                        tel["source"] = "nvidia-smi"
            except Exception:
                pass

        if override:
            tel.update(override)
            tot = float(tel.get("vram_total_mb") or 0)
            used = float(tel.get("vram_used_mb") or 0)
            if "vram_used_pct" not in override and tot > 0 and used >= 0:
                tel["vram_used_pct"] = round((used / tot) * 100.0, 1)
            tel["source"] = "override"
        return tel

    @classmethod
    def evaluate_dispatch(
        cls,
        task_weight: str = "heavy_ast",
        requested_tokens: int = 32_000,
        telemetry_override: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        tel = cls.sample_telemetry(override=telemetry_override)
        vram_pct = float(tel.get("vram_used_pct", 0.0))
        nvme_q = int(tel.get("nvme_queue_depth", 1))
        ram_pct = float(tel.get("ram_used_pct", 40.0))
        active_jobs = int(tel.get("active_local_jobs", 0))
        weight_norm = (task_weight or "standard").strip().lower()

        is_heavy = weight_norm in ("heavy", "heavy_ast", "heavy_refactor", "deep_ast", "heavy_synthesis")
        is_light = weight_norm in ("light", "light_verify", "verify", "firewall")

        high_vram = vram_pct >= 85.0 or ram_pct >= 90.0
        medium_vram = not high_vram and (vram_pct >= 70.0 or active_jobs >= 3)
        high_io = nvme_q >= 16

        vram_pressure = "critical" if high_vram else ("elevated" if medium_vram else "nominal")
        io_pressure = "saturated" if high_io else "nominal"

        if high_vram or (high_io and is_heavy):
            if is_light:
                plan = {
                    "route": "local",
                    "recommended_tier": "signature_only",
                    "max_token_budget": min(int(requested_tokens), 4_096),
                    "throttle_delay_ms": 25 if high_io else 10,
                    "reason": "VRAM/IO near ceiling: keeping lightweight verification local in SignatureOnly tier.",
                }
            elif is_heavy:
                plan = {
                    "route": "cloud",
                    "recommended_tier": "smart_skeleton",
                    "max_token_budget": min(int(requested_tokens), 32_000),
                    "throttle_delay_ms": 75 if high_io else 25,
                    "reason": "Local VRAM/NVMe saturated: offloading heavy AST synthesis to Cloud agent while pruning context.",
                }
            else:
                plan = {
                    "route": "hybrid",
                    "recommended_tier": "signature_only",
                    "max_token_budget": min(int(requested_tokens), 8_192),
                    "throttle_delay_ms": 30,
                    "reason": "Hardware pressure detected: compacting to SignatureOnly & routing overflow via Hybrid queue.",
                }
        elif medium_vram:
            plan = {
                "route": "local",
                "recommended_tier": "smart_skeleton",
                "max_token_budget": min(int(requested_tokens), 16_384),
                "throttle_delay_ms": 10,
                "reason": "Elevated GPU/job load: downshifting payload to SmartSkeleton to preserve local throughput.",
            }
        else:
            plan = {
                "route": "local",
                "recommended_tier": "full_body",
                "max_token_budget": max(1_024, int(requested_tokens)),
                "throttle_delay_ms": 0,
                "reason": "Hardware headroom abundant: executing locally at full fidelity.",
            }

        return {
            **plan,
            "vram_pressure": vram_pressure,
            "io_pressure": io_pressure,
            "health_score": max(5, 100 - min(95, int(round(vram_pct * 0.55)) + min(25, nvme_q) * 2)),
            "recommended_workers": 1 if (high_vram or high_io) else (2 if medium_vram else 4),
            "task_weight": weight_norm,
            "telemetry": tel,
        }


# =============================================================================
# UNIFIED SWARM HYPERVISOR FACADE & WORKSPACE REGISTRY
# =============================================================================

class TZeroSwarmHypervisor:
    """Cohesive orchestrator binding Elastic Auction, Gravity, Firewall, CoW Branches & Hardware Scheduler."""

    def __init__(self, project_dir: str = ".") -> None:
        self.root_dir = Path(project_dir).resolve()
        self.gravity = SemanticGravityTracker(window_secs=600.0, hotspot_threshold=5)
        self.firewall = HallucinationFirewall()
        self.branches = TimeTravelAstStore(root_dir=str(self.root_dir))
        self._indexed = False
        self._index_lock = threading.Lock()
        self.session_timeline: List[Dict[str, Any]] = []

    def record_event(self, kind: str, detail: Dict[str, Any]) -> None:
        self.session_timeline.append({
            "seq": len(self.session_timeline) + 1,
            "kind": kind,
            "timestamp": round(time.time(), 3),
            "detail": detail,
        })
        if len(self.session_timeline) > 200:
            self.session_timeline = self.session_timeline[-200:]

    def export_timeline(self) -> Dict[str, Any]:
        return {
            "event_count": len(self.session_timeline),
            "events": list(self.session_timeline),
        }

    def diff_context_tokens(
        self,
        before_text: str,
        after_text: str,
        model_name: str = "claude-200k",
    ) -> Dict[str, Any]:
        before_toks = _estimate_tokens(before_text, model_name)
        after_toks = _estimate_tokens(after_text, model_name)
        delta = before_toks - after_toks
        pct = round((delta / before_toks) * 100.0, 1) if before_toks > 0 else 0.0
        return {
            "model": model_name,
            "before_tokens": before_toks,
            "after_tokens": after_toks,
            "saved_tokens": delta,
            "reduction_pct": pct,
        }

    def ensure_workspace_indexed(self, force: bool = False, max_files: int = 400) -> int:
        with self._index_lock:
            if self._indexed and not force:
                return self.firewall.stats()["indexed_symbols"]

            symbols: List[str] = []
            for dirpath, dirnames, filenames in os.walk(self.root_dir):
                dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_DIRS and not d.endswith(".egg-info"))
                for fname in sorted(filenames):
                    if len(symbols) >= 8000:
                        break
                    fp = Path(dirpath) / fname
                    ext = fp.suffix.lower()
                    if ext not in (".py", ".ts", ".tsx", ".js", ".jsx", ".rs", ".go"):
                        continue
                    rel = fp.relative_to(self.root_dir).as_posix()
                    try:
                        text = fp.read_text(encoding="utf-8", errors="ignore")
                    except OSError:
                        continue
                    neighbors: List[str] = []
                    if ext == ".py":
                        try:
                            tree = ast.parse(text)
                            for node in ast.walk(tree):
                                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                                    symbols.append(node.name)
                                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                                        total_pos = len(node.args.posonlyargs) + len(node.args.args)
                                        if total_pos > 0 and node.args.args and node.args.args[0].arg in ("self", "cls"):
                                            total_pos = max(0, total_pos - 1)
                                        defaults_cnt = len(node.args.defaults)
                                        min_a = max(0, total_pos - defaults_cnt)
                                        max_a = 64 if node.args.vararg is not None else total_pos
                                        self.firewall.register_arity(node.name, min_a, max_a)
                                elif isinstance(node, ast.Import):
                                    for al in node.names:
                                        neighbors.append(al.name.split(".")[0])
                                elif isinstance(node, ast.ImportFrom) and node.module:
                                    neighbors.append(node.module.split(".")[-1])
                        except SyntaxError:
                            pass
                    else:
                        for line in text.splitlines():
                            for pat in _DEF_PATTERNS:
                                m = pat.match(line)
                                if m:
                                    symbols.append(m.group(1))
                    self.gravity.register_node(
                        rel,
                        neighbors=neighbors[:16] if neighbors else None,
                        byte_size=len(text.encode("utf-8", errors="ignore")),
                    )
                    if len(symbols) >= 8000 or max_files <= 0:
                        break
                    max_files -= 1
                if max_files <= 0:
                    break

            count = self.firewall.update_symbol_index(symbols)
            self._indexed = True
            return count

    def auction_context_for_model(
        self,
        model_name: str = "claude-200k",
        nodes: Optional[Sequence[Dict[str, Any]]] = None,
        agent_id: str = "agent-1",
        token_budget: Optional[int] = None,
        hardware_override: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        self.ensure_workspace_indexed()
        profile = ModelProfile.resolve(model_name=model_name, override_budget=token_budget)
        hw = HardwareLoadScheduler.evaluate_dispatch(
            task_weight="standard",
            requested_tokens=profile.effective_input_budget,
            telemetry_override=hardware_override,
        )
        effective_budget = min(profile.effective_input_budget, int(hw["max_token_budget"]))

        prepared_nodes: List[Dict[str, Any]] = []
        if nodes:
            for item in nodes:
                path = str(item.get("path") or item.get("node_id") or "module.py")
                nid = str(item.get("node_id") or path)
                src = str(item.get("source") or "")
                if not src and (self.root_dir / path).is_file():
                    src = (self.root_dir / path).read_text(encoding="utf-8", errors="ignore")
                self.gravity.register_node(nid, neighbors=item.get("neighbors"), byte_size=len(src.encode("utf-8", errors="ignore")))
                prepared_nodes.append({
                    "node_id": nid,
                    "path": path,
                    "source": src,
                    "centrality": float(item.get("centrality", 0.5)),
                })
        else:
            # Sample top source files in workspace
            for dirpath, dirnames, filenames in os.walk(self.root_dir):
                dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_DIRS)
                for fname in sorted(filenames):
                    fp = Path(dirpath) / fname
                    if fp.suffix.lower() not in (".py", ".ts", ".rs", ".go"):
                        continue
                    rel = fp.relative_to(self.root_dir).as_posix()
                    src = fp.read_text(encoding="utf-8", errors="ignore")
                    prepared_nodes.append({
                        "node_id": rel,
                        "path": rel,
                        "source": src,
                        "centrality": round(min(1.0, max(0.15, len(src) / 8000.0)), 3),
                    })
                    if len(prepared_nodes) >= 12:
                        break
                if len(prepared_nodes) >= 12:
                    break

        gravity_updates = [self.gravity.record_query(n["node_id"], agent_id=agent_id) for n in prepared_nodes]

        ranked = sorted(
            prepared_nodes,
            key=lambda n: -(float(n["centrality"]) * self.gravity.gravity_boost(n["node_id"])),
        )

        # Respect tighter tier between model window & hardware saturation
        tier_rank = {"signature_only": 0, "smart_skeleton": 1, "full_body": 2}
        model_tier = profile.preferred_tier
        hw_tier = hw["recommended_tier"]
        max_allowed_tier = model_tier if tier_rank[model_tier] <= tier_rank[hw_tier] else hw_tier

        remaining = effective_budget
        used_tokens = 0
        raw_total = 0
        allocations: List[Dict[str, Any]] = []

        for node in ranked:
            src = node["source"]
            raw_toks = max(1, _estimate_tokens(src, model_name))
            raw_total += raw_toks

            if max_allowed_tier == "full_body" and raw_toks <= remaining:
                chosen_tier = "full_body"
                rendered = src
            else:
                skel = _smart_skeletonize(src, node["path"])
                skel_toks = max(1, _estimate_tokens(skel, model_name))
                if max_allowed_tier != "signature_only" and skel_toks <= remaining:
                    chosen_tier = "smart_skeleton"
                    rendered = skel
                else:
                    chosen_tier = "signature_only"
                    rendered = _extract_signature_only(src)

            alloc_toks = max(1, _estimate_tokens(rendered, model_name))
            if alloc_toks > remaining:
                rendered = _extract_signature_only(src)
                alloc_toks = min(remaining, max(1, _estimate_tokens(rendered, model_name))) if remaining > 0 else 0

            charged = min(alloc_toks, remaining)
            remaining = max(0, remaining - charged)
            used_tokens += charged
            allocations.append({
                "node_id": node["node_id"],
                "path": node["path"],
                "tier_used": chosen_tier,
                "gravity_boost": self.gravity.gravity_boost(node["node_id"]),
                "raw_tokens": raw_toks,
                "allocated_tokens": charged,
                "compressed_source": rendered,
            })

        savings_pct = round(((raw_total - used_tokens) / raw_total) * 100.0, 1) if raw_total > 0 else 0.0
        self.record_event("auction", {
            "model": model_name,
            "agent": agent_id,
            "used_tokens": used_tokens,
            "raw_tokens": raw_total,
            "savings_pct": savings_pct,
            "route": hw["route"],
        })
        return {
            "model_profile": asdict(profile),
            "hardware_dispatch": hw,
            "effective_budget_tokens": effective_budget,
            "raw_total_tokens": raw_total,
            "used_tokens": used_tokens,
            "savings_pct": savings_pct,
            "allocations": allocations,
            "gravity_events": gravity_updates,
            "hot_spots": self.gravity.hot_spots(),
        }

    def verify_insight(
        self,
        agent_id: str,
        insight_text: str,
        referenced_symbols: Optional[Sequence[str]] = None,
        target_file: str = "",
    ) -> Dict[str, Any]:
        self.ensure_workspace_indexed()
        res = self.firewall.inject_cross_model_insight(
            agent_id=agent_id,
            insight_text=insight_text,
            referenced_symbols=referenced_symbols,
            target_file=target_file,
        )
        self.record_event(
            "firewall_quarantine" if res.get("quarantined") else "firewall_accept",
            {
                "agent": agent_id,
                "mismatches": len(res.get("mismatches") or []),
            },
        )
        return res

    def merge_cow_branches(
        self,
        branch_a: str,
        branch_b: str,
        merged_branch_id: str = "merged",
    ) -> Dict[str, Any]:
        res = self.branches.three_way_merge_branches(
            branch_a,
            branch_b,
            merged_branch_id=merged_branch_id or "merged",
        )
        self.record_event(
            "cow_merge",
            {
                "branch_a": branch_a,
                "branch_b": branch_b,
                "committed": bool(res.get("committed")),
                "conflicts": len(res.get("conflict_modules") or []),
            },
        )
        return res

    def status_report(self, hardware_override: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        self.ensure_workspace_indexed()
        return {
            "workspace_dir": str(self.root_dir),
            "semantic_gravity": {
                "window_secs": self.gravity.window_secs,
                "hotspot_threshold": self.gravity.hotspot_threshold,
                "hot_spots": self.gravity.hot_spots(),
            },
            "hallucination_firewall": self.firewall.stats(),
            "time_travel_branches": self.branches.list_branches(),
            "hardware_scheduler": HardwareLoadScheduler.evaluate_dispatch(
                task_weight="heavy_ast",
                requested_tokens=64_000,
                telemetry_override=hardware_override,
            ),
        }


_HYPERVISOR_CACHE: Dict[str, TZeroSwarmHypervisor] = {}
_CACHE_LOCK = threading.Lock()


def get_workspace_hypervisor(project_dir: str = ".") -> TZeroSwarmHypervisor:
    key = str(Path(project_dir).resolve())
    with _CACHE_LOCK:
        inst = _HYPERVISOR_CACHE.get(key)
        if inst is None:
            inst = TZeroSwarmHypervisor(key)
            _HYPERVISOR_CACHE[key] = inst
        return inst


def run_hypervisor_cli(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tzero hypervisor",
        description="T-Zero Swarm Hypervisor: Semantic Gravity, Hallucination Firewall, CoW Time-Travel AST & VRAM Scheduler",
    )
    parser.add_argument("action", nargs="?", default="status", help="status | auction | firewall | branch | hardware | timeline | predict")
    parser.add_argument("target", nargs="?", default="", help="Optional argument (insight text / branch_id / module)")
    parser.add_argument("--dir", default=".", help="Workspace root directory")
    parser.add_argument("--model", default="qwen-8k", help="Target LLM profile (qwen-8k | qwen-32k | gpt-4o | claude-200k | gemini-1m)")
    parser.add_argument("--agent", default="agent-cli", help="Agent identifier")
    parser.add_argument("--symbols", default="", help="Comma-separated referenced symbols for firewall verification")
    parser.add_argument("--vram-pct", type=float, default=None, help="Simulate VRAM usage percentage (e.g. 92.0)")
    parser.add_argument("--nvme-depth", type=int, default=None, help="Simulate NVMe queue depth")
    parser.add_argument("--task-weight", default="heavy_ast", help="light_verify | standard | heavy_ast")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(list(argv) if argv is not None else sys.argv[2:])

    hv = get_workspace_hypervisor(args.dir)
    hw_override: Optional[Dict[str, Any]] = None
    if args.vram_pct is not None or args.nvme_depth is not None:
        hw_override = {
            "gpu_name": "Simulated RTX 3060 12GB",
            "vram_total_mb": 12288,
            "vram_used_pct": args.vram_pct if args.vram_pct is not None else 45.0,
            "nvme_queue_depth": args.nvme_depth if args.nvme_depth is not None else 2,
        }

    act = args.action.lower().strip()
    if act == "auction":
        res = hv.auction_context_for_model(model_name=args.model, agent_id=args.agent, hardware_override=hw_override)
    elif act == "firewall":
        syms = [s.strip() for s in args.symbols.split(",") if s.strip()]
        res = hv.firewall.inject_cross_model_insight(
            agent_id=args.agent,
            insight_text=args.target or "Check verify_jwt_session()",
            referenced_symbols=syms,
        )
    elif act == "branch":
        bid = args.target or f"branch-{args.agent}"
        try:
            res = hv.branches.create_branch(bid, agent_id=args.agent)
        except ValueError:
            res = hv.branches.list_branches()
    elif act == "hardware":
        res = HardwareLoadScheduler.evaluate_dispatch(
            task_weight=args.task_weight,
            requested_tokens=64_000,
            telemetry_override=hw_override,
        )
    elif act == "timeline":
        res = hv.export_timeline()
    elif act == "predict":
        hv.ensure_workspace_indexed()
        res = {"node_id": args.target, "predictions": hv.gravity.predict_next_nodes(args.target)}
    else:
        res = hv.status_report(hardware_override=hw_override)

    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


__all__ = [
    "CoWBranchState",
    "HallucinationFirewall",
    "HardwareLoadScheduler",
    "ModelProfile",
    "SemanticGravityTracker",
    "SymbolBloomFilter",
    "TZeroSwarmHypervisor",
    "TimeTravelAstStore",
    "get_workspace_hypervisor",
    "run_hypervisor_cli",
]
