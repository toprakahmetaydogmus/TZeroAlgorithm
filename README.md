<a id="top"></a>
<!-- mcp-name: io.github.toprakahmetaydogmus/tzero -->
<div align="center">

<a href="https://tzero-indol.vercel.app">
  <img src="assets/siber_akademi_logo.png" width="88" height="88" alt="Siber Akademi — T-Zero" style="border-radius: 18px;" />
</a>

# T-Zero

**Give your AI coding assistant only the code it needs: spend fewer tokens and keep secrets on your machine.**

Local-first AST context compressor and MCP server for Cursor, Claude, Windsurf, VS Code, Antigravity, Cline and Zed.

**Latest release: [v12.4.4](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/tag/v12.4.4)**

[Live demo](https://huggingface.co/spaces/toprakke4/tzero-token-reducer) · [PyPI](https://pypi.org/project/tzero-mcp/) · [npm](https://www.npmjs.com/package/tzero-mcp) · [Downloads](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/latest) · [Web hub](https://tzero-indol.vercel.app) · [API reference](https://tzero-docs.octri.dev) · [Privacy](PRIVACY.md) · [Türkçe](docs/README.tr.md) · [日本語](docs/README.ja.md) · [简体中文](docs/README.zh.md)

[![PyPI](https://img.shields.io/pypi/v/tzero-mcp?style=flat&logo=pypi&logoColor=white)](https://pypi.org/project/tzero-mcp/)
[![npm](https://img.shields.io/npm/v/tzero-mcp?style=flat&logo=npm)](https://www.npmjs.com/package/tzero-mcp)
[![VS Code](https://img.shields.io/visual-studio-marketplace/v/siber-akademi.tzero-vscode?style=flat&logo=visualstudiocode&logoColor=white)](https://marketplace.visualstudio.com/items?itemName=siber-akademi.tzero-vscode)
[![Open VSX](https://img.shields.io/open-vsx/v/siber-akademi/tzero-vscode?style=flat&logo=openvsx&logoColor=white)](https://open-vsx.org/extension/siber-akademi/tzero-vscode)
[![Packaged with Advanced Installer](https://img.shields.io/badge/Packaged%20with-Advanced%20Installer-0078D4?style=flat&logo=windows&logoColor=white)](https://www.advancedinstaller.com/)
[![CI](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/actions/workflows/ci.yml)
[![Stars](https://img.shields.io/github/stars/toprakahmetaydogmus/TZeroAlgorithm?style=flat&logo=github&color=f59e0b)](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/stargazers)
[![PyPI Downloads](https://static.pepy.tech/personalized-badge/tzero-mcp?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads)](https://pepy.tech/projects/tzero-mcp)
[![License](https://img.shields.io/badge/license-AGPL--3.0-64748b?style=flat)](LICENSE)
<!-- M8ven MCP Compliance: https://m8ven.ai/badge/mcp/toprakahmetaydogmus/tzeroalgorithm -->

<img src="assets/tzero_terminal_benchmark.svg" alt="T-Zero terminal benchmark recording" width="100%" style="max-width: 900px;">

</div>

---

## Contents

[What it does](#what-it-does) · [Quickstart](#quickstart) · [Downloads](#downloads) · [What's new](#whats-new) · [IDE setup](#ide-setup) · [Commands](#commands) · [MCP tools](#mcp-tools) · [Languages](#languages) · [Benchmarks](#benchmarks) · [Security](#security-and-privacy) · [License](#license)

---

## Watch the trailer

<div align="center">

<a href="https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/TZeroAlgorithm-Launch-Trailer.mp4">
  <img src="https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/TZeroAlgorithm-Trailer-Poster.jpg" alt="Watch the T-Zero launch trailer" width="720">
</a>

</div>

---

## What it does

AI assistants often read far more code than a task needs. T-Zero prepares a smaller package on your computer:

1. **The file you are working on** stays complete.
2. **Its dependencies** are reduced to signatures, types and summaries.
3. **Secrets** such as API keys and database passwords are detected and masked.

```python
# Raw context (~1,420 tokens)                     # T-Zero skeleton (~185 tokens)
def verify_payment_webhook(payload, sig):         def verify_payment_webhook(payload: bytes, sig: str) -> bool:
    ... # 45 lines of HMAC, replay and DB code        # Validates webhook HMAC and replay window ...
def dispatch_invoice(order_id):                   def dispatch_invoice(order_id: str) -> InvoiceResult: ...
    ... # 68 lines of PDF and SMTP retries
```

Core analysis is free, open source and runs locally.

---

## Quickstart

```bash
pip install --upgrade tzero-mcp     # or: npm install -g tzero-mcp
tzero init --cursor                 # or: --claude, --windsurf, --vscode, --cline, --antigravity
```

Restart your editor and the T-Zero tools are available.

Zero-install MCP server:

```bash
npx -y tzero-mcp
# or
uvx tzero-mcp
```

No install at all: paste code into the [Hugging Face demo](https://huggingface.co/spaces/toprakke4/tzero-token-reducer).

---

<a id="downloads"></a>
## Downloads

All files are on the [v12.4.4 release page](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/tag/v12.4.4).

| Platform | File |
| :--- | :--- |
| Windows app package | [`TZero-v12.4.4.msix`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/TZero-v12.4.4.msix) |
| Windows portable (x64) | [`TZero-v12.4.4-Windows-x64.zip`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/TZero-v12.4.4-Windows-x64.zip) |
| Desktop studio | [`TZeroAlgorithm.exe`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/TZeroAlgorithm.exe) |
| Command line | [`TZeroCLI.exe`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/TZeroCLI.exe) |
| MCP server / installer | [`TZeroMCP.exe`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/TZeroMCP.exe) · [`AddMCP.exe`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/AddMCP.exe) |
| Local CI | [`TZeroCI.exe`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/TZeroCI.exe) |
| VS Code / Cursor | [`tzero-vscode-12.4.4.vsix`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/tzero-vscode-12.4.4.vsix) |
| Python wheel | [`tzero_mcp-12.4.4-py3-none-any.whl`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/tzero_mcp-12.4.4-py3-none-any.whl) |
| Python 3.12, Windows x64 | [`win_amd64.whl`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/tzero_mcp-12.4.4-cp312-cp312-win_amd64.whl) |
| Python 3.12, Linux x86_64 | [`manylinux_2_34_x86_64.whl`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/tzero_mcp-12.4.4-cp312-cp312-manylinux_2_34_x86_64.whl) |
| Python 3.12, macOS Apple Silicon | [`macosx_11_0_arm64.whl`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/tzero_mcp-12.4.4-cp312-cp312-macosx_11_0_arm64.whl) |
| Python 3.12, macOS Intel | [`macosx_10_12_x86_64.whl`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/tzero_mcp-12.4.4-cp312-cp312-macosx_10_12_x86_64.whl) |
| Python source | [`tzero_mcp-12.4.4.tar.gz`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/tzero_mcp-12.4.4.tar.gz) |
| npm package | [`tzero-mcp-12.4.4.tgz`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/tzero-mcp-12.4.4.tgz) |

Script installers:

```bash
# macOS / Linux
curl -fsSL https://raw.githubusercontent.com/toprakahmetaydogmus/TZeroAlgorithm/main/scripts/install/install.sh | bash
```

```powershell
# Windows PowerShell
irm https://raw.githubusercontent.com/toprakahmetaydogmus/TZeroAlgorithm/main/scripts/install/install.ps1 | iex
```

**Verify your download:** the release page lists a SHA-256 digest for every file, and most files also have a `.sha256` sidecar. `tzero upgrade --check` shows the available version and checksum; `tzero upgrade --yes` downloads, verifies and installs it.

---

<a id="whats-new"></a>
## What's new

| Version | Highlights |
| :--- | :--- |
| **[12.4.4](docs/releases/v12.4.4.md)** | Support and commercial payments are native ETH on Ethereum mainnet only. Use this instead of older installers that may still show other addresses. |
| **[12.4.3](docs/releases/v12.4.3.md)** | Tree-sitter C# pruning: properties, accessors and multi-line signatures are preserved. |
| **[12.4.2](docs/releases/v12.4.2.md)** | `tzero env` blind `.env` cloaking and execution proxy; SHA-256-verified `tzero upgrade`; OIDC trusted publishing. |
| **[12.4.1](docs/releases/v12.4.1.md)** | Security hardening: no auto-loading of repo-local native modules, MCP disk writes blocked by default, dashboard CSRF protection. |
| **[12.4.0](docs/releases/v12.4.0.md)** | Swarm Hypervisor Pro and Agency Studio (640 README blueprints, 32 skills, 24 subagents). |

Full history: [CHANGELOG](docs/CHANGELOG.md).

> **On `main`, not yet released:** a `--slim` 5-tool MCP mode, a read-only bare `tzero init`, SARIF 2.1.0 output, offline Ed25519 licensing and NVIDIA NIM routing. Install from source to try them; the packages above are v12.4.4.

---

<a id="ide-setup"></a>
## IDE setup

```bash
tzero init --cursor        # Cursor
tzero init --claude        # Claude Desktop and Claude Code
tzero init --antigravity   # Google Antigravity IDE
tzero init --windsurf      # Windsurf
tzero init --cline         # Cline / Roo Code
tzero init --vscode        # VS Code
tzero init --all           # every detected editor
code --install-extension siber-akademi.tzero-vscode
```

<details>
<summary><b>Manual MCP configuration</b> (Cursor, Claude Desktop, Zed and other clients)</summary>

```json
{
  "mcpServers": {
    "tzero": {
      "command": "uvx",
      "args": ["tzero-mcp"]
    }
  }
}
```

With a pip install, use `"command": "python", "args": ["-m", "tzero_mcp"]`.

- Cursor: `.cursor/mcp.json`
- Claude Desktop: `%APPDATA%\Claude\claude_desktop_config.json` (Windows) or `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS)

</details>

---

## Commands

| Goal | Command |
| :--- | :--- |
| Build a context tree | `tzero --tree . --out context.txt` |
| Audit code quality | `tzero --audit .` |
| Search the codebase | `tzero --search "payment webhook"` |
| Check change impact | `tzero --impact SYMBOL` |
| Open the desktop studio | `tzero-gui` |
| Inspect `.env` without exposing values | `tzero env inspect` |
| Run with secrets, output scrubbed | `tzero env run -- <cmd>` |
| Run local CI before pushing | `tzero local-ci --quick` |
| Install the pre-push hook | `tzero local-ci --install-hook` |
| Profile the repo and pick an agent squad | `tzero agency` |
| Review a diff offline | `tzero agency pr-review` |
| Check the Swarm Hypervisor | `tzero hypervisor status --json` |
| Detect invented symbols | `tzero --hallucination-check "import math; x = math.sqrt(25)"` |

Run `tzero --help` for the full list.

The hallucination check is static verification against your project's symbols, the standard library and dependency manifests. See [the method and scenario benchmark](docs/ZERO_HALLUCINATION_PROOF.md); it does not guarantee that model output is correct.

---

<a id="mcp-tools"></a>
## MCP tools

The default mode exposes **22 tools**. Set `TZERO_MCP_TOOL_MODE=all` for all **58**. Tools that write to disk are blocked unless you set `TZERO_MCP_ALLOW_WRITES=1`.

<details>
<summary><b>Show the 22 default tools</b></summary>

| Tool Name | Scope | Purpose |
| :--- | :---: | :--- |
| `search_tools` | Discovery | Dynamic catalog discovery exposing all 58 runtime MCP tools on demand. |
| `build_project_context` | Context | Builds a hierarchical context tree. Token reduction varies with the selected files and context tier. |
| `prune_code_snippet` | Slicer | Strips method bodies on-the-fly, leaving only clean AST signatures. |
| `manage_architecture_rules` | Governance | Defines and manages active architectural boundary rules in `tzero.rules.json`. |
| `enforce_architecture_rules` | Governance | Validates architectural layer rules and prevents cyclic or illegal cross-layer imports. |
| `generate_architecture_blueprint` | Architecture | Generates complete `ARCHITECTURE.md` with auto-generated Mermaid component diagrams. |
| `analyze_code_dependencies` | Dependencies | Extracts import/export DAG, internal dependencies, and external packages. |
| `analyze_change_impact` | Architecture | Scores downstream blast radius (0-100) and lists dependent files before editing. |
| `search_codebase` | Search | 100% offline lexical BM25 + TF-IDF hybrid code search (no cloud embedding fees). |
| `audit_code_quality` | Linter | Runs static AST code smell checks and Shannon entropy secret scans. |
| `verify_security_guard` | Security | Scans workspace for high-entropy tokens, private keys, and API credentials. |
| `estimate_token_cost` | FinOps | Estimates input cost from token counts and configured rates. |
| `query_memory_store` | Memory | Searches semantic vector-quantized virtual memory triplets (`<|tzero:mem:...|>`). |
| `manage_memory_store` | Memory | Consolidates, prunes, and manages persistent semantic memory triplets. |
| `orchestrate_agent_swarm` | Multi-Agent | Coordinates multi-agent PBFT consensus and task routing across workspace subagents. |
| `build_ast_snapshot` | Snapshot | Pre-computes sub-8ms cached AST snapshot bundle for instantaneous agent ingestion. |
| `heal_hallucinated_code` | Reality | Self-healing AST corrector that repairs hallucinated method calls and phantom imports. |
| `prove_zero_hallucination` | Reality | Runs the built-in hallucination-detection scenario benchmark. |
| `transpile_model_bridge` | Polyglot | Transpiles Python dataclasses and Pydantic schemas to TypeScript, Rust, Go, Swift, and Kotlin. |
| `diagnose_and_heal_system` | Doctor | Self-healing operating system doctor fixing environment, zombie processes, and ASTs. |
| `generate_architectural_passport` | Architecture | Synthesizes high-density AST structural passport for files and modules. |
| `execute_codebase_workflow` | Omni-Router | Unified router executing composite multi-step codebase workflows. |

</details>

---

<a id="languages"></a>
## Languages

| Language | Analysis Technique | What is Preserved | What is Pruned |
| :--- | :---: | :--- | :--- |
| **Python** | **100% Native AST (`ast` module)** | Classes, methods, parameter types, return hints, decorators, docstrings, imports | Function bodies (`def foo(): ...`) |
| **TypeScript / JavaScript** | **Heuristic Grammar & Regex** | `interface`, `type`, `export class`, function headers, JSDoc comments | Function/method implementation blocks |
| **Go** | **Heuristic Grammar & Regex** | `type struct`, `type interface`, `func` signatures, package declarations | Internal function logic |
| **Rust** | **Heuristic Grammar & Regex** | `struct`, `enum`, `trait`, `pub fn` signatures, doc-comments | Function bodies (`fn bar() { ... }`) |
| **C# (`.cs`)** | **Tree-sitter C#** with a heuristic fallback for unavailable parsers or invalid syntax | Namespace and type declarations, properties and accessors, and multi-line method signatures | Method and accessor bodies, expression bodies, and field/property initializers. Avalonia `.axaml` is outside this parser's scope. |
| **SQL / Prisma / GraphQL** | **Declarative Schema Reducer** | Table columns, primary/foreign keys, types, mutations, query contracts | Inline seed data, boilerplate migrations |

A native [Rust core](crates/tzero_core) accelerates pruning, token counting and secret scanning when available, with a pure-Python fallback.

---

## Benchmarks

Small, reproducible experiments. Each one measures something narrow, so read the scope column before quoting a number.

| Experiment | Result | Scope and limits |
| :--- | :--- | :--- |
| [Whole-repository snapshot](docs/REAL_PC_BENCHMARK_REPORT.md) (Nov 14) | 1,790,208 → 98,461 tokens (**94.5% fewer**) | 352 files, `cl100k_base`. Compares two views of the whole repo, not per-request savings. |
| [Targeted methods, Gemini 3.8 Flash Low](docs/benchmark-gemini-38-flash-low-2026-11-23.json) | 9/9 correct in both runs; code tokens 4,361 → 127 (**97.1% fewer**), total CLI input **16.5% fewer** | One file, three questions, symbols picked in advance. |
| [AST skeleton, Nemotron 3.5 Lightning](docs/benchmark-context-ab-2026-11-23.json) | **24.4% fewer** input tokens; interface questions 3/3, implementation questions **0/3** | Synthetic fixtures. Skeletons drop function bodies, so keep the source when behavior matters. |
| [Same questions, full target function](docs/benchmark-context-targeted-2026-11-23.json) | 3/3 correct; 1,110 → 455 tokens (**59.0% fewer**) | Symbols picked in advance. |
| [Autonomous pytest diagnosis](docs/benchmark-autonomous-pytest-2026-11-24.json) | 3/3 with and without T-Zero; **the agent never called the T-Zero tools** | Six runs. When unguided, the model preferred plain file reads. |

Actual savings depend on the task and on what your assistant would otherwise read.

---

## Security and privacy

### OS-Native Credential Storage:
T-Zero uses platform-native secret vaults:
- **Windows:** Windows Credential Manager
- **macOS:** macOS Keychain
- **Linux:** Secret Service API / libsecret

### High-Entropy Secret Scanner ($H \ge 4.75$):
- Analyzes candidate strings using Shannon entropy:
  $$H(X) = -\sum_{i=1}^{n} P(x_i) \log_2 P(x_i)$$
- Strings with entropy $H \ge 4.75$ combined with credential prefixes (`sk-`, `ghp_`, `AKIA`, `postgres://`) are automatically flagged and masked to prevent leakage.
- **Dependency checks:** If a Python dependency is missing, T-Zero prints an installation command for the user to review and run.
- **Local analysis & network access:** AST pruning, Shannon entropy secret scanning, and BM25 lexical search run locally. Optional AI-assisted generation sends prompts, file paths, dependency relationships, and code excerpts only to the provider you configure or explicitly select — missing keys and remote provider errors fall back locally to the AST engine without automatic retries. Package and tokenizer downloads, optional DuckDuckGo web search, public GitHub/PyPI/npm project metrics, and hosted demos can also use the network. System repair tools can change local state when explicitly invoked. See [Privacy and network behavior](PRIVACY.md) for details.

### Git hooks & PATH setup

Git reminder hooks are opt-in (`python scripts/welcome.py --install-star-hooks`). Installation and normal startup do not change `core.hooksPath`, and the optional command refuses any existing hook manager or active hooks. If an older T-Zero install set local `core.hooksPath` to `.githooks`, inspect `git config --show-origin --get-all core.hooksPath` and run `git config --local --unset core.hooksPath` to restore default lookup.

If a Python installation of T-Zero is missing from your PATH, run `python -m tzero.tzero_deps --add-to-path` (`py -m tzero.tzero_deps --add-to-path` on Windows, or `--shell bash` / `--shell zsh` on Unix) and open a new terminal.

### Security advisory (`npm tzero-mcp@12.3.0`)

GitHub flags **npm `tzero-mcp@12.3.0`** in [GHSA-pm3r-rxg9-cj5j](https://github.com/advisories/GHSA-pm3r-rxg9-cj5j). If you installed or ran that version, follow GitHub's remediation guidance (the advisory lists no patched release). That earlier tagged source automatically sent prompts to Pollinations when local Ollama was unavailable; that fallback was removed in later releases. See [the static review](SECURITY-REVIEW.md), [v12.3.1 notes](docs/releases/v12.3.1.md), and [v12.3.5 security release notes](docs/releases/v12.3.5.md) for current safeguards.

---

<a id="support-tzero"></a>
## Support T-Zero

T-Zero is built by **Toprak Ahmet Aydoğmuş** (Siber Akademi). If it saves you tokens:

- ⭐ [Star the repository](https://github.com/toprakahmetaydogmus/TZeroAlgorithm)
- 💖 [Sponsor on GitHub](https://github.com/sponsors/toprakahmetaydogmus)
- 🌐 [Support hub](https://tzero-indol.vercel.app/#support) · [hopp.bio/siberegitim](https://hopp.bio/siberegitim)

<details>
<summary><b>Ethereum (ETH, Ethereum mainnet only)</b></summary>

<div align="center">

<img src="assets/qr_ethereum.svg" width="180" height="180" alt="Ethereum QR code">

`0xF36Cd453f9F2bE91647C006C46ff66fB41d9F0c5`

[Send with a Web3 wallet](ethereum:0xF36Cd453f9F2bE91647C006C46ff66fB41d9F0c5) · [Etherscan](https://etherscan.io/address/0xF36Cd453f9F2bE91647C006C46ff66fB41d9F0c5)

</div>

</details>

---

## Commercial licensing

To use T-Zero without AGPL-3.0 obligations, see [ENTERPRISE.md](ENTERPRISE.md): team, OEM/enterprise and sponsor tiers, settled in ETH on Ethereum mainnet.

## AI tools disclosure

AI coding assistants (Google Antigravity, Gemini and Claude) were used for scaffolding, test generation, packaging scripts and security remediation. The core AST pruning architecture and final code review were authored and verified by the maintainer. Windows packages are built with [Advanced Installer](https://www.advancedinstaller.com/) by Caphyon, under a project license.

---

<a id="license"></a>
## License

[GNU AGPL-3.0-only](LICENSE), with attribution and Section 7 terms in [NOTICE](NOTICE). Releases published before the AGPL transition keep the license they shipped with.

**Author:** Toprak Ahmet Aydoğmuş · [Siber Akademi](https://hopp.bio/siberegitim) · [LinkedIn](https://linkedin.com/in/toprak-ahmet-aydo%C4%9Fmu%C5%9F-60462534b/)

Docs for AI agents: [llms.txt](llms.txt) · [AI_INSPECTION.md](AI_INSPECTION.md) · [AGENTS.md](AGENTS.md)

<a href="https://www.producthunt.com/products/tzeroalgorithm"><img src="assets/product_hunt_badge.png" width="120" alt="T-Zero on Product Hunt"></a>
<a href="https://glama.ai/mcp/servers/toprakahmetaydogmus/TZeroAlgorithm"><img src="https://img.shields.io/badge/Glama-MCP%20server-8b5cf6?style=flat" alt="T-Zero on Glama"></a>
