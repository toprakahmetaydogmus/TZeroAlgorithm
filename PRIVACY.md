# Privacy and network behavior

AST parsing, AST pruning, and lexical search read workspace data on the machine
running T-Zero. MCP tools can return source excerpts, paths, and diagnostic
results to the connected client. A remote model configured in that client can
receive those results according to the client's settings and privacy policy.

| Operation | Network and data |
| --- | --- |
| AI-assisted architecture or documentation generation | When explicitly enabled (`use_ai=True` or remote provider selected), can send prompts, paths, dependency relationships, and code excerpts only to the user-selected provider (OpenAI, Anthropic, Google Gemini, NVIDIA NIM, OpenRouter, or local Ollama). Missing credentials or provider errors fall back locally to deterministic AST output. |
| Legacy `jarvis_zero_key_query` | Sends the prompt and system instruction to Ollama on the same machine (`127.0.0.1:11434`). The Ollama service and selected model determine any further processing. If local inference fails, T-Zero reports that it is unavailable; there is no implicit third-party fallback. |
| Web search | Sends the query to DuckDuckGo only when explicitly invoked via the web-search helper. |
| Public project metrics and version lookups | Desktop startup uses local data for community UI. Explicit actions such as opening GitHub, running `tzero share`, and loading live badges can contact their respective services. |
| Package installation, tokenizer data, hosted demos | Package managers, the tokenizer's first uncached fetch, and hosted demos can contact their respective services. Runtime dependency checks print a manual command if packages are missing and do not install automatically unless requested. |

Current Jarvis, architecture and desktop generation paths no longer fall back to Pollinations. For sensitive workspaces, use local AST generation and leave AI-assisted generation disabled.

### Local-only inference router (`tzero/tzero_jarvis/zero_key_router.py`)

The zero-key router is **local Ollama only**; it has no implicit third-party fallback. `ZeroKeyAIRouter.query_intelligence` contacts `http://127.0.0.1:11434` (probe and generate) and, when Ollama is unavailable or returns empty content, returns `provider: "unavailable"` with `fallback: "none"` and `network_scope: "local_ollama_only"` without sending the prompt anywhere else. The separate `search_duckduckgo_free` helper is explicit opt-in (it runs only when a caller invokes it directly, uses the optional `duckduckgo_search` package) and is skipped entirely when `TZERO_DISABLE_NETWORK` is truthy (`1`/`true`/`yes`/`on`).

## Local state changes

Saving API credentials in the app uses the configured OS keyring. Depending on
the tool, explicitly requested repair and setup actions can write files, run local
system commands, or change configuration. Dependency checks leave shell startup
files and the Windows user PATH unchanged.
The explicit `python -m tzero.tzero_deps --add-to-path` command appends the
installed T-Zero launcher directory to the requesting user's PATH through the
Windows user registry or their Bash or Zsh startup file.

## npm 12.3.0 advisory

[GHSA-pm3r-rxg9-cj5j](https://github.com/advisories/GHSA-pm3r-rxg9-cj5j) covers
`tzero-mcp@12.3.0` on npm and lists no patched version. Follow GitHub's advisory
if you installed or ran that package.

In the v12.3.0 tagged npm source, the Jarvis router automatically sent prompts and system instructions to Pollinations when Ollama was unavailable, including a fallback that placed content in a URL. This behavior was removed in later versions. See [SECURITY-REVIEW.md](SECURITY-REVIEW.md). The desktop automatic updater is disabled pending independent signature verification; explicit user-invoked `tzero upgrade` checks pinned HTTPS GitHub Releases/PyPI origins, requires interactive consent or `--yes`, and verifies `.sha256` digests before launching any downloaded installer (never exposed via MCP).

Local usage statistics can be stored in a SQLite database. The standard distribution no longer includes the Armor modules or their webhook generator. Workspace rule sync is read-only by default. The CLI can explicitly create missing editor rule files, while existing files and Git hooks are left intact. New credential backups use AES-GCM. Authenticated TZB2 backups remain readable. `tzero env inspect` / EnvCloak exposes at most the first 5-6 identifying prefix characters (`sk-pro***`, `nvapi-***`, etc.) and opaque `TZREF_` handles to AI agents without transmitting raw `.env` secrets, while `tzero env run -- <cmd>` injects secrets strictly in isolated child-process memory and scrubs raw/encoded echoes from `stdout`/`stderr`.
