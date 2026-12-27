# Offline Processing & Telemetry Audit

**Scope:** T-Zero 12.4.6 free core (`tzero-mcp`, `tzero` CLI, MCP server) — default code paths.
**Audit method:** static inspection of imports, URL literals and HTTP call sites across `tzero/` (2026-12-26).

## Default runtime path is local and network-silent

The core context pipeline (`tzero_sec_ast.py`, `tzero_polyglot.py`, `tzero_packer.py`,
`tzero_benchmark.py`, `tzero_cost.py`, `tzero_security.py`, `tzero_v3.py` scan/audit/tree/pipe)
performs no HTTP requests. There is no analytics or usage-tracking endpoint in the codebase:
the only telemetry is a local SQLite ledger.

| Component | Network calls | When |
| :--- | :--- | :--- |
| AST pruning, context packing, `--scan`, `--tree`, `--pipe`, `--audit`, `--token-diff` | none | always local |
| `tzero --benchmark`, `--cost` | none | always local (CSV/SVG written locally) |
| MCP tools (`build_project_context`, `prune_code_snippet`, `search_codebase`, `verify_security_guard`, `audit_code_quality`, …) | none by default | `use_ai=True` opts in to a configured provider |
| `tiktoken` token counts | first-use encoding download | cache once (e.g. build into the venv) for air-gapped runs; fallback is `len/4` |
| Local telemetry (`tzero/tzero_telemetry.py`) | none — SQLite only | `<workspace>/.tzero/telemetry.db`; disable with `TZERO_TELEMETRY=0`, override path with `TZERO_TELEMETRY_DB` |
| `tzero/tzero_growth.py` (community stats) | GitHub / npm / PyPI APIs | explicit growth/promo commands only, with TTL cache and offline fallback |
| `tzero/tzero_license.py::activate_eth_license` | license verifier POST | only when running `tzero activate <tx>`; offline Ed25519 verification itself is local |
| `tzero/tzero_task_benchmark.py` | Ollama `127.0.0.1:11434` or NVIDIA NIM | only with `--ollama` or `--nim` / `--nvidia-model`; default offline |
| `tzero/tzero_jarvis/zero_key_router.py` | Ollama `127.0.0.1:11434` only; no implicit third-party fallback | `query_intelligence` returns `provider: "unavailable"` / `fallback: "none"` when Ollama is down; `search_duckduckgo_free` is explicit opt-in and skipped when `TZERO_DISABLE_NETWORK` is truthy |
| `tzero/tzero_proxy.py` (Pro) | configured upstream LLM API | only while the proxy is running |
| `tzero --update` / `tzero upgrade --yes` | GitHub Releases / PyPI | explicit user action |
| `tzero share` | opens a browser URL | explicit user action |
| Web search helper | DuckDuckGo | explicit invocation only |

## Disable local telemetry for clean evaluations

```bash
TZERO_TELEMETRY=0 tzero --token-diff . --format json
```

`TZERO_TELEMETRY=0` (also `false`, `off`, `no`) skips writing the SQLite ledger; no network is
involved either way. `tzero --telemetry . --format json` reads the local ledger.

## Reproducible token diff / benchmark (one command)

```bash
# Single file (exact same tokenizer on raw and pruned strings)
tzero --token-diff path/to/file.py --format json

# Whole workspace (measured per-file BPE tier totals, 400-file cap by default)
python -m tzero.tzero_benchmark . --json
tzero --token-diff . --format json --max-files 0   # 0 = unlimited

# Regenerate the terminal SVG from the measured scan
python -m tzero.tzero_benchmark .
```

Every JSON payload reports `raw_tokens`, `pruned_tokens`, `savings_pct` and `tokenizer`
(`tiktoken (o200k_base)` when installed, otherwise `approx_chars_div_4`/`approx_chars_div_3.8`),
plus `measurement: measured|modeled` for workspace benchmarks. No network access is required
after `tiktoken` encodings are cached.
