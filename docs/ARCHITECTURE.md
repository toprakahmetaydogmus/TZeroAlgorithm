# T-Zero Architecture Overview

T-Zero is a local-first AST context engine and Model Context Protocol (MCP) server. It turns source trees into compact, typed context payloads so AI coding agents can read less while keeping the structure they need.

## Module map

| Layer | Module(s) | Responsibility |
| :--- | :--- | :--- |
| **MCP server** | `tzero/tzero_mcp.py`, `addmcp.py` | Exposes 22 canonical MCP tools (58 in `--all`, 5 in `--slim`), prompts, resources, and IDE auto-configuration. |
| **CLI** | `tzero/tzero_v3.py`, `main.py` | `tzero --scan`, `--tree`, `--pipe`, `--audit`, `--benchmark`, `--cost`, `--init`, `--sync`. |
| **AST pruning** | `tzero/tzero_polyglot.py`, `tzero/tzero_v3.py` (`TokenReducer`) | Native Python `ast` plus heuristic/tree-sitter reducers for TypeScript/JS, Go, Rust, C#, SQL/Prisma/GraphQL. |
| **Context packing** | `tzero/tzero_packer.py` | `TokenBudgetPacker`, `pack_workspace`, `pack_python_symbols`: centrality-ranked multi-tier packing (`T-1` raw → `T-2` light → `T-3` ultra → `T-4` signatures). |
| **Benchmarking** | `tzero/tzero_benchmark.py`, `tzero/tzero_cost.py`, `tzero/tzero_task_benchmark.py` | Measured per-file BPE tier totals (`measurement: measured|modeled`), tokenizer reporting, ROI and task benchmarks. |
| **Security** | `tzero/tzero_security.py`, `tzero/tzero_guard.py`, `tzero/tzero_env_cloak.py` | Shannon-entropy secret scanner (H ≥ 4.75), regex credential rules, blind `.env` cloaking. |
| **Path safety** | `tzero/tzero_paths.py` | `path_within()` normalises paths with `realpath`+`normcase` and is safe across Windows drives. |
| **Search / memory** | `tzero/tzero_features.py`, `tzero/tzero_jarvis/` | Offline BM25 + TF-IDF lexical code search, local semantic memory stores. |
| **Licensing** | `tzero/tzero_license.py` | Offline Ed25519 (`TZERO1.…`) verification; community (AGPL-3.0) tier works with no license. |
| **Rust core** | `crates/tzero_core/`, `crates/tzero-guard/` | Optional native acceleration (AST pruning, BM25, entropy guard, WASM guard). Pure-Python fallback keeps everything functional. |

## Context reduction pipeline

```mermaid
flowchart LR
    SRC["Workspace source"] --> SCAN["CodebaseScanner / TokenBudgetPacker.scan_workspace"]
    SCAN --> TIERS["Per-file tiers: T-1 raw, T-2 light, T-3 ultra, T-4 signatures"]
    TIERS --> BPE["Exact BPE token count (tiktoken o200k_base, char fallback)"]
    BPE --> PACK["pack / render bundle or MCP tool output"]
    PACK --> OUT["MCP tool result / CLI output"]
```

## Measurement rules

- `run_benchmark()` sums the exact BPE tokens of each file's actual tier output for any non-empty workspace and reports `measurement: "measured"`.
- Empty directories keep a deterministic modeled ratio and report `measurement: "modeled"`.
- `tzero --scan --format json` reports the `tokenizer` it used (`tiktoken (o200k_base)` or `approx_chars_div_3.8`).
- Claims in README and release notes are guarded by `tests/test_claims_consistency.py`; installer checksums are verified by `scripts/sync_installer_hashes.py`.
