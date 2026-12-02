# tzero-mcp

> **Deterministic AST Context Compressor, 85–95% Token Reducer & 21-Tool MCP Server for Cursor, Claude Desktop, Windsurf, Cline & Copilot.**

[![npm version](https://img.shields.io/npm/v/tzero-mcp.svg?color=cb3837&logo=npm)](https://www.npmjs.com/package/tzero-mcp)
[![License: AGPL-3.0-only](https://img.shields.io/badge/License-AGPL--3.0--only-yellow.svg)](./LICENSE)
[![Socket Badge](https://socket.dev/api/badge/npm/package/tzero-mcp)](https://socket.dev/npm/package/tzero-mcp)
[![GitHub Stars](https://img.shields.io/github/stars/toprakahmetaydogmus/TZeroAlgorithm?style=social)](https://github.com/toprakahmetaydogmus/TZeroAlgorithm)

---

## Instant MCP Setup (30 Seconds)

Add T-Zero to **Cursor** (`.cursor/mcp.json`), **Claude Desktop** (`claude_desktop_config.json`), or **Windsurf**:

```json
{
  "mcpServers": {
    "tzero": {
      "command": "npx",
      "args": ["-y", "tzero-mcp"]
    }
  }
}
```

Or auto-configure all detected editors in one command:

```bash
npx -y tzero-mcp --init all
```

> **Note:** This npm package uses an available Python (`>=3.11`) runtime on your machine to execute the AST engine. See [setup & network behavior](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/blob/main/PRIVACY.md) for details.

## Key Capabilities

- **85–95% Deterministic Token Reduction:** Compresses source code into AST skeletons preserving function signatures, type annotations, and docstrings while pruning redundant logic bodies.
- **Zero-Leak Secret Scanner:** Local Shannon Entropy ($H \ge 4.75$) scanner for API keys and credentials before LLM context ingestion.
- **Reality-Lock Pre-Flight:** Catches hallucinations before code execution by validating imports and call hierarchies against real AST nodes.
- **21 Canonical Developer Tools:** AST PageRank, call-chain tracer, BM25 semantic hybrid search, change blast radius analyzer, and diagnostics.
- **Local AST Parsing:** Parsing and lexical search run locally on the machine hosting T-Zero.

## Support T-Zero

If `tzero-mcp` reduces your prompt token usage or API bills:
- ⭐ **Star the repository on GitHub:** [https://github.com/toprakahmetaydogmus/TZeroAlgorithm](https://github.com/toprakahmetaydogmus/TZeroAlgorithm)
- 🌐 **Interactive Benchmark Hub:** [https://tzero-indol.vercel.app](https://tzero-indol.vercel.app)

## Security advisory

GitHub flags **`tzero-mcp@12.3.0`** in [GHSA-pm3r-rxg9-cj5j](https://github.com/advisories/GHSA-pm3r-rxg9-cj5j). If you installed or ran that version, follow the advisory's remediation guidance (GitHub lists no patched release). Later releases removed the historical Pollinations fallback; see the [security review](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/blob/main/SECURITY-REVIEW.md) and [privacy documentation](https://github.com/toprakahmetaydogmus/TZeroAlgorithm/blob/main/PRIVACY.md).

## License

AGPL-3.0-only © [Toprak Ahmet Aydoğmuş (Siber Akademi)](https://github.com/toprakahmetaydogmus)
