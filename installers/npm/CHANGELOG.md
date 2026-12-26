# Changelog

## [12.4.5] - 2026-12-24

### Fixed
- `pc_fixer_rollback` now marks `destructiveHint=true` and saves a pre-rollback backup.
- Sync of the bundled Python runtime with the 12.4.5 core (including `--slim` 5-tool MCP mode and read-only bare `tzero init`).

### Changed
- Open-core Pro licensing with offline Ed25519 verification, SARIF 2.1.0 audit output, and a `measurement` field in benchmark reports (`measured` for workspaces >= 10k raw tokens).

## [12.2.1] - 2026-11-25

### Fixed
- Package installation and the welcome banner no longer install Git hooks or change `core.hooksPath` (#43, #44).
- Star-reminder hooks now require explicit opt-in via `python -m tzero.tzero_welcome --install-star-hooks` and preserve existing hook managers and files.
- Hook installation reports failures, rolls back partial writes, and supports linked worktrees.
- Synchronized the npm-bundled Python runtime with the canonical package.

### Changed
- Successful trusted main CI now creates the missing version release and starts all existing publication workflows against its immutable tag.
- Registry publication errors now fail their workflow instead of being silently reported as success.
- Updated the English and Turkish README community goal to 500 GitHub stars.
- Synchronized Python, npm, VS Code/Open VSX, MCP, and release metadata to 12.2.1.

## [11.0.0] - 2026-11-11

- Bundle the reorganized `tzero/` package and desktop icon.
- Include exact token measurement for selected Python definitions and lossless context updates.

All notable changes to the `tzero-mcp` package are documented in this file.

## [10.9.0] - 2026-11-07

### Added
- Autonomous Golden Baseline & AST Regression Engine (`tzero_golden.py` / `tzero golden`).
- Autonomous AST Context Budget Enforcer & Compression Certifier (`tzero_budget.py` / `tzero budget`).
- Autonomous AST Public API Contract & SemVer Guardian (`tzero_contracts.py` / `tzero contracts` / `tzero breaking-changes`).
- Autonomous AST Code Health, Cognitive Complexity & Technical Debt Index (`tzero_debt.py` / `tzero debt`).
- Automated Architecture Guard Test Suite Generator (`tzero_arch_test.py` / `--generate-arch-tests` / `--check-arch`).
- Autonomous AST Mutation Testing & Test Quality Engine (`tzero_mutation.py` / `--mutate`).
- New MCP omni-tool workflow actions: `budget`, `contracts`, `debt`, `golden`, `generate_architecture_tests`, `check_architecture`, `mutation_test`.
- Dashboard POST endpoints: `/api/budget/optimize`, `/api/contracts/compare`, `/api/debt/analyze`, `/api/golden/verify`, `/api/mutation/test`.

## [10.8.0] - 2026-11-07

### Added
- Dynamic Multi-Agent Swarm Coordinator & Shared Working Memory (`tzero_subagent_engine.py` / `tzero_blackboard.py`).
- Bidirectional Reverse Polyglot Type Transpiler (`tzero_bridge.py` / `--bridge-reverse`): TS/Rust/Go -> Python models.
- Semantic 3-Way AST Conflict Healer (`tzero_semantic_merge.py` / `--merge-heal`): Resolves git conflict markers on disjoint ASTs.
- Turbo Overdrive Burst Accelerator / Kamçılama Mode (`tzero_turbo.py` / `--turbo` / `--kamcilama`).
- VS Code & Cursor Extension official release (`tzero-vscode-10.8.0.vsix`).
- Sub-8ms multi-core AST response caching and adaptive latency sensing.

## [10.7.4] - 2026-11-07

### Added
- Multi-contributor transparency in package manifest.
- Comprehensive native test suite (`test/package.test.js`) verifying binary integrity and metadata.
- Full TypeScript definitions export (`index.d.ts`).
- Direct fallback detection for `PYTHON` environment variable in CLI launchers.

### Security & Supply Chain
- 100% Zero-Dependency architecture (0 production dependencies, 0 development dependencies).
- Zero lifecycle install scripts (removed postinstall hook for 100/100 Supply Chain score).
- Secure process spawning with explicit argument arrays and `{ shell: false }`.
- Complete bundled offline source code (`src/`).

## [10.7.3] - 2026-11-07
- Removed postinstall lifecycle script to eliminate supply chain flags.
- Switched launcher process execution from execSync to spawnSync with non-shell execution.
- Added native Node.js test suite.

## [10.7.2] - 2026-11-07
- Bundled full 98 Python source files in `src/`.
- Packaged all core T-Zero AST engines.

## [10.7.0] - 2026-11-07
- Initial release of T-Zero MCP Server on npm.
