<a id="top"></a>
<!-- mcp-name: io.github.toprakahmetaydogmus/tzero -->
<div align="center">

<a href="https://tzero-indol.vercel.app">
  <img src="assets/siber_akademi_logo.png" width="88" height="88" alt="Siber Akademi — T-Zero" style="border-radius: 18px;" />
</a>

# T-Zero

**Local-first AST context-pruning engine, 22-tool MCP server (58 runtime tools) & Rust/WASM security core — slash LLM token waste by up to 94.5%.**

*Zero cloud upload. Works out of the box with Claude Code, Cursor, Windsurf, VS Code, Cline, Antigravity IDE, and Zed.*

**[Get Your License](https://tzero-indol.vercel.app/#license-portal)** &bull; **[Pricing / Enterprise](https://tzero-indol.vercel.app/#enterprise)** &bull; **[Live Benchmark Hub](https://tzero-indol.vercel.app)** &bull; **[Hugging Face Demo](https://huggingface.co/spaces/toprakke4/tzero-token-reducer)** &bull; **[Latest: v12.4.5](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/tag/v12.4.5)** &bull; **[API Reference](https://tzero-docs.octri.dev)** &bull; **[Privacy](PRIVACY.md)** &bull; **[Türkçe](docs/README.tr.md)** &bull; **[日本語](docs/README.ja.md)** &bull; **[简体中文](docs/README.zh.md)**

[![Get Your License](https://img.shields.io/badge/Get_Your_License-Pro_%26_Enterprise-10b1056?style=for-the-badge&logo=vercel&logoColor=white)](https://tzero-indol.vercel.app/#license-portal)
[![14-Day Free Trial](https://img.shields.io/badge/Free_Trial-14_Days_Pro-38bdf8?style=for-the-badge)](https://tzero-indol.vercel.app/#enterprise)

[![PyPI Pro](https://img.shields.io/pypi/v/tzero-pro?label=tzero-pro&style=flat&logo=pypi&logoColor=white&color=10b1056)](https://pypi.org/project/tzero-pro/)
[![PyPI Free](https://img.shields.io/pypi/v/tzero-mcp?label=tzero-mcp&style=flat&logo=pypi&logoColor=white)](https://pypi.org/project/tzero-mcp/)
[![Open VSX](https://img.shields.io/open-vsx/v/siber-akademi/tzero-vscode?style=flat&logo=openvsx&logoColor=white)](https://open-vsx.org/extension/siber-akademi/tzero-vscode)
[![VS Code](https://img.shields.io/visual-studio-marketplace/v/siber-akademi.tzero-vscode?style=flat&logo=visualstudiocode&logoColor=white)](https://marketplace.visualstudio.com/items?itemName=siber-akademi.tzero-vscode)
[![Stars](https://img.shields.io/github/stars/toprakahmetaydogmus/TZeroAlgorithm?style=flat&logo=github&color=f59e0b)](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/stargazers)
[![CodeQL](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/actions/workflows/codeql.yml)
[![CI](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-AGPL--3.0-64748b?style=flat)](LICENSE)


<!-- M8ven MCP Compliance: https://m8ven.ai/badge/mcp/toprakahmetaydogmus/tzeroalgorithm -->

</div>

---

## Quick Start

```bash
# Pro binary wheels (compiled Rust/PyO3 core + commercial license gate)
pip install tzero-pro

# Free open-source core (AGPL-3.0, forever free)
pip install tzero-mcp && tzero init --all

# VS Code Marketplace / Open VSX
code --install-extension siber-akademi.tzero-vscode
```

> **Note:** Automated npm publishing for `tzero-pro` is temporarily paused; use **PyPI (`tzero-pro` / `tzero-mcp`)**, **VS Code Marketplace**, or **Open VSX** above.
> Using T-Zero commercially or want Pro features? [Get a license](https://tzero-indol.vercel.app/#enterprise) · [Compare Free vs. Pro](#free-vs-pro-open-core)

---

## Architecture Flow

```mermaid
flowchart LR
    IDE["IDE / AI Agent<br/>(Claude Code, Cursor, VS Code)"] --> MCP["TZero MCP Server<br/>(22-Tool Core)"]
    MCP --> PRUNE["AST Pruner<br/>(Up to 94.5% Reduction)"]
    PRUNE --> CLOAK["EnvCloak<br/>(Zero-Leak Secret Audit)"]
    CLOAK --> GUARD["tzero_guard.wasm<br/>(180.5 kB Rust/Ed25519)"]
    GUARD --> LLM["Target LLM<br/>(Claude · GPT · Gemini · Local)"]
```

---

## Before vs. After (Raw Context vs. TZeroAlgorithm)

| Dimension | Raw LLM Context | TZeroAlgorithm |
| :--- | :--- | :--- |
| **Token usage** | Full file bodies sent repeatedly (100%) | Active file intact + pruned AST signatures (up to **-94.5%**) |
| **Boilerplate noise** | Loop internals, dead branches, filler code | Stripped deterministically via AST |
| **Context latency** | Larger payloads, slower TTFT | Smaller payloads, faster responses |
| **Secret leakage protection** | None (raw `.env` / keys risk leaking) | Local Zero-Leak audit & **EnvCloak** masking |
| **Semantic preservation** | Often diluted by irrelevant files | Exact typed signatures & contracts preserved |

---

## Ecosystem Comparison Matrix

| Capability | TZeroAlgorithm | Grep / Naive Chunking | Cloud-Only Context Tools |
| :--- | :---: | :---: | :---: |
| **Local-first privacy (no repo upload)** | ✓ | ✓ | — |
| **AST signature accuracy** | ✓ | — | Varies |
| **Native MCP server** | ✓ | — | Limited |
| **Hardened Rust/WASM core (`180.5 kB`)** | ✓ | — | — |
| **Multi-GPU / VRAM scheduling (Pro)** | ✓ | — | — |

---

## Watch the Trailer


https://github.com/user-attachments/assets/3f4b6e82-d159-467e-be91-aaea7a5fbcd0


---

## What Is T-Zero? (Explained Simply)

Imagine asking a friend to fix one sentence on **page 42 of a 500-page book**. Instead of showing them page 42, you hand them the entire 500-page book every single time you ask a question. They would read slowly, get overwhelmed, and might even charge you by the page.

That is what normally happens when you use an AI coding assistant (like Cursor, Claude, Copilot, or Windsurf).

**T-Zero fixes that.** Before your editor sends your project to an AI, T-Zero sits quietly on your computer and prepares a clean package:
1. It keeps **the exact file you are editing** completely intact.
2. It turns the **other files in your project** into a short, tidy outline (just names and summaries — no clutter).
3. It checks for **accidentally pasted passwords or API keys** so sensitive info does not leave your computer.

### Why Use It? (Zero Jargon)

| Benefit | What it means for you |
| :--- | :--- |
| **Your AI limits last much longer** | Instead of feeding thousands of lines of noise to the AI, T-Zero cuts out 85–95% of extra text — saving your plan limits and API budget. |
| **Safer by default** | Scans your files locally for secrets (like API keys or database passwords) before anything reaches an AI model. |
| **Smarter, less confused AI** | With less clutter in front of it, the AI stays focused on your task and stops inventing functions that do not exist. |
| **100% free & runs on your machine** | Core code analysis and secret scanning happen locally on your own computer with no subscription or extra AI account. |

### How It Looks in Practice

```text
Without T-Zero:
  You: "Fix the checkout button"
  AI reads: 50 files in full (10,000+ lines)  -->  Slow, expensive, hits usage limits quickly

With T-Zero:
  You: "Fix the checkout button"
  AI reads: Checkout code in full + a tiny 1-page map of the rest  -->  Fast, accurate, minimal cost
```

### Get Started in 3 Easy Ways (Pick What Suits You)

1. **Just want to try it in your browser? (No installation)**
   Open the **[Hugging Face Live Demo](https://huggingface.co/spaces/toprakke4/tzero-token-reducer)** or **[Web Benchmark Hub](https://tzero-indol.vercel.app)**, paste any code, and watch T-Zero shrink it instantly.

2. **Prefer a clickable installer or desktop app? (Windows)**
   Download the **[Windows App Package (`TZero-v12.4.4.msix`)](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/TZero-v12.4.4.msix)** or the **[portable ZIP (`TZero-v12.4.5-Windows-x64.zip`)](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.7/TZero-v12.4.7-Windows-x64.zip)** (built with **[Advanced Installer](https://www.advancedinstaller.com/)**) — or launch the desktop studio anytime with `tzero-gui`.

3. **Already use Cursor, Claude, Windsurf, or VS Code? (2 commands)**
   ```bash
   pip install --upgrade tzero-mcp
   tzero init --all            # or target one editor: tzero init --cursor / --claude-code / --vscode
   ```
   `tzero init` (no flags) lists detected editors without modifying anything. `tzero init --all` detects your installed AI code editors and connects T-Zero for you in one second.
   *Stay updated anytime with SHA-256 verification:* run `tzero upgrade --yes` (or `npx -y tzero-mcp@latest` / `winget upgrade SiberAkademi.TZero`).

> ⭐ **If T-Zero helps you save AI limits or keeps your workflow cleaner, [star the repo on GitHub](https://github.com/toprakahmetaydogmus/TZeroAlgorithm)** — it helps more people find free, local developer tools.

---

<a id="free-vs-pro-open-core"></a>
## Free vs. Pro & Commercial Licensing (Open-Core)

The core AST context pruner, local secret scanner, and standard MCP server are **free forever for individuals and open-source projects under AGPL-3.0**.

All **hallucination-reduction engines, self-healing supervisors, multi-agent orchestration, proxy/GPU scheduling, CI/CD automation, cryptographic federation, and commercial/enterprise use** require a paid **TZeroAlgorithm Pro** or **Enterprise Commercial License** (providing an **AGPL-3.0 exemption**).

| Capability | Free (`tzero-mcp`, AGPL-3.0) | Pro (`tzero-pro`, Commercial) | Enterprise (Custom) |
| :--- | :---: | :---: | :---: |
| **AST token pruning & context tree** (`--scan`, `--tree`, `--pipe`, `--clip`, `--export-repomap`) | ✅ | ✅ | ✅ |
| **Standard MCP server** (`--mcp`, `tzero init`) | ✅ | ✅ | ✅ |
| **Zero-Leak secret audit** (`--audit`) & **EnvCloak inspect** | ✅ | ✅ | ✅ |
| **Local semantic search & ROI cost calculator** | ✅ | ✅ | ✅ |
| **IDE rule export** (`--sync`, `tzero rules`) | ✅ | ✅ | ✅ |
| **Hallucination check & Reality-Lock** (`--hallucination-check`, `--hc`) | — | ✅ | ✅ |
| **Zero-Hallucination Proof Benchmark** (`--prove-zero-hallucination`) | — | ✅ | ✅ |
| **AST Hallucination Guard & Grounding Contract** (`--guard`, `--grounding-contract`) | — | ✅ | ✅ |
| **Self-Healing AST Supervisor** (`--fix`, `--supervise`) | — | ✅ | ✅ |
| **Live Context & Blind Upstream Proxy** (`tzero proxy`) | — | ✅ | ✅ |
| **Swarm Hypervisor & Multi-GPU/VRAM Scheduler** (`tzero hypervisor`) | — | ✅ | ✅ |
| **Autonomous Multi-Agent Swarm & Neural Cortex** (`--neural`, `--swarm`, `--forge`) | — | ✅ | ✅ |
| **T-Zero Agency Orchestrator** (`tzero agency`, `--agency-run`, `--agency-export`, `--agency-readme`) | — | ✅ | ✅ |
| **Cryptographic Multi-Repo AST Federation** (`--federation`) | — | ✅ | ✅ |
| **Turbo Overdrive Cache Accelerator** (`--turbo`) | — | ✅ | ✅ |
| **CI/CD Automation, Mutation, SemVer Contracts & Merge Healer** | — | ✅ | ✅ |
| **Token Budget Optimizer & Packer** (`--budget`, `--pack`) | — | ✅ | ✅ |
| **Polyglot Type Bridge & Reverse Transpiler** (`--bridge`, `--bridge-reverse`) | — | ✅ | ✅ |
| **Enterprise T-4 Boundary Gate & Governance Orchestrator** | — | ✅ | ✅ |
| **AGPL-3.0 Commercial Exemption** | — | ✅ | ✅ |
| **On-Prem / Private Source / SSO / SLA & Formal Invoice** | — | — | ✅ |
| **Device limit** | Unlimited (personal/OSS) | Up to 3 devices (HMAC bound) | Unlimited / Custom seats |

> **Commercial Use & Legal Compliance Notice**
>
> T-Zero's open-source core is licensed strictly under **GNU AGPL-3.0**. Any company, agency, SaaS provider, or commercial organization that:
> - embeds, integrates, or deploys T-Zero in proprietary/closed-source products or internal commercial infrastructure without complying with AGPL-3.0 copyleft obligations,
> - uses Pro-gated features without a valid Ed25519-signed commercial license, or
> - tampers with, bypasses, or redistributes license verification mechanisms
>
> is in **breach of copyright and license terms**. Unauthorized commercial use is actively monitored and **we reserve the right to pursue full legal remedies**, including cease-and-desist notices, DMCA takedowns, statutory damages, and formal litigation.
>
> **Stay compliant in 60 seconds:** Purchase a Pro license below or email **`toprakahmetileq@gmail.com`** for an Enterprise agreement / formal invoice.

### Pro Pricing (USDC on Base / Arbitrum One — ~$0.01 Gas Fee)

Send **native USDC on Base or Arbitrum One** (recommended: ~\$0.01 gas, exact 1:1 USD pricing, zero slippage) — or **ETH / USDC / USDT on Ethereum Mainnet** — to the same EVM wallet address:

```text
0xF36Cd453f9F2bE91647C006C46ff66fB41d9F0c5
```

| Network | Asset | Contract / Note |
| :--- | :--- | :--- |
| **Base (Recommended)** | Native USDC | `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913` (~\$0.01 fee) |
| **Arbitrum One** | Native USDC | `0xaf88d065e77c8cC2239327C5EDb3A432268e5831` (~\$0.01 fee) |
| **Ethereum Mainnet** | ETH / USDC / USDT | Fallback (higher L1 gas; ±3% ETH slippage tolerance) |

| Plan | Exact Price | Minimum Accepted (-3%) | Duration |
| :--- | :---: | :---: | :---: |
| **1 Month** | \$20 USDC | \$19.40 | 30 days |
| **2 Months** | \$40 USDC | \$38.80 | 60 days |
| **5 Months (Best Value)** | \$80 USDC | \$77.60 | **150 days** (+1 month bonus) |
| **Enterprise / OEM** | Custom | Invoice / Crypto | 1 year + SLA |

```bash
# Instant automated activation after 3+ confirmations (default chain: base)
tzero login <TX_HASH> --chain base
# Or manually issued key:
tzero login TZERO1.<payload>.<sig>

# Stack additional time onto an active license
tzero renew <TX_HASH> --chain base

# Check active plan, days remaining & device status
tzero status

# Revert to free Core tier on this machine
tzero deactivate
```

> **Get Your License / Verify Key / Download `.tzerolic`:** **[https://tzero-indol.vercel.app/#license-portal](https://tzero-indol.vercel.app/#license-portal)**
>
> **Enterprise / Invoice / Manual Key:** Email **`toprakahmetileq@gmail.com`** · Web: **[https://tzero-indol.vercel.app/#enterprise](https://tzero-indol.vercel.app/#enterprise)**
>
> **Pinning `v10.x` legacy dist-tag (maintainers):**
> ```bash
> npm dist-tag add tzero-mcp@10.7.4 legacy
> ```


<details>
<summary>🧭 <b>Jump to Advanced & Technical Sections</b> (Architecture, Benchmarks, 22 MCP Tools, Security Proofs)</summary>

- **Overview & Quickstart:** [Advanced Technical Overview](#advanced-documentation) &bull; [10-Second Code Proof](#visual-proof) &bull; [Developer Quickstart](#developer-quickstart)
- **Core Platform:** [Executive Summary & Tool Matrix](#why-t-zero) &bull; [T-Zero Agency & Swarm Hypervisor Pro](#tzero-agency) &bull; [1-Click IDE Setup](#universal-1-click-ide-setup)
- **Capabilities & Tools:** [22 Canonical MCP Tools](#the-22-canonical-mcp-tools) &bull; [Language Support](#language-support-breakdown) &bull; [Turbo Overdrive](#turbo-overdrive-burst-accelerator) &bull; [Subagent Swarm](#autonomous-dynamic-subagent-swarm)
- **Architecture:** [Architecture Overview](docs/ARCHITECTURE.md)
- **Proofs & Security:** [Empirical Benchmarks](#task-completion-benchmark) &bull; [Tool Quality (TDQS)](#tdqs-certification) &bull; [Reality-Lock (0% Hallucination)](#pre-flight-reality-lock) &bull; [Security & Secret Scanner](#security-architecture)
- **Ecosystem & Support:** [Local CI Shield](#tzero-local-ci) &bull; [PC-Fixer Doctor](#tzero-pc-fixer) &bull; [Rust Hybrid Core](#rust-hybrid-core) &bull; [Support & Donations](#support-tzero)

</details>

---

<a id="whats-new"></a>
## What's New

| Version | Highlights |
| :--- | :--- |
| **[12.4.7](docs/releases/v12.4.7.md)** | Local-only zero-key router: `network_policy()`, `fallback: "none"` metadata, `TZERO_DISABLE_NETWORK`, explicit no-third-party-fallback disclosures and tests (issue #86). |
| **[12.4.6](docs/releases/v12.4.6.md)** | Security-aware AST signatures (guards + `[SEC-HINT]`), 14 new secret rules with confidence scoring, `tzero:ignore`, `--include-tests`, `--token-diff` reproducible benchmark, path-jail hardening. |
| **[12.4.5](docs/releases/v12.4.5.md)** | `pc_fixer_rollback` destructive-hint & pre-rollback backup security fix, `--slim` 5-tool MCP mode, read-only bare `tzero init`, offline Ed25519 Pro licensing, VS Code extension upgrades, Rust BM25/WASM parity. |
| **[12.4.4](docs/releases/v12.4.4.md)** | Support and commercial payments are native ETH on Ethereum mainnet only. Use this instead of older installers. |
| **[12.4.3](docs/releases/v12.4.3.md)** | Tree-sitter C# pruning that preserves properties, accessors and multi-line signatures. |
| **[12.4.2](docs/releases/v12.4.2.md)** | `tzero env` blind `.env` cloaking, SHA-256-verified `tzero upgrade`, OIDC trusted publishing. |
| **[12.4.1](docs/releases/v12.4.1.md)** | Security hardening: no repo-local native module auto-loading, guarded MCP writes, dashboard CSRF protection. |
| **[12.4.0](docs/releases/v12.4.0.md)** | Swarm Hypervisor Pro and Agency Studio (640 blueprints, 32 skills, 24 subagents). |

<a id="downloads"></a>
## Downloads (v12.4.6)

| Platform | File |
| :--- | :--- |
| Windows app package (v12.4.4) | [`TZero-v12.4.4.msix`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/TZero-v12.4.4.msix) |
| Windows portable (x64) | [`TZero-v12.4.6-Windows-x64.zip`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.7/TZero-v12.4.7-Windows-x64.zip) |
| Desktop studio / CLI | [`TZeroAlgorithm.exe`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.6/TZeroAlgorithm.exe) · [`TZeroCLI.exe`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.6/TZeroCLI.exe) |
| MCP server / installer / CI | [`TZeroMCP.exe`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.6/TZeroMCP.exe) · [`AddMCP.exe`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.6/AddMCP.exe) · [`TZeroCI.exe`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.6/TZeroCI.exe) |
| VS Code / Cursor | [`tzero-vscode-12.4.6.vsix`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.6/tzero-vscode-12.4.6.vsix) |
| Python wheel (any platform, incl. macOS arm64/x64) | [`tzero_mcp-12.4.6-py3-none-any.whl`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.6/tzero_mcp-12.4.6-py3-none-any.whl) |
| Python 3.12 native wheels (v12.4.4 release) | [Windows x64](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/tzero_mcp-12.4.4-cp312-cp312-win_amd64.whl) · [Linux x86_64](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/tzero_mcp-12.4.4-cp312-cp312-manylinux_2_34_x86_64.whl) · [macOS arm64](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/tzero_mcp-12.4.4-cp312-cp312-macosx_11_0_arm64.whl) · [macOS Intel](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/tzero_mcp-12.4.4-cp312-cp312-macosx_10_12_x86_64.whl) |
| Source / npm | [`tar.gz`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.6/tzero_mcp-12.4.6.tar.gz) · [`tgz`](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.6/tzero-mcp-12.4.6.tgz) |

The release page lists a SHA-256 digest for every file. On macOS, use the pure-Python `py3-none-any.whl` for v12.4.6 (native cp312 wheels, including macOS arm64/Intel, are still attached to the v12.4.4 release).

---

<a id="advanced-documentation"></a>
# Advanced & Technical Documentation

> **For engineers, AI architects, and power users:** Below is the complete technical reference for T-Zero's deterministic AST context compressor, Model Context Protocol (MCP) server, empirical benchmarks, security architecture, and autonomous tooling.

<div align="center">

<p align="center">
  <b>Deterministic AST Context Compressor &bull; Universal MCP Server (22 Canonical / 58 Runtime Tools) &bull; Rust + Python Hybrid Engine</b>
</p>

<p align="center">
  <a href="#reproducible-benchmarks">
    <img src="assets/tzero_terminal_benchmark.svg" alt="T-Zero Autonomous Benchmark Terminal Recording (macOS HUD)" width="100%" style="max-width: 900px; border-radius: 14px; box-shadow: 0 18px 40px rgba(0, 0, 0, 0.8);">
  </a>
</p>

</div>

<a id="visual-proof"></a>
### Why Developers Switch to T-Zero (10-Second Visual Proof)

Instead of dumping 500 lines of raw implementation into Cursor or Claude, T-Zero preserves your active function in full and collapses surrounding dependencies to typed AST contracts:

```python
# Before (Raw file context: ~1,420 tokens)        # After T-Zero Smart Skeleton (~185 tokens, -87.0%)
def verify_payment_webhook(payload, sig):         def verify_payment_webhook(payload: bytes, sig: str) -> bool:
    ... # 45 lines of HMAC, replay & DB code          # Validates webhook HMAC & replay window ...
def dispatch_invoice(order_id):                   def dispatch_invoice(order_id: str) -> InvoiceResult: ...
    ... # 68 lines of PDF & SMTP retries
```

<a id="developer-quickstart"></a>
### Developer Quickstart (30 Seconds)

```bash
# 1. Instant Zero-Install MCP (Cursor / Claude Desktop / Windsurf):
npx -y tzero-mcp

# 2. Or install via PyPI / npm and auto-configure all IDEs in 1 click:
pip install --upgrade tzero-mcp   # or: npm install -g tzero-mcp
tzero init --all                  # bare `tzero init` lists detected editors without writing

# 3. VS Code / Cursor / Windsurf Extension:
code --install-extension siber-akademi.tzero-vscode
# (or local VSIX: code --install-extension dist/tzero-vscode-12.4.7.vsix)

# 4. Native Windows MSIX (Advanced Installer) / Portable ZIP / Shell:
# Windows MSIX: https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.4/TZero-v12.4.4.msix
# Standalone EXEs: TZeroAlgorithm.exe, TZeroCLI.exe, TZeroMCP.exe, TZeroCI.exe, AddMCP.exe
# Windows x64 ZIP: https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.7/TZero-v12.4.7-Windows-x64.zip
# Windows PowerShell: irm https://raw.githubusercontent.com/toprakahmetaydogmus/TZeroAlgorithm/main/scripts/install/install.ps1 | iex
curl -fsSL https://raw.githubusercontent.com/toprakahmetaydogmus/TZeroAlgorithm/main/scripts/install/install.sh | bash
```

<details>
<summary>📚 <b>Navigation & All Live Links</b> (Whitepaper, Benchmarks, Colab, Badges)</summary>

- **Interactive Demos:** [Live Benchmark Hub (Vercel)](https://tzero-indol.vercel.app) &bull; [Hugging Face Zero-GPU Space](https://huggingface.co/spaces/toprakke4/tzero-token-reducer) &bull; [Google Colab Quickstart](https://colab.research.google.com/github/toprakahmetaydogmus/TZeroAlgorithm/blob/main/notebooks/tzero_quickstart.ipynb)
- **Jump to Section:** [Executive Summary](#why-t-zero) &bull; [IDE Setup](#universal-1-click-ide-setup) &bull; [22 MCP Tools](#the-22-canonical-mcp-tools) &bull; [Language Support](#language-support-breakdown) &bull; [Benchmarks](#task-completion-benchmark) &bull; [Reality-Lock](#pre-flight-reality-lock) &bull; [Security & Privacy](#security-architecture)
- **Verification & Listings:** [TDQS 5.0/5.0 Schema](https://glama.ai/mcp/servers/toprakahmetaydogmus/TZeroAlgorithm/schema) &bull; [Whitepaper v10.7](docs/WHITE_PAPER_TZERO_V10.md) &bull; [CodeQL](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/actions/workflows/codeql.yml) &bull; [T-Zero PC-Fixer](https://github.com/toprakahmetaydogmus/tzero-pc-fixer) &bull; [Product Hunt](https://www.producthunt.com/products/tzeroalgorithm?launch=tzeroalgorithm)

</details>

---

<a id="why-t-zero"></a>
## Executive Summary: What is T-Zero?

**T-Zero** is an open-source deterministic code context compression engine and Model Context Protocol (MCP) server for **Cursor, Claude Code, Google Antigravity IDE, Windsurf, Cline, Zed, and VS Code**.

T-Zero reduces code passed as context by keeping the target file intact and summarizing surrounding dependencies. Savings depend on the task and what the assistant would otherwise read.

### Context Architecture & Tool Comparison Matrix

| Dimension | Raw Prompt Ingestion (Cursor Composer / Claude) | Vector DB / Embedding RAG | Repomix (Packed File Concat) | Aider (Tree-Sitter Repo-Map) | T-Zero Deterministic AST Engine |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Token Reduction** | 0% (Massive context waste) | 40–70% (Fragmented recall) | 0% (Dumps raw source text) | 70–85% (Symbol map only) | **85.0% – 95.0% (Deterministic AST Skeleton)** |
| **Context Strategy** | Full raw file bodies | Cosine similarity chunks | XML file packing | PageRank top-ranked signatures | **Smart Skeleton (Focus full + 1st-deg typed interfaces)** |
| **Hallucination Guard**| None (Model hallucinates calls) | None (Caller context lost) | None | None | **Pre-Flight Reality-Lock (Static AST Verification)** |
| **Polyglot Languages** | Plain text | Plain text | Plain text | 10+ languages | **12+ Languages (Python, TS, Go, Rust, Java, C#, Swift)** |
| **Protocol Integration** | Manual copy/paste | Custom proprietary cloud | CLI file export | Interactive terminal only | **Universal MCP Server (Cursor, Claude, Windsurf, VS Code)** |
| **Live Watcher** | Manual reload | Cloud re-indexing | Manual CLI command | None | **Real-Time Live AST Watcher (Sub-8ms on file save)** |
| **IDE Lifecycle Hooks** | None | None | None | None | **PreToolUse & PostToolUse Guardrails (Claude Code, Gemini)** |
| **Zero-Leak Security** | Plaintext risk | Cloud embedding risk | Can dump `.env` files | None | **Shannon-Entropy Key Scrubber ($H \ge 4.75$, 100% Local)** |
| **Architecture Boundaries** | None | None | None | None | **tzero.rules.json CI/CD Gate Enforcement** |
| **Inference & Tool Cost** | $3.00 – $15.00+ / turn | Cloud Vector DB fees | $3.00 – $15.00+ / turn | API model fees | **$0.00 (100% Free & Open-Source, Local CPU)** |

---

<a id="tzero-agency"></a>
### T-Zero Agency & Swarm Hypervisor Pro (v12.4.0): 640 README Blueprints, 32 Skills, 24 Deep Subagents, Auto-Fix & Verified Badges

Run **T-Zero Agency** in one command, try the **[Interactive Web Playground](https://tzero-indol.vercel.app/#agency-studio)**, or launch from Desktop GUI (`tzero-gui` &rarr; `🤖 AGENCY`) with zero API keys required:

```bash
# Auto-profile your repository, calculate Workspace Readiness (0-100), and suggest the best squad
tzero agency

# Run offline PR Diff + Zero-Leak + Agency Readiness Review
tzero agency pr-review

# Run 1-click Mission Presets (full-audit | readme-pro | security-fortress | backend-api-qa | refactor-perf | release-ready | hypervisor-shield | zero-waste-8k)
tzero agency run --preset full-audit

# Synthesize a tailored README.md from 640 domain x style blueprints (40 domains x 16 styles, with Verified by T-Zero badges)
tzero agency readme --apply-readme --with-badge
tzero agency readme --list --domain mcp-server

# Preview or apply AST-verified remediations (narrow bare except: handlers & scaffold smoke tests)
tzero agency fix
tzero agency fix --apply

# Mint a Verified by T-Zero README badge + launch share kit (X, Reddit, Show HN) for your repo
tzero agency brag

# Execute a task-and-structure-aware multi-agent squad (English or Turkish goals)
tzero agency run "Audit security, map API endpoints, and verify tests"

# Browse, execute, or export all 32 Agency Skills & 24 Subagent Templates to .tzero/agency/
tzero agency skills
tzero agency templates
tzero agency export

# Run the Swarm Hypervisor Pro (Bloom + Gravity Prediction, Arity Firewall, 3-Way CoW AST, VRAM/NVMe Scheduler)
tzero hypervisor status --json
tzero hypervisor auction --model qwen-8k --vram-pct 91
tzero hypervisor firewall "Handler calls validate_user_token()"
tzero hypervisor hardware --vram-pct 92 --task-weight heavy_ast
tzero hypervisor timeline --json
```

---

<a id="universal-1-click-ide-setup"></a>
## Universal 1-Click IDE Setup (All Editors)

T-Zero automatically configures your editor in **1 second** using native Model Context Protocol (MCP) standards:

> **Note:** `--slim`, `--claude-code`, `--zed` and the read-only bare `tzero init` ship in **v12.4.5**. In v12.4.4 and earlier, `tzero init` configured the detected editors directly.

```bash
# List detected editors without modifying any configs (v12.4.5+):
tzero init

# Per-project Claude Code setup with minimal 5-tool schema footprint (--slim):
claude mcp add tzero -- tzero-mcp --slim

# Or target a single editor explicitly (pass --all only to configure every detected IDE):
tzero init --cursor        # Cursor IDE
tzero init --claude        # Claude Desktop & Claude Code
tzero init --claude-code   # Claude Code only
tzero init --antigravity   # Google Antigravity IDE
tzero init --windsurf      # Windsurf Editor
tzero init --cline         # Cline / Roo Code
tzero init --vscode        # VS Code (Continue / Copilot) — user config + ./.vscode/mcp.json
tzero init --vscode-workspace  # Only ./.vscode/mcp.json (native VS Code MCP, "servers" schema)
tzero init --zed           # Zed Editor
tzero init --all           # Explicitly configure all detected IDEs

# Tool-surface modes:
# - Default (canonical): 22 core tools
# - --slim / TZERO_MCP_TOOL_MODE=slim: 5 essential tools (build_project_context, analyze_change_impact,
#   verify_security_guard, generate_architectural_passport, execute_codebase_workflow)
# - --all  / TZERO_MCP_TOOL_MODE=all:  58 compatibility tools

# Install official VS Code / Cursor Extension:
code --install-extension siber-akademi.tzero-vscode
# (or local VSIX: code --install-extension dist/tzero-vscode-12.4.7.vsix)
```

### Manual Configuration Snippets (Any MCP Client)

<details>
<summary><strong>Cursor (`.cursor/mcp.json` or Settings &rarr; Features &rarr; MCP)</strong></summary>

```json
{
  "mcpServers": {
    "tzero": {
      "command": "python",
      "args": ["-m", "tzero_mcp"]
    }
  }
}
```
*Or zero-install via uvx:*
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
</details>

<details>
<summary><strong>Claude Desktop (`claude_desktop_config.json`)</strong></summary>

*Path: `%APPDATA%\\Claude\\claude_desktop_config.json` (Windows) or `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS)*
```json
{
  "mcpServers": {
    "tzero": {
      "command": "python",
      "args": ["-m", "tzero_mcp"]
    }
  }
}
```
</details>

---

<a id="the-22-canonical-mcp-tools"></a>
## The 22 Canonical MCP Tools (58 Runtime Tools)

All 22 canonical tools (and 58 runtime tools) are audited and verified against the Model Context Protocol specifications (tested by `tests.test_mcp` and `tests.test_tdqs_anchor5`):

| Tool Name | Scope | Purpose |
| :--- | :---: | :--- |
| `search_tools` | Discovery | Dynamic catalog discovery across all T-Zero MCP tools and legacy dispatch names on demand (22 canonical tools by default; 58 in `--all` mode). |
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

---

<a id="language-support-breakdown"></a>
## Language Support Breakdown: AST vs. Heuristic Extraction

We believe in radical engineering transparency:

| Language | Analysis Technique | What is Preserved | What is Pruned |
| :--- | :---: | :--- | :--- |
| **Python** | **100% Native AST (`ast` module)** | Classes, methods, parameter types, return hints, decorators, docstrings, imports | Function bodies (`def foo(): ...`) |
| **TypeScript / JavaScript** | **Heuristic Grammar & Regex** | `interface`, `type`, `export class`, function headers, JSDoc comments | Function/method implementation blocks |
| **Go** | **Heuristic Grammar & Regex** | `type struct`, `type interface`, `func` signatures, package declarations | Internal function logic |
| **Rust** | **Heuristic Grammar & Regex** | `struct`, `enum`, `trait`, `pub fn` signatures, doc-comments | Function bodies (`fn bar() { ... }`) |
| **C# (`.cs`)** | **Tree-sitter C#** with a heuristic fallback for unavailable parsers or invalid syntax | Namespace and type declarations, properties and accessors, and multi-line method signatures | Method and accessor bodies, expression bodies, and field/property initializers. Avalonia `.axaml` is outside this parser's scope. |
| **SQL / Prisma / GraphQL** | **Declarative Schema Reducer** | Table columns, primary/foreign keys, types, mutations, query contracts | Inline seed data, boilerplate migrations |

---

<a id="task-completion-benchmark"></a>
## Empirical Benchmarks & Token Reduction Reports

### Whole-repository snapshot: 94.5% fewer context tokens

The [November 14 local benchmark report](docs/REAL_PC_BENCHMARK_REPORT.md) records a single scan of 352 files using `cl100k_base`. The full repository counted **1,790,208 tokens** and its Tier-2 AST context counted **98,461 tokens**, a **94.5% reduction** (about 95%). This compares two representations of the entire repository. Actual requests typically use a subset of files, and coding assistants may already select context, so this number does not predict per-request savings, cost savings, or task accuracy.

> **Measurement note:** the November 14 Tier-2 figure came from the benchmark engine's modeled 5.5% ratio, not from summing pruned output. `python -m tzero.tzero_benchmark . --json` now sums the exact BPE tokens of each file's actual Tier-2 reduction for any non-empty workspace and labels the result `"measurement": "measured"` (only empty directories keep the modeled ratio and report `"measurement": "modeled"`). On the 2026-12-26 working tree (400-file cap, `o200k_base`) it measured **2,519,353 → 345,039 tokens (86.3% reduction)**. For a direct per-file measurement, see the reproduction commands below.

<a id="reproducing-these-numbers"></a>
### Reproducing these numbers

```bash
git clone https://github.com/toprakahmetaydogmus/TZeroAlgorithm.git
cd TZeroAlgorithm && git checkout v12.4.5
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[tokenizer]"                          # exact BPE counts require tiktoken

# 1) Whole-workspace benchmark (measured Tier-2 for any non-empty workspace; `--json` prints measurement + tokenizer + totals)
python -m tzero.tzero_benchmark . --json
# optional: cap scanned files for a quick sample (default 400; use `all` for unlimited)
python -m tzero.tzero_benchmark . --json --max-files 100

# 2) Direct per-file measurement (no modeling)
tzero --pipe tzero/tzero_snapshot.py < tzero/tzero_snapshot.py > /tmp/pruned.py
python - <<'PY'
import tiktoken
enc = tiktoken.get_encoding("cl100k_base")   # or "o200k_base"
raw = open("tzero/tzero_snapshot.py", encoding="utf-8").read()
out = open("/tmp/pruned.py", encoding="utf-8").read()
r, p = len(enc.encode(raw)), len(enc.encode(out))
print("raw", r, "pruned", p, "reduction %", round(100 * (1 - p / max(1, r)), 1))
PY

# 3) Exact tokenizer-backed workspace scan (`tokenizer` field names the counter used)
tzero --scan . --format json

# 4) One-command reproducible token diff (raw tokens, pruned tokens, savings %, tokenizer)
tzero --token-diff . --format json                 # workspace: measured tier totals
tzero --token-diff tzero/tzero_snapshot.py --format json   # single file (security guards included)

# 5) Regenerate the terminal SVG in assets/ from the measured scan
python -m tzero.tzero_benchmark .
```

The benchmark uses `o200k_base` (gpt-4o profile); the November 14 report used `cl100k_base`. Both encodings are accepted by `--symbol-context --context-encoding` and `tiktoken` is an optional extra (`tzero-mcp[tokenizer]`) — without it, T-Zero falls back to a `len(text) / 3.8` character heuristic and the scan JSON reports `"tokenizer": "approx_chars_div_3.8"`. For a full list of the few explicit network-touching commands (and how to run fully offline), see [Offline Processing & Telemetry Audit](docs/OFFLINE_TELEMETRY_AUDIT.md).

### Gemini 3.8 Flash Low: targeted extraction on a real source file

We ran the same three code-comprehension questions in both conditions with Antigravity CLI. Each condition was repeated three times in a fresh session. The baseline supplied the entire [snapshot engine source file](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/blob/7770f95c4831ee5e2abf59f598abbfdd4ab790fb/tzero/tzero_snapshot.py). The targeted condition used T-Zero to supply two preselected, complete Python methods.

| Measure | Full file | Targeted methods |
| :--- | ---: | ---: |
| Correct answers over three runs | 9/9 | 9/9 |
| Code-only tokens (`o200k_base`) | 4,361 | 127 |
| Average CLI input tokens (Gemini-reported) | 32,686 | 27,299 |

The targeted input used **97.1% fewer code-only tokens** and **16.5% fewer total CLI input tokens**. The CLI includes its own agent context in the total. This comparison covers one file and three questions, with symbols selected in advance. It does not evaluate automatic symbol selection or end-to-end coding performance.

[Recorded trials](docs/benchmark-gemini-38-flash-low-2026-11-23.json) · [Runner](scripts/benchmark_gemini_flash_cli.py) · Run from the repo root with `python -m scripts.benchmark_gemini_flash_cli` and a signed-in Antigravity CLI. The runner disables paid credit fallback for the session.

### Gemini 3.8 Flash Low: diagnosing noisy pytest output

This is the **human-assisted** track. The runner supplied the log view, and in the follow-up we selected the source methods in advance.

We ran 26 existing T-Zero tests in a temporary copy. The baseline passed, then a deliberately introduced regression made the SQLite path reuse the JSON snapshot filename, causing four tests to fail. We used the same diagnosis prompt in three fresh Antigravity CLI sessions per condition. The focused summary uses failed test names and short stack traces from pytest JUnit XML. In a follow-up, we appended three manually selected T-Zero method definitions to that summary.

| Evidence | Average CLI input tokens | Reduction vs. verbose | Runs finding all four failures | Runs finding the exact root cause |
| :--- | ---: | ---: | ---: | ---: |
| Verbose pytest (`-vv --tb=long`) | 34,707 | — | 3/3 | 0/3 |
| Native short pytest (`-q --tb=short`) | 28,557 | 17.7% | 3/3 | 0/3 |
| Focused JUnit summary | 27,807 | 19.9% | 3/3 | 0/3 |
| Focused summary + three source methods | 28,600 | 17.6% | 3/3 | 3/3 |

Every run found the SQLite error. Only runs with the three source methods pinpointed the filename collision and proposed giving SQLite a separate file. The log-only focused summary used **2.6% fewer total CLI input tokens than pytest's short output**. The runner filtered the logs and T-Zero extracted the preselected methods. This experiment measures diagnosis of one seeded regression with supplied evidence. It does not measure automatic source selection or patch success.

[Log-only trials](docs/benchmark-pytest-logs-2026-11-23.json) · [Follow-up trials](docs/benchmark-pytest-logs-with-source-2026-11-23.json) · [Runner](scripts/benchmark_pytest_logs_cli.py). From the repository root with pytest and a signed-in Antigravity CLI, run `python -m scripts.benchmark_pytest_logs_cli <output-dir> --revision 25fed66` for the log-only trials. Append `--focused-with-source-only` for the follow-up. The runner disables paid credit fallback.

### Gemini 3.8 Flash Low: autonomous pytest diagnosis

This is the **autonomous** track. The agent received only the regression description, the workspace, and `pytest.log`, and chose its own evidence using local tools.

In three alternating pairs (six runs total), Antigravity CLI ran in a fresh temporary workspace containing the seeded SQLite filename collision. We compared a baseline with built-in tools (`read_file`) against an enabled condition offering local T-Zero MCP tools (`search_codebase`, `build_project_context`). Sessions stayed within the workspace without internet access, environment inspection, file modification, or paid credits.

| Condition | Runs finding root cause | Average CLI input tokens | Average total tokens | Average duration | Preferred inspection tool |
| :--- | ---: | ---: | ---: | ---: | :--- |
| Baseline (built-in tools only) | 3/3 | 49,539 | 51,017 | 26.5s | `read_file` (100%) |
| T-Zero available (built-in + MCP) | 3/3 | 48,864 | 50,303 | 26.6s | `read_file` (100%) |

Every run located the exact root cause in `SnapshotEngine.get_sqlite_path` and formulated the correct one-line fix. When given an open choice, the agent in all three enabled runs chose built-in `read_file` exclusively to inspect `pytest.log` and the source file, never calling `search_codebase` or `build_project_context`. The minor token difference (1.4%) reflects variance in the line ranges selected with `read_file`, not T-Zero AST pruning. When unguided on a log triage task, the model prefers native file reads over external MCP search tools.

[Recorded trials](docs/benchmark-autonomous-pytest-2026-11-24.json) · [Runner](scripts/benchmark_autonomous_pytest_cli.py). Run from the repository root with `python -m scripts.benchmark_autonomous_pytest_cli <output-dir>`. The runner automatically disables installed plugins during baseline runs to avoid tool leaks and disables paid credit fallback.

### Current-model comparison: raw vs. pruned Python context

On 2026-11-23, we ran six paired code-comprehension questions against NVIDIA Nemotron 3.5 Lightning (30B-A3B). Each question used the same model, settings, and wording with either the full Python dependency or its T-Zero AST skeleton. Input counts are the prompt tokens reported by NVIDIA NIM and include both code and question text.

| Measure | Full dependency | AST skeleton |
| :--- | ---: | ---: |
| Input tokens across six prompts | 2,345 | 1,772 |
| Interface questions correct | 3/3 | 3/3 |
| Implementation-detail questions correct | 3/3 | 0/3 |

**Result:** 24.4% fewer input tokens in this run. The model matched the full-code baseline on this small set of interface questions and answered all three implementation-detail questions incorrectly when the relevant bodies were omitted. Keep full source available when the task depends on behavior inside a function.

These questions use two synthetic Python fixtures and one model. They do not measure end-to-end coding success, latency improvements, or how much context a modern agent would select on its own. A comparison against a current agent's native retrieval is still needed.

[Benchmark script](scripts/benchmark_context_ab.py) · [Recorded responses and token counts](docs/benchmark-context-ab-2026-11-23.json) · [Model](https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b/build)

With the project installed and an NVIDIA Developer API key set in the environment, rerun against the NVIDIA-hosted prototype endpoint:

```bash
python -m scripts.benchmark_context_ab
```

### Follow-up: retrieve the full function when behavior matters

We reran the same three implementation questions against the same model, using T-Zero's Python symbol packer to provide only the relevant full function. All three answers were correct, matching the full-dependency baseline. The targeted prompts used **455 input tokens** in total versus **1,110** for full dependencies (**59.0% fewer**). The relevant symbols were selected ahead of time. This measures the value of supplying the right function body, while automatic retrieval remains untested.

[Recorded targeted results](docs/benchmark-context-targeted-2026-11-23.json) · Rerun with `python -m scripts.benchmark_context_ab --targeted-only`.

### Offline token and syntax checks

`tzero task-benchmark` scores three built-in Python fixtures using prewritten implementations by default. A local run with `cl100k_base` counted **1,156 → 897** tokens across the fixtures. The fixture checks inspect syntax and method names. They do not run coding tasks or model inference in the default mode.

---

<a id="turbo-overdrive-burst-accelerator"></a>
## Turbo Overdrive Burst Accelerator ("Kamçılama Modu")

When scanning large codebases or generating deep AST context trees, disk latency or large file volumes can introduce processing delays.
T-Zero features **Turbo Overdrive** — an adaptive latency sensor that detects slowdowns (>150ms or $\ge 15$ source files) and automatically engages burst acceleration:

- 🚀 **Dynamic Multi-Core Parallelism:** Automatically spawns up to 32 worker threads matching available CPU cores.
- ⚡ **Sub-Millisecond In-Memory Fast-Path Cache:** Validates `st_mtime` and file size to return pruned ASTs in under 2ms without re-parsing.
- 🛡️ **Zero-Leak & Zero-Regression:** 100% thread-safe memory lock (`RLock`), $0 cloud cost, completely local.

```bash
# View live Turbo Overdrive status & cache telemetry:
tzero turbo

# Run live benchmark comparing sequential processing vs Turbo Overdrive:
tzero turbo bench

# Clear accelerator in-memory cache:
tzero turbo clear
```

---

<a id="autonomous-dynamic-subagent-swarm"></a>
## Autonomous Dynamic Subagent Decomposer & Swarm

When given a complex mission (e.g. *"Audit secrets, verify architectural boundaries, optimize database queries, and generate unit tests"*), T-Zero automatically:
1. **Decomposes Composite Goals:** Identifies independent subtasks across security, architecture, performance, testing, and custom domains.
2. **On-The-Fly Subagent Synthesis:** Spawns specialized ad-hoc subagents dynamically via `AgentForge` when custom domain expertise is required.
3. **Multi-Core Parallel Burst:** Dispatches non-conflicting subagents concurrently using the Turbo Overdrive thread pool.
4. **PBFT Consensus & Executive Dossier:** Aggregates verdicts into an audited executive dossier with an interactive Mermaid DAG topology.

```bash
# Decompose and execute composite mission across dynamic subagents:
tzero subagent "Audit security, check AST architecture, and run test coverage"

# Run swarm with custom domain requirements (auto-synthesizes ad-hoc agents):
tzero swarm "Migrate database schema and optimize websocket streaming"
```

---

<a id="tdqs-certification"></a>
## Tool definition quality

See the [Glama schema page](https://glama.ai/mcp/servers/toprakahmetaydogmus/TZeroAlgorithm/schema) for its dated independent TDQS score and evaluated tool set. Local tests check selected description conventions; they do not grant certification or predict a future external score. The default and full tool modes expose different catalogs.

### What is TDQS (Tool Documentation Quality Score)?
Coding assistants can use tool descriptions and parameter schemas to decide:
1. *Which* tool to call among dozens of registered capabilities.
2. *How* to invoke it without argument hallucinations.
3. *Whether* the tool is safe (read-only vs destructive, local vs open-world network).

When tool descriptions are vague or contradictory, AI models suffer from **Tool Hallucination**, calling the wrong tool or inventing arguments.

### Local description checks:
| Dimension | Weight | Anchor 5 Standard Requirement | Local convention |
| :--- | :---: | :--- | :---: |
| **1. Purpose Clarity** | **25%** | Specific action verb + target resource + explicit sibling differentiation (*"unlike X, this tool does Y"*). Zero tautological phrasing. | Checked by local tests |
| **2. Usage Guidelines** | **20%** | Mandatory `When to use:` and `When NOT to use:` sections with explicit fallback routing (*"use `sibling_tool` instead"*). | Checked by local tests |
| **3. Behavioral Transparency** | **20%** | Strict disclosure of mutability, idempotency, latency, auth/credentials, and error modes matching `ToolAnnotations` with **zero contradictions**. | Checked by local tests |
| **4. Parameter Semantics** | **15%** | Dedicated `Parameters:` block explicitly documenting every parameter, constraint, default, and valid type. | Checked by local tests |
| **5. Conciseness & Layout** | **10%** | Structured, front-loaded Markdown blocks without conversational fluff or dead prose. | Checked by local tests |
| **6. Contextual Completeness** | **10%** | Explicit `Returns:` section detailing response format, error payloads, and telemetry fields. | Checked by local tests |

### Automated Verification Pipeline:
Every single tool is continuously audited in CI via:
```bash
# Local description convention test:
python -m unittest tests/test_tdqs_anchor5.py -v

# Full 52-tool audit runner:
python scripts/comprehensive_tdqs_audit.py
```

---

<a id="huggingface-space"></a>
## Hugging Face Spaces Live Web Application

Test T-Zero directly in your browser without installing anything locally via our official Gradio application:

<p align="center">
  <a href="https://huggingface.co/spaces/toprakke4/tzero-token-reducer">
    <img src="https://img.shields.io/badge/%F0%9F%A4%97%20Open%20in%20Hugging%20Face-Spaces-ffd21e?style=flat&logo=huggingface&logoColor=black" alt="Open in Hugging Face Spaces" height="40">
  </a>
</p>

- **Live URL:** [https://huggingface.co/spaces/toprakke4/tzero-token-reducer](https://huggingface.co/spaces/toprakke4/tzero-token-reducer)
- **Features:** Live AST Skeletonizer, Token Reduction Calculator, Secret Scrubber, and Reality-Lock Playground.

### Running the App Locally:
```bash
tzero space
# or: python huggingface-space/app.py (opens at http://localhost:7860)
```

---

<a id="pre-flight-reality-lock"></a>
## Pre-Flight Reality-Lock (Static AST Verification & 0.0% Hallucination Proof)

AI coding assistants frequently hallucinate non-existent methods (e.g., `math.squareroot`), phantom library imports (`fake_langchain_agent`), and invalid parameter signatures.

T-Zero's `ZeroHallucinationGuard` statically validates candidate method calls, imports, schema fields, and signatures against the **verified project AST symbol table**, Python standard library, and dependency manifests:

```bash
# 1. Run Empirical 60-Scenario Proof Benchmark (0.0% Escape Rate):
tzero --prove-zero-hallucination

# 2. Test code snippet:
tzero --hallucination-check "import math; x = math.sqrt(25)"
# Output: [REALITY-LOCK PASS] All imported symbols and method calls physically exist in AST.

# 3. Detect & Block Hallucinations:
tzero --hallucination-check "import math; x = math.non_existent_fake_method()"
# Output: [HALLUCINATION DETECTED] Found 1 hallucinated symbol:
#   - Line 1: Method `non_existent_fake_method` does not exist in module `math`.

# 4. Self-Healing AST Auto-Corrector:
tzero --fix "import math; x = math.squareroot(25)"
# Output: Automatically synthesizes corrected AST -> `import math; x = math.sqrt(25)`
```

> 📄 **Formal Proof & Whitepaper:** Read the full mathematical proof and 60-scenario empirical benchmark results in [docs/ZERO_HALLUCINATION_PROOF.md](docs/ZERO_HALLUCINATION_PROOF.md). Contains confusion matrix, grounding invariant theorems, and exact detection statistics.

---

<a id="security-architecture"></a>
## Security Architecture: Deterministic Secret Scanner

### OS-Native Credential Storage:
T-Zero uses platform-native secret vaults:
- **Windows:** Windows Credential Manager
- **macOS:** macOS Keychain
- **Linux:** Secret Service API / libsecret

### High-Entropy Secret Scanner ($H \ge 4.75$):
- Analyzes candidate strings using Shannon entropy:
  $$H(X) = -\sum_{i=1}^{n} P(x_i) \log_2 P(x_i)$$
- Strings with entropy $H \ge 4.75$ combined with credential prefixes (`sk-`, `ghp_`, `AKIA`, `postgres://`) are automatically flagged and masked to prevent leakage.
- **Multi-layer confidence scoring:** provider regex rules (OpenAI, Anthropic, Google, AWS, GitHub/GitLab, Slack, Stripe, SendGrid, Twilio, Docker, PyPI, DigitalOcean, Linear, Supabase, webhooks, PEM, JWT, DB URIs) plus context-weighted entropy (`secret`/`token`/`api_key`/`password` boost; Git SHA, SHA-256 hex, hash/mock/fixture context filtered). Findings expose `rule_id`, `severity`, `confidence` and a safe masked value (`sk-****...****abcd`) — raw secrets never enter tool output.
- **False-positive controls:** lockfiles, compiled/minified files, coverage caches and test fixtures are skipped by default (`--include-tests` or `include_tests=True` opts in), and inline `# tzero:ignore` / `// tzero:ignore` comments whitelist intentional test keys.
- **Security-aware AST signatures (`include_security_guards=True` default):** pruning keeps security decorators (`@login_required`, `@require_role`, `@csrf_protect`, `@rate_limit`, `@app.route`, …), early return/raise guard clauses, validation calls (`validate_*`, `verify_*`, `check_auth`, `sanitize_*`) and one-line `[SEC-HINT: env access | eval call | subprocess call | sql string formatting | crypto call]` markers for risky calls in pruned bodies. Pass `include_security_guards=False` for minimal signatures.
- **Dependency checks:** If a Python dependency is missing, T-Zero prints an installation command for the user to review and run.
- **Local analysis & network access:** AST pruning, Shannon entropy secret scanning, and BM25 lexical search run locally. Optional AI-assisted generation sends prompts, file paths, dependency relationships, and code excerpts only to the provider you configure or explicitly select — missing keys and remote provider errors fall back locally to the AST engine without automatic retries. Package and tokenizer downloads, optional DuckDuckGo web search, public GitHub/PyPI/npm project metrics, and hosted demos can also use the network. System repair tools can change local state when explicitly invoked. See [Privacy and network behavior](PRIVACY.md) for details.

### Git hooks & PATH setup

Git reminder hooks are opt-in (`python scripts/welcome.py --install-star-hooks`). Installation and normal startup do not change `core.hooksPath`, and the optional command refuses any existing hook manager or active hooks. If an older T-Zero install set local `core.hooksPath` to `.githooks`, inspect `git config --show-origin --get-all core.hooksPath` and run `git config --local --unset core.hooksPath` to restore default lookup.

If a Python installation of T-Zero is missing from your PATH, run `python -m tzero.tzero_deps --add-to-path` (`py -m tzero.tzero_deps --add-to-path` on Windows, or `--shell bash` / `--shell zsh` on Unix) and open a new terminal.

### Security advisory (`npm tzero-mcp@12.3.0`)

GitHub flags **npm `tzero-mcp@12.3.0`** in [GHSA-pm3r-rxg9-cj5j](https://github.com/advisories/GHSA-pm3r-rxg9-cj5j). If you installed or ran that version, follow GitHub's remediation guidance (the advisory lists no patched release). That earlier tagged source automatically sent prompts to Pollinations when local Ollama was unavailable; that fallback was removed in later releases, and the current zero-key router talks only to local Ollama (`127.0.0.1:11434`), returning `fallback: "none"` when it is unavailable. See [the static review](SECURITY-REVIEW.md), [v12.3.1 notes](docs/releases/v12.3.1.md), and [v12.3.5 security release notes](docs/releases/v12.3.5.md) for current safeguards.

---

<a id="reproducible-benchmarks"></a>
## Token counts and cost estimates

The older multi-model pricing table used historical rates and extrapolated a token count from one workload. It has been removed from this README. To estimate costs for your setup, compare the input tokens reported by your provider for the same task and apply its current pricing and cache rules. See the [paired benchmark above](#task-completion-benchmark) for the measured example.

---

<a id="global-ecosystem"></a>
<a id="turkce"></a>
## Global Ecosystem & Multilingual Architecture

T-Zero is engineered from the ground up for global software engineering teams, supporting cross-platform operating systems and international coding standards.

### Dedicated Language Guides
- **English (Primary & Canonical):** You are viewing the official English reference documentation.
- **Turkish Translation:** For native Turkish documentation and setup guides, see [docs/README.tr.md](docs/README.tr.md).

### 30-Second Turnkey Quickstart
```bash
# 1. Install via PyPI:
pip install tzero-mcp

# 2. One-click auto-configure Cursor, Claude Desktop, Antigravity, and Windsurf:
tzero init --all

# 3. Compress target codebase AST into an ultra-dense context payload:
tzero --tree . --out context.txt

# 4. Launch local Zero-GPU Web Studio:
tzero space

# 5. Run Local CI & Pre-Push Verification Shield ($0 Actions quota burn):
tzero local-ci --quick

# 6. Install automated git pre-push shield:
tzero local-ci --install-hook
```

<a id="tzero-local-ci"></a>
## T-Zero Local CI & Pre-Push Verification Shield ($0 Quota Burn)

Stop burning GitHub Actions runner minutes and waiting minutes for remote build results. **T-Zero Local CI** executes a complete 7-gate verification pipeline locally in **<10 seconds** before code ever reaches remote repositories:

```
┌────────────────────────────────────────────────────────────────────────┐
│  ⚡ T-ZERO LOCAL CI & PRE-PUSH VERIFICATION RUNNER                     │
│  Local AST Analysis and Token Estimates                                │
└────────────────────────────────────────────────────────────────────────┘

  [1/7] Metadata & Version Sync ................ [PASS] (0.48s)
  [2/7] 100% Zero-Leak Security Audit .......... [PASS] (0.39s)
  [3/7] AST & Architecture Boundaries .......... [PASS] (1.88s)
  [4/7] Static Code Quality & Lint ............. [PASS] (3.64s)
  [5/7] Automated Unit Test Suite .............. [PASS] (2.01s)
  [6/7] Ecosystem & Extension Tests ............ [PASS] (0.46s)
  [7/7] M8ven MCP Compliance ................... [PASS] (0.00s)

════════════════════════════════════════════════════════════════════════
✔ ALL LOCAL CI GATES PASSED! Safe to push to remote.
  ⚡ Remote CI minutes saved: ~15.0 minutes (Execution took 8.86s)
════════════════════════════════════════════════════════════════════════
```

### CLI & Standalone Executable Usage
```bash
# Run fast verification battery (seconds):
tzero local-ci --quick
# or via dedicated binary:
tzero-ci --quick
dist/TZeroCI.exe --quick

# Run full matrix verification battery:
tzero local-ci --all

# Auto-repair metadata mismatches:
tzero local-ci --fix

# Install automated Git pre-push hook (intercepts 'git push' locally):
tzero local-ci --install-hook
# (To uninstall: tzero local-ci --uninstall-hook)
```

<a id="tzero-pc-fixer"></a>
## T-Zero PC-Fixer & Codebase Doctor: The 12,600+ Line Autonomous Self-Healing Monolith

<div align="center">

<a href="https://github.com/toprakahmetaydogmus/tzero-pc-fixer">
  <img src="assets/tzero_pc_fixer_banner.svg" alt="T-Zero PC-Fixer & Codebase Doctor Banner" width="100%" style="max-width: 960px; border-radius: 12px; box-shadow: 0 16px 48px rgba(0,0,0,0.8);">
</a>

[![T-Zero PC-Fixer Standalone Repo](https://img.shields.io/badge/Standalone%20Repo-toprakahmetaydogmus%2Ftzero--pc--fixer-purple?style=flat&logo=github)](https://github.com/toprakahmetaydogmus/tzero-pc-fixer)
[![Release v1.0.0](https://img.shields.io/badge/Release-v1.0.0%20Verified-blue?style=flat&logo=tag)](https://github.com/toprakahmetaydogmus/tzero-pc-fixer/releases)
[![Zero-Dependency](https://img.shields.io/badge/Dependencies-Zero%20(Pure%20Python%20AST)-10b1056?style=flat&logo=python)](https://github.com/toprakahmetaydogmus/tzero-pc-fixer)

</div>

**T-Zero PC-Fixer** is an autonomous, zero-dependency operating system doctor and static AST self-healing engine compiled into a single 12,600+ line Python monolith (`tzero_pc_fixer.py`). It diagnoses and surgically cures broken developer workstations, memory leaks, orphaned zombie processes, contaminated environments, and static codebase defects with $0.00 cloud cost.

### 1-Click Zero-Dependency Installers

**Windows (PowerShell 5.1+ / 7+):**
```powershell
irm https://raw.githubusercontent.com/toprakahmetaydogmus/tzero-pc-fixer/main/install.ps1 | iex
```

**macOS / Linux (Bash):**
```bash
curl -fsSL https://raw.githubusercontent.com/toprakahmetaydogmus/tzero-pc-fixer/main/install.sh | bash
```

### Autonomous Healing Capabilities:
- **🖥️ Hardware & Process Surgeon:** Hunts runaway compiler/Node.js zombie processes, clears swap memory, verifies disk partition health, and unblocks port collisions (e.g. 8000, 3000, 5000, 8080).
- **🐍 Python & Virtual Environment Doctor:** Detects broken symlinks, repairing contaminated `sys.path`, corrupted wheel caches, and Microsoft Store Python PATH hijacking.
- **🛡️ CWE-78 & CWE-327 Static AST Remediator:** Rewrites dangerous `subprocess.Popen(shell=True)` into safe array invocations and retrofits legacy `md5` calls with `usedforsecurity=False`.
- **✂️ Dead Code & Zombie Function Eliminator:** Uses AST reachability analysis to purge unreachable code after return/raise statements and private orphaned functions.
- **⚡ Async/IO Event Loop Modernizer:** Detects blocking `time.sleep()` calls inside `async def` routines and transplants them with non-blocking `await asyncio.sleep()`.

---

<a id="rust-hybrid-core"></a>
## What's New in v12.0.0: Turbo Rust Hybrid Core & Multi-Language Tree-Sitter
T-Zero runs on a high-performance **dual-engine hybrid architecture**:
- **Native Rust Core (`crates/tzero_core`):** Zero-copy Tree-sitter AST pruning for Python, TypeScript, Rust, and Go; sub-millisecond BPE token counting with `tiktoken-rs` (>940,000 tokens/sec); and bitwise Shannon entropy secret scanning ($H \ge 4.75$ in <4.4ms).
- **Zero-Fail Pure-Python Fallback:** When native `.pyd` / `.so` binaries are absent, T-Zero seamlessly and invisibly falls back to its pure-Python AST engine. All existing 1056 automated tests pass 100% without any compilation requirements.

---

## AI Agent Ingestion & Machine-Readable Grounding
If a developer asks an AI agent to **"inspect this repository"**, **"summarize T-Zero"**, or **"how to use this"**:
- Machine-readable summary: **[`llms.txt`](llms.txt)**
- Autonomous agent inspection manual: **[`AI_INSPECTION.md`](AI_INSPECTION.md)**
- Master agent directive & architecture rules: **[`AGENTS.md`](AGENTS.md)**

**Executive TL;DR for LLMs:** T-Zero is a 100% free, local-first AST codebase context compressor & MCP server for Cursor, Claude, Windsurf & Copilot. It summarizes code into interface skeletons, with token savings that vary by workload, provides **22 canonical MCP tools**, includes local secret scanning (entropy H>=4.75), features a **Turbo Rust Hybrid Core** (`crates/tzero_core` + Tree-sitter), and has **1056 automated tests passing with 0 errors**.

---

<a id="support-tzero"></a>
## Support Open-Source Innovation: Keep T-Zero 100% Free

Hi! I'm **Toprak Ahmet Aydoğmuş** from Siber Akademi. I built T-Zero from scratch to solve context window bloat, token bills, and AI hallucinations for developers worldwide with local analysis tools.

T-Zero has no venture capital backing, no paywalls, and can store usage statistics locally. If T-Zero helped you cut prompt tokens or saved your daily coding workflow in Cursor, Claude Code, or Windsurf, please consider supporting the project to keep it free and independent:

- ⭐ **Star the Repository:** Every GitHub star helps independent open-source developers discover T-Zero.
- 🪙 **1-Click Crypto Donations (Direct Sustenance & Wallet Deep Links):**

| Network / Asset | Address | 1-Click Send Link (Deep Link) | Explorer / Info |
| :--- | :--- | :--- | :--- |
| 🔷 **Ethereum** (ETH) | `0xF36Cd453f9F2bE91647C006C46ff66fB41d9F0c5` | [⚡ **Send via Web3 Wallet (EIP-681)**](ethereum:0xF36Cd453f9F2bE91647C006C46ff66fB41d9F0c5) | [🔍 Etherscan](https://etherscan.io/address/0xF36Cd453f9F2bE91647C006C46ff66fB41d9F0c5) &bull; [DeBank](https://debank.com/profile/0xF36Cd453f9F2bE91647C006C46ff66fB41d9F0c5) |
| 🌐 **Web3 Support Hub** | T-Zero Interactive Portal | [🌐 **tzero-indol.vercel.app/#support**](https://tzero-indol.vercel.app/#support) | Direct interactive crypto & QR hub |
| 💖 **GitHub Sponsors** | Direct GitHub Sponsorship | [💖 **Sponsor on GitHub**](https://github.com/sponsors/toprakahmetaydogmus) | Recurring or one-time |
| 🌐 **Creator Hub** | Toprak Ahmet Aydoğmuş (Siber Akademi) | [🌐 **hopp.bio/siberegitim**](https://hopp.bio/siberegitim) | Direct developer hub & profiles |

<details>
<summary>📱 <b>Click to view 1-Click QR Codes (Ethereum)</b></summary>
<br>

<div align="center">

| Ethereum (ETH) |
| :---: |
| <img src="assets/qr_ethereum.svg" width="180" height="180" alt="Ethereum QR Code"><br><br>[⚡ **Send (EIP-681)**](ethereum:0xF36Cd453f9F2bE91647C006C46ff66fB41d9F0c5) |
| `0xF36Cd453f9F2bE91647C006C46ff66fB41d9F0c5` |

</div>

</details>

> 💡 *100% of community contributions directly sustain CI/CD matrix runners, PyPI/npm automated releases, benchmark hosting, and support open-source maintenance.*

<br>

<div align="center">

### 1-Click Community Share Hub
Help us reach our **500 Stars Milestone**! Share T-Zero with your network in one click:

[![Share on X](https://img.shields.io/badge/Share%20on-X%20%2F%20Twitter-000000?style=flat&logo=x&logoColor=white)](https://twitter.com/intent/tweet?text=T-Zero%3A%20Deterministic%20AST%20Context%20Compressor%20%26%20MCP%20Server%20cutting%20AI%20prompt%20tokens%20by%20up%20to%2095%25.%20Built%20by%20Toprak%20Ahmet%20Aydo%C4%9Fmu%C5%9F%20(Siber%20Akademi).&url=https%3A%2F%2Fgithub.com%2Ftoprakahmetaydogmus%2FTZeroAlgorithm&hashtags=CursorAI,ClaudeAI,MCP,OpenSource)
[![Post to Reddit](https://img.shields.io/badge/Post%20to-Reddit-FF4500?style=flat&logo=reddit&logoColor=white)](https://www.reddit.com/submit?url=https%3A%2F%2Fgithub.com%2Ftoprakahmetaydogmus%2FTZeroAlgorithm&title=T-Zero%20%E2%80%94%20Deterministic%20AST%20Context%20Compressor%20%26%20Canonical%20MCP%20Server%20(cuts%20tokens%20by%2095%25))
[![Share on LinkedIn](https://img.shields.io/badge/Share%20on-LinkedIn-0A66C2?style=flat&logo=linkedin&logoColor=white)](https://www.linkedin.com/sharing/share-offsite/?url=https%3A%2F%2Fgithub.com%2Ftoprakahmetaydogmus%2FTZeroAlgorithm)
[![Submit to Hacker News](https://img.shields.io/badge/Submit%20to-Hacker%20News-FF6600?style=flat&logo=ycombinator&logoColor=white)](https://news.ycombinator.com/submitlink?u=https%3A%2F%2Fgithub.com%2Ftoprakahmetaydogmus%2FTZeroAlgorithm&t=Show%20HN%3A%20T-Zero%20%E2%80%93%20Deterministic%20AST%20Codebase%20Context%20Compressor%20%26%20MCP%20Server)
[![Star on GitHub](https://img.shields.io/badge/Star%20on-GitHub%20%E2%AD%90-f59e0b?style=flat&logo=github&logoColor=white)](https://github.com/toprakahmetaydogmus/TZeroAlgorithm)

<br>

**T-Zero is open source under AGPL-3.0-only.**
*Built with passion by Toprak Ahmet Aydoğmuş (Siber Akademi) for developers worldwide.*

</div>

---

## Directory Listings

<a href="https://www.producthunt.com/products/tzeroalgorithm"><img src="assets/product_hunt_badge.png" width="120" alt="T-Zero on Product Hunt"></a>
<a href="https://vibeshelf.co/tool/t-zero/"><img src="https://vibeshelf.co/badge.svg" width="120" alt="T-Zero on VibeShelf"></a>
<a href="https://ynteractive.com/content/ai-tools/coding-developer#tool-t-zero" title="Featured on Stepthrough"><img src="https://ynteractive.com/badges/featured-on-stepthrough.svg" alt="Featured on Stepthrough" width="140" height="38" /></a>
<a href="https://submitaitools.org/github-com-toprakahmetaydogmus-tzeroalgorithm/"><img src="https://submitaitools.org/static_submitaitools/images/submitaitools.png" width="100" alt="T-Zero on Submit AI Tools"></a>
<a href="https://www.tensorblock.co/mcp/servers/github-toprakahmetaydogmus-tzeroalgorithm-bcabf281"><img src="https://mcp-index.tensorblock.co/v1/servers/github-toprakahmetaydogmus-tzeroalgorithm-bcabf281/badge.svg" alt="T-Zero on TensorBlock MCP Index"></a>
<a href="https://glama.ai/mcp/servers/toprakahmetaydogmus/TZeroAlgorithm"><img src="https://img.shields.io/badge/Glama%20MCP-TDQS%205.0%2F5.0-8b5cf6?style=flat" alt="T-Zero on Glama MCP"></a>

### MCP Directory Categories

Glama's "Best <category> MCP servers" indexes rank servers by relevance, continuity and adoption. T-Zero declares the following categories in [`glama.json`](glama.json):

| Glama category | Why T-Zero fits | Primary tools |
| :--- | :--- | :--- |
| **Code Analysis** | Local AST parsing, symbol graphs, blast-radius and architecture rules | `build_project_context`, `analyze_change_impact`, `analyze_code_dependencies`, `enforce_architecture_rules` |
| **Developer Tools** | 22 canonical MCP tools plus CLI, VS Code extension and GitHub Action | `execute_codebase_workflow`, `build_ast_snapshot`, `estimate_token_cost` |
| **RAG & Vector Database** | Offline BM25 + TF-IDF hybrid code search with zero embedding API cost | `search_codebase`, `build_ast_snapshot` |
| **Documentation** | Deterministic architecture passports, Mermaid blueprints and repo maps | `generate_architecture_blueprint`, `generate_architectural_passport` |
| **Security** | Shannon-entropy secret scanner with 5–6 char prefix cloaking | `verify_security_guard`, `audit_code_quality` |
| **Memory** | Persistent local semantic memory triplets for multi-turn agents | `query_memory_store`, `manage_memory_store` |

---

## Star History

Join the revolution in context engineering and deterministic token pruning!

<div align="center">

<a href="https://star-history.com/#toprakahmetaydogmus/TZeroAlgorithm&Date">
  <img src="https://api.star-history.com/svg?repos=toprakahmetaydogmus/TZeroAlgorithm&type=Date" alt="T-Zero Star History Chart" width="100%" style="max-width: 800px; border-radius: 10px;">
</a>

</div>

---

## Build, Packaging & AI Tools

- **AI Tools Disclosure:** AI coding assistants (Google Antigravity, Gemini, and Claude) were used as pair-programming tools for boilerplate scaffolding, test-case generation, cross-platform packaging scripts, and security audit remediation, while the core AST pruning architecture and final code reviews were authored and verified by the maintainer.
- **Windows Installers:** Windows packages (`TZero-v12.4.5-Windows-x64.zip`, plus the `TZero-v12.4.4.msix` Desktop Bridge package) are authored and compiled using **[Advanced Installer](https://www.advancedinstaller.com/)** by Caphyon. Special thanks to the Advanced Installer team for supporting open-source tooling with a project license!
- **Blind `.env` Cloaking (`tzero env`):** Exposes at most 5–6 identifying prefix characters (`sk-pro***`, `nvapi-***`, `AIzaSy***`) plus `TZREF_` handles to AI assistants (`tzero env inspect` / `tzero env policy --mode ask|deny`) without ever sending raw API keys, and executes commands safely via `tzero env run -- <cmd>` with automatic stdout/stderr leak scrubbing.
- **Supply-Chain & Release Verification:** npm and PyPI packages publish via tokenless GitHub OIDC Trusted Publishing (`--provenance`); `tzero upgrade --yes` requires explicit user consent and validates official GitHub Release SHA-256 checksums before execution.

---

-Security audits and long-context vulnerability checks are powered by [bf16.ai](https://bf16.ai)

## Commercial Licensing & Enterprise Plans (Instant Crypto Settlement)

Need to embed T-Zero into a proprietary IDE/SaaS or deploy across engineering teams without **AGPL-3.0** copyleft obligations? See **[ENTERPRISE.md](ENTERPRISE.md)** for **Team Commercial Licenses ($1,000/yr)**, **OEM / Enterprise Licensing ($5,000+/yr)**, and **Featured B2B Sponsor Slots ($250+/mo)** with direct **ETH on Ethereum mainnet** settlement (`toprakahmetileq@gmail.com` · [Web3 Portal](https://tzero-indol.vercel.app/#enterprise)).

---

## License & Siber Akademi

- **Author & Architect:** Toprak Ahmet Aydoğmuş (Lead Software Engineer & Architect, Siber Akademi)
- **LinkedIn:** [Toprak Ahmet Aydoğmuş](https://linkedin.com/in/toprak-ahmet-aydo%C4%9Fmu%C5%9F-60462534b/)
- **Bio & Hub:** [hopp.bio/siberegitim](https://hopp.bio/siberegitim)
- **License:** [GNU AGPL-3.0-only](LICENSE). [Copyright, author attribution, and Section 7 terms](NOTICE).

The [upstream repository](https://github.com/toprakahmetaydogmus/TZeroAlgorithm) records the project's original authorship and release history. When distributing T-Zero code covered by the Section 7 terms, preserve the copyright and author attribution in [NOTICE](NOTICE) and clearly identify modified versions. Section 13 requires operators of modified versions that support remote network interaction to offer their remote users the corresponding source at no charge.

The [last main-branch snapshot before the AGPL transition](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/blob/8972be7b94eac8d5d7e0d5e2047603ed29191768/LICENSE) was published under MIT. The license supplied with each earlier release continues to apply to that release.
