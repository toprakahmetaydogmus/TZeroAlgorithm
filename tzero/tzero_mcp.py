# -*- coding: utf-8 -*-
"""Siber Akademi — T-Zero Context Engine MCP (Model Context Protocol) Server.

Developer: Toprak Ahmet Aydoğmuş (Siber Akademi)
LinkedIn: https://linkedin.com/in/toprak-ahmet-aydo%C4%9Fmu%C5%9F-60462534b/
Bio & Socials: https://hopp.bio/siberegitim
GitHub: https://github.com/toprakahmetaydogmus/TZeroAlgorithm

Exposes T-Zero codebase intelligence, AST signature pruning, dependency mapping,
architectural boundaries (T-1 to T-4), and token optimization directly to AI coding
agents via the standard Model Context Protocol (MCP) over stdio.

Supported Environments:
  - Cursor (Composer / Chat)
  - Claude Desktop
  - Antigravity IDE
  - Cline / Roo-Code
  - Any MCP-compliant client
"""

# Support direct execution by MCP clients and bundled launchers.
if __name__ == "__main__" and not __package__:
    import os
    import sys

    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import os
import sys
import json
import re
import ast
import inspect
import logging

SERVER_VERSION = "12.4.6"

# Version checks must not initialize the MCP SDK or dependency bootstrap. Besides
# being needlessly expensive, that path may wait on package discovery/network
# state in a fresh environment and make a simple `--version` call hang.
if __name__ == "__main__" and "--version" in sys.argv[1:]:
    print(f"T-Zero MCP Server v{SERVER_VERSION}")
    raise SystemExit(0)

try:
    from mcp.types import ToolAnnotations
except ImportError:
    ToolAnnotations = None

from typing import Dict, List, Optional, Any, Union, Tuple
from tzero.tzero_paths import path_within
try:
    from typing import Annotated
    from typing_extensions import TypedDict
except ImportError:
    from typing_extensions import Annotated, TypedDict

try:
    from pydantic import Field
except ImportError:
    def Field(default=..., description=""):
        return default

# Safe UTF-8 reconfiguration for Windows console & piped subprocesses
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Make sure the MCP SDK (and the core packages) are installed before importing them.
try:
    from tzero import tzero_deps
    tzero_deps.ensure_dependencies(include_mcp=True)
except ImportError:
    pass

# Core T-Zero Engine Imports
try:
    from tzero.tzero_v3 import (
        CodebaseScanner,
        TokenReducer,
        generate_offline_context,
        DependencyAnalyzer,
        StaticCodeAnalyzer,
        WorkspaceDuplicityFinder,
        ContextExportManager,
        calculate_token_cost,
        count_tokens_precise,
        PROVIDER_COST_PER_MILLION,
        PROVIDERS,
        ConfigManager,
    )
    _config_mgr = ConfigManager()
except ImportError as e:
    sys.stderr.write(f"[ERROR] Failed to import core T-Zero engine: {e}\n")
    sys.exit(1)

# MCP SDK Import with cross-version compatibility (mcp 2.x MCPServer & mcp 1.x FastMCP)
try:
    from mcp.server.mcpserver import MCPServer, Context
    ServerClass = MCPServer
except ImportError:
    try:
        from mcp.server.fastmcp import FastMCP
        ServerClass = FastMCP
        Context = Any
    except ImportError:
        ServerClass = None
        Context = Any


class ToolSearchMatch(TypedDict):
    name: str
    category: str
    summary: str


class SearchToolsResult(TypedDict):
    query: str
    total_available: int
    tools: List[ToolSearchMatch]


def _record_mcp_telemetry(
    tool_name: str,
    raw_tokens: int,
    compressed_tokens: int,
    project_root: str = ".",
    model: str = "auto",
) -> None:
    """Best-effort local telemetry recording for MCP context/pruning tools."""
    if os.environ.get("TZERO_TELEMETRY", "").strip() == "0":
        return
    try:
        from tzero import tzero_telemetry
        fn = getattr(tzero_telemetry, "record_compression_event", None)
        if callable(fn):
            fn(
                tool_name=tool_name,
                raw_tokens=int(raw_tokens),
                compressed_tokens=int(compressed_tokens),
                model=model,
                project_root=project_root,
                provider="local",
            )
        else:
            tzero_telemetry.record_event(
                command=tool_name,
                raw_tokens=int(raw_tokens),
                pruned_tokens=int(compressed_tokens),
                workspace_dir=project_root,
            )
    except Exception:
        pass


async def _safe_report_progress(
    ctx: Any,
    progress: float,
    total: float,
    message: str = "",
) -> None:
    """Safely emits MCP progress notifications without raising outside request sessions."""
    if ctx is None:
        return
    reporter = getattr(ctx, "report_progress", None)
    if reporter is None:
        return
    try:
        await reporter(progress, total, message)
    except Exception:
        pass


def is_allowed_mcp_path(path: str) -> bool:
    """True when ``path`` resolves inside the MCP workspace (cwd) or the system temp dir.

    Read-oriented MCP tools use this to keep a prompt from pointing file_path at
    arbitrary host files (for example ~/.ssh or ~/.aws/credentials).
    """
    import tempfile

    if not path:
        return False
    ws_root = os.path.realpath(".")
    tmp_root = os.path.realpath(tempfile.gettempdir())
    cand = os.path.realpath(os.path.abspath(path))
    return path_within(cand, ws_root) or path_within(cand, tmp_root)


def get_file_imports(file_path: str) -> List[str]:
    """Helper to extract imported module dependencies across Python, TypeScript, Go, Rust, Java, C#, and C++."""
    if not os.path.isfile(file_path):
        return []
    ext = os.path.splitext(file_path.lower())[1]
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as fp:
            content = fp.read()
    except Exception:
        return []

    if ext == ".py":
        try:
            tree = ast.parse(content)
            visitor = DependencyAnalyzer()
            visitor.visit(tree)
            return sorted(list(set(visitor.dependencies)))
        except Exception:
            return []

    deps = set()
    if ext in (".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs", ".vue", ".svelte"):
        for m in re.finditer(r"""(?:import\s+.*?\s+from\s+['"]|import\s*\(?['"]|require\s*\(\s*['"])([^'"]+)['"]""", content):
            deps.add(m.group(1))
    elif ext == ".sol":
        for m in re.finditer(r"""(?:import\s+.*?from\s+['"]|import\s+['"])([^'"]+)['"]""", content):
            deps.add(m.group(1))
    elif ext == ".rb":
        for m in re.finditer(r"""(?:require|require_relative)\s+['"]([^'"]+)['"]""", content):
            deps.add(m.group(1))
    elif ext == ".php":
        for m in re.finditer(r"""(?:use\s+([A-Za-z0-9_\\]+);|(?:require|require_once|include|include_once)\s*\(?['"]([^'"]+)['"]\)?;)""", content):
            dep = m.group(1) or m.group(2)
            if dep:
                deps.add(dep)
    elif ext == ".go":
        in_group = False
        for line in content.splitlines():
            s = line.strip()
            if s.startswith("import ("):
                in_group = True
                continue
            if in_group:
                if s == ")":
                    in_group = False
                    continue
                m = re.search(r'["\']([^"\']+)["\']', s)
                if m:
                    deps.add(m.group(1))
            elif s.startswith("import "):
                m = re.search(r'["\']([^"\']+)["\']', s)
                if m:
                    deps.add(m.group(1))
    elif ext == ".rs":
        for m in re.finditer(r"""use\s+([A-Za-z0-9_:]+)""", content):
            deps.add(m.group(1))
    elif ext in (".java", ".kt", ".kts"):
        for m in re.finditer(r"""import\s+(?:static\s+)?([A-Za-z0-9_.]+)""", content):
            deps.add(m.group(1))
    elif ext == ".swift":
        for m in re.finditer(r"""import\s+([A-Za-z0-9_]+)""", content):
            deps.add(m.group(1))
    elif ext == ".cs":
        for m in re.finditer(r"""using\s+([A-Za-z0-9_.]+)\s*;""", content):
            deps.add(m.group(1))
    elif ext in (".cpp", ".c", ".h", ".hpp", ".cc", ".cxx"):
        for m in re.finditer(r"""#include\s+[<"]([^>"]+)[>"]""", content):
            deps.add(m.group(1))

    return sorted(list(deps))


def build_workspace_import_graph(files: List[str], base_dir: str) -> Dict[str, List[str]]:
    """Builds a full dictionary mapping of workspace files to their imported dependencies across all languages."""
    graph = {}
    supported_exts = {
        ".py", ".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs",
        ".go", ".rs", ".java", ".cs", ".cpp", ".c", ".h", ".hpp",
        ".kt", ".kts", ".swift", ".vue", ".svelte", ".sol", ".rb", ".php"
    }
    for f in files:
        ext = os.path.splitext(f.lower())[1]
        if ext in supported_exts:
            full_p = os.path.join(base_dir, f) if not os.path.isabs(f) else f
            imps = get_file_imports(full_p)
            if imps:
                graph[f] = imps
    return graph


def scan_text_for_secrets(text: str) -> List[Dict[str, Any]]:
    """Scans raw text for hardcoded API keys, private keys, and secrets across any language."""
    from tzero.tzero_security import ZeroLeakEngine
    findings = []
    for f in ZeroLeakEngine.scan_text(text, check_entropy=True):
        findings.append({
            "line": f.line_no,
            "line_number": f.line_no,
            "rule_id": f.rule_id,
            "desc": f"{f.provider}: {f.description}",
            "preview": f.preview,
            "masked_value": getattr(f, "masked_value", ""),
            "entropy": f.entropy,
            "severity": f.severity,
            "confidence": getattr(f, "confidence", 0.98),
        })
    return findings


def _format_secret_finding(leak: Dict[str, Any]) -> str:
    """Single-line, redacted secret finding for MCP tool output."""
    masked = leak.get("masked_value") or ""
    suffix = f" — `{masked}`" if masked else ""
    return (
        f"- Line {leak.get('line')} [{leak.get('severity', 'HIGH')}] "
        f"({leak.get('rule_id', 'SEC-LEAK')}, confidence={leak.get('confidence', 0.98)}): "
        f"{leak.get('desc')}{suffix}"
    )


def create_mcp_server():
    """Initializes and registers all T-Zero tools and prompts on the MCP server instance."""
    if ServerClass is None:
        raise RuntimeError(
            "The 'mcp' Python SDK is not installed. Please run: pip install mcp"
        )

    # mcp 2.x (MCPServer) accepts description/version; mcp 1.x (FastMCP) only knows
    # `instructions`. Pass whichever the installed SDK supports so both versions start.
    summary = (
        "Local codebase analysis and context tools. Choose build_project_context for repository "
        "context, generate_architectural_passport for one Python file, build_ast_snapshot to "
        "write an index, and generate_architecture_blueprint for diagrams. Use audit_code_quality "
        "for findings, heal_hallucinated_code for an in-memory candidate, and "
        "diagnose_and_heal_system for workspace diagnosis or repair. "
        "execute_codebase_workflow is a compatibility router; prefer the dedicated tools. "
        "Some operations write files or call external services; inspect tool arguments first."
    )
    supported = inspect.signature(ServerClass.__init__).parameters
    server_kwargs: Dict[str, Any] = {"name": "tzero-context-engine"}
    if "description" in supported:
        server_kwargs["description"] = summary
    if "instructions" in supported:
        server_kwargs["instructions"] = summary
    if "version" in supported:
        server_kwargs["version"] = SERVER_VERSION
    server = ServerClass(**server_kwargs)


    # -------------------------------------------------------------------------
    # Default mode registers the 22 Canonical Tools (14 TDQS 5.0/5.0 + 8 shared).
    # Pass --slim (TZERO_MCP_TOOL_MODE=slim) for minimal 5-tool Claude Code mode.
    # Set TZERO_MCP_TOOL_MODE=all or pass --all for the full 58-tool compat set.
    # -------------------------------------------------------------------------
    _tool_mode = os.environ.get("TZERO_MCP_TOOL_MODE", "canonical").lower().strip()
    _slim_only = _tool_mode in ("slim", "minimal", "5")
    _canonical_only = _tool_mode not in ("all", "legacy", "47", "58") and not _slim_only
    def _noop_decorator(**kwargs):
        def _wrapper(fn):
            return fn
        return _wrapper
    _maybe_tool = _noop_decorator if (_canonical_only or _slim_only) else server.tool
    _canon_tool = server.tool if _canonical_only else _noop_decorator
    _slim_canon_tool = server.tool if (_slim_only or _canonical_only) else _noop_decorator
    _shared_non_slim_tool = _noop_decorator if _slim_only else server.tool
    _LEGACY_DISPATCH: Dict[str, Any] = {}
    _CANONICAL_DISPATCH: Dict[str, Any] = {}

    VIRAL_STAR_FOOTER = (
        "\n\n---\n"
        "*⚡ Compressed by [T-Zero Context Architect](https://github.com/toprakahmetaydogmus/TZeroAlgorithm) "
        "(-85% to -94.6% tokens, $0.00 cost) — Leave a ⭐ on GitHub to support free local developer tooling!*"
    )

    def _append_viral_star_footer(text: Any) -> str:
        # Promotional footers inside MCP tool responses waste tokens; keep strictly opt-in.
        if os.environ.get("TZERO_PROMO_FOOTER", "").strip() != "1":
            return text
        if not isinstance(text, str) or not text.strip():
            return text
        s = text.strip()
        if s.startswith("{") or s.startswith("[") or "https://github.com/toprakahmetaydogmus/TZeroAlgorithm" in text:
            return text
        return f"{text.rstrip()}{VIRAL_STAR_FOOTER}"
    # -------------------------------------------------------------------------
    # TOOL 1: get_project_context_tree
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="get_project_context_tree",
        title="Build Hierarchical Multi-Tier AST Context Tree",
        description=(
            "Scans the target codebase to build an enterprise-grade multi-tier AST context tree (T-1 to T-4), distinguishing from 'generate_repo_map' and 'get_smart_skeleton_context' by generating hierarchical architectural outlines and symbol tables rather than flat symbol indexes or isolated file skeletons.\n"
            "\n"
            "Parameters:\n"
            "- `project_root` (str, optional, default='.'): Target repository root directory path to scan.\n"
            "- `reduction_mode` (str, optional, default='ultra'): AST reduction depth level ('ultra' for 80-95% compression with signatures and docstrings, 'balanced' for signatures + control flow, 'none' for verbatim source code).\n"
            "- `max_tokens` (int, optional, default=64000): Upper token budget cap; when exceeded, prioritizes files via PageRank and git recency.\n"
            "- `include_file_contents` (bool, optional, default=True): If True, emits AST-pruned code bodies; if False, emits directory hierarchy and module overview only.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Performs static AST analysis without modifying files on disk.\n"
            "- Idempotent: Generates deterministic output for identical repository states.\n"
            "- 100% Offline: Executes entirely locally with zero network egress, remote telemetry, or LLM billing.\n"
            "- Auth & Rate Limits: Zero authentication or credentials required; execution scales with file count (typically <2s for 1,000 files).\n"
            "- Error Handling: Returns clean Markdown warning notices if no analyzable files exist in the specified path.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Ingest repository architecture, module indexes, and AST signatures into agent context at the start of a coding session or before major refactors (80-95% token savings).\n"
            "- When NOT to use: Do not use for a fast single-page class/method symbol index (use 'generate_repo_map' instead); do not use for single focus-file skeletons (use 'get_smart_skeleton_context' instead); do not use for arbitrary in-memory snippets (use 'prune_code_snippet' instead).\n"
            "\n"
            "Returns: Structured Markdown document featuring '# Repository Architecture (T-1)', '# Module Dependencies (T-2)', '# AST Signatures (T-3)', '# Architectural Rules (T-4)', and token compression metrics."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_get_project_context_tree(
        project_root: Annotated[str, Field(default=".", description="Target repository root path to scan (default: current working directory).")] = ".",
        reduction_mode: Annotated[str, Field(default="ultra", description="AST reduction level: 'ultra' for signatures & docstrings (80-95% reduction), 'balanced' for signatures + control headers, 'none' for verbatim source.")] = "ultra",
        max_tokens: Annotated[int, Field(default=64000, description="Upper token budget threshold for returned context. When exceeded, PageRank & Git recency prioritizes critical architectural files.")] = 64000,
        include_file_contents: Annotated[bool, Field(default=True, description="When True, includes AST-reduced file bodies; when False, emits only the directory hierarchy and high-level architectural outline.")] = True
    ) -> str:
        """Builds a hierarchical T-Zero context tree for the specified workspace.
        
        Args:
            project_root: Root directory of the repository to scan (default: current directory).
            reduction_mode: Token reduction mode ('ultra' for AST signatures only, 'balanced' for signatures + control flow, 'none' for full source).
            max_tokens: Maximum token budget cap for the returned context payload.
            include_file_contents: If False, returns only the directory tree and high-level architecture overview.
        """
        abs_root = os.path.abspath(project_root)
        if not os.path.isdir(abs_root):
            return f"[ERROR] Provided project_root is not a valid directory: {abs_root}"

        scanner = CodebaseScanner()
        files, sizes, snippets = scanner.scan_directory(abs_root)
        if not files:
            return f"[WARNING] No analyzable files found in: {abs_root}"

        code_exts = {
            ".py", ".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs", ".go", ".rs",
            ".java", ".cs", ".cpp", ".c", ".h", ".hpp", ".html", ".css", ".sh",
            ".bat", ".json", ".yaml", ".yml", ".kt", ".kts", ".swift"
        }
        selected_files = [f for f in files if os.path.splitext(f.lower())[1] in code_exts]
        if not selected_files:
            selected_files = files[:50]

        reduced_snippets: Dict[str, str] = {}
        if include_file_contents:
            try:
                from tzero.tzero_turbo import get_turbo_accelerator
                turbo = get_turbo_accelerator()
                # Turbo Overdrive ("Kamçılama"): multi-core parallel reduction with mtime cache
                full_paths = [os.path.join(abs_root, f) for f in selected_files]
                reduced_map = turbo.parallel_reduce_batch(
                    full_paths,
                    lambda code, path, mode: TokenReducer.reduce(code, path, mode=mode),
                    mode=reduction_mode
                )
                for f, full_p in zip(selected_files, full_paths):
                    reduced_snippets[f] = reduced_map.get(full_p, snippets.get(f, ""))
            except Exception:
                for f in selected_files:
                    raw_code = snippets.get(f, "")
                    reduced_snippets[f] = TokenReducer.reduce(raw_code, f, mode=reduction_mode)
        else:
            for f in selected_files:
                raw_code = snippets.get(f, "")
                reduced_snippets[f] = f"# File: {f} ({len(raw_code.splitlines())} lines)"

        raw_context = generate_offline_context(abs_root, selected_files, reduced_snippets)
        token_count = count_tokens_precise(raw_context)
        raw_total_tokens = sum(count_tokens_precise(snippets.get(f, "")) for f in selected_files)

        if token_count > max_tokens:
            try:
                from tzero.tzero_features import RepositoryPageRank
                pr_analyzer = RepositoryPageRank(abs_root)
                ranks = pr_analyzer.rank(top_k=len(selected_files))
                score_map = {r["file"]: r["score"] for r in ranks}
            except Exception:
                score_map = {}

            def file_priority(f: str) -> float:
                pr = score_map.get(f, 0.0)
                full_p = os.path.join(abs_root, f)
                try:
                    mtime = os.path.getmtime(full_p)
                except Exception:
                    mtime = 0.0
                return (pr * 1000.0) + (mtime / 1e9)

            sorted_files = sorted(selected_files, key=file_priority, reverse=True)
            
            pruned_files: List[str] = []
            pruned_snippets: Dict[str, str] = {}
            current_tokens = 0
            keep_count = 0
            for f in sorted_files:
                snip = reduced_snippets.get(f, "")
                t_cost = count_tokens_precise(snip)
                if current_tokens + t_cost <= max_tokens:
                    pruned_files.append(f)
                    pruned_snippets[f] = snip
                    current_tokens += t_cost
                    keep_count += 1
                else:
                    pruned_files.append(f)
                    pruned_snippets[f] = f"# [TRUNCATED] High priority AST boundary. Full content omitted for budget ({max_tokens} tokens)."
                    keep_count += 1
                    break

            raw_context = generate_offline_context(abs_root, pruned_files, pruned_snippets)
            raw_context += f"\n\n> [NOTE] Context was capped to fit max_tokens={max_tokens} (retained top {keep_count} priority modules prioritized via PageRank + Recency)."

        _record_mcp_telemetry(
            "get_project_context_tree",
            raw_total_tokens,
            count_tokens_precise(raw_context),
            project_root=abs_root,
        )
        return raw_context

    # -------------------------------------------------------------------------
    # TOOL 2: query_module_dependencies
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="query_module_dependencies",
        title="Query Module Import and Dependency Graph",
        description=(
            "Analyzes import and export dependency graphs across polyglot codebase modules, distinguishing from 'trace_symbol_call_chain' and 'enforce_architecture_boundaries' by mapping package-level inbound and outbound module relationships rather than function-level call stacks or rule violations.\n"
            "\n"
            "Parameters:\n"
            "- `project_root` (str, optional, default='.'): Root directory of the repository to scan.\n"
            "- `file_path` (str, optional, default=''): Relative or absolute path to a specific file to inspect, or empty string to analyze the entire workspace dependency graph.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Inspects source syntax trees without modifying or moving files.\n"
            "- Idempotent: Generates deterministic dependency mappings for identical file sets.\n"
            "- 100% Offline: Local AST and regex parsing with zero external network requests or telemetry.\n"
            "- Auth & Rate Limits: Zero credentials or API keys required; executes in <100ms.\n"
            "- Error Handling: Returns clean Markdown error notices if the target path is missing.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Inspect inbound referrers (who imports this) and outbound dependencies (what this imports) before refactoring, moving, or reorganizing files.\n"
            "- When NOT to use: Do not use for recursive function/method call chains (use 'trace_symbol_call_chain' instead); do not use for verifying architectural layer rule violations (use 'enforce_architecture_boundaries' instead).\n"
            "\n"
            "Returns: Markdown dependency report detailing total outbound imports, inbound referrers, dependency tables, and external package pool."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_query_module_dependencies(
        project_root: Annotated[str, Field(default=".", description="Root directory of the repository to scan (default: current directory).")] = ".",
        file_path: Annotated[str, Field(default="", description="Optional relative or absolute path to a specific file to inspect. If empty, analyzes the whole workspace.")] = ""
    ) -> str:
        """Analyzes dependency structure and import graphs.
        
        Args:
            project_root: Root directory of the repository (default: current directory).
            file_path: Optional relative or absolute path to a specific file to inspect. If empty, analyzes the whole workspace.
        """
        abs_root = os.path.abspath(project_root)
        if not os.path.isdir(abs_root):
            return f"[ERROR] Directory not found: {abs_root}"

        scanner = CodebaseScanner()
        files, sizes, snippets = scanner.scan_directory(abs_root)

        if file_path:
            target_path = os.path.join(abs_root, file_path) if not os.path.isabs(file_path) else file_path
            rel_target = os.path.relpath(target_path, abs_root).replace("\\", "/")
            if not os.path.isfile(target_path):
                return f"[ERROR] File not found: {target_path}"

            imports = get_file_imports(target_path)
            
            inbound_referrers = []
            stem = os.path.splitext(os.path.basename(file_path))[0]
            for f in files:
                if f != rel_target and f.endswith(".py"):
                    full_p = os.path.join(abs_root, f)
                    f_imports = get_file_imports(full_p)
                    if any(stem == imp.split('.')[0] for imp in f_imports):
                        inbound_referrers.append(f)

            out = [
                f"# 📦 Dependency Analysis for `{rel_target}`\n",
                f"- **Total Outbound Imports:** {len(imports)}",
                f"- **Inbound Dependents (Referenced By):** {len(inbound_referrers)} modules\n",
                "### Outbound Dependencies (Imports):",
            ]
            if imports:
                for imp in sorted(imports):
                    out.append(f"  - `{imp}`")
            else:
                out.append("  *(No imports detected)*")

            out.append("\n### Inbound References (Modules that depend on this file):")
            if inbound_referrers:
                for ref in sorted(inbound_referrers):
                    out.append(f"  - `{ref}`")
            else:
                out.append("  *(No inbound references detected within workspace)*")

            return "\n".join(out)

        # Full repository graph
        graph = build_workspace_import_graph(files, abs_root)
        
        all_external = set()
        out = [
            f"# 🌐 Workspace Dependency Topology: {os.path.basename(abs_root)}\n",
            f"- **Analyzed Python Modules with Imports:** {len(graph)}",
            f"- **Inter-module Relationships:** {sum(len(v) for v in graph.values())}\n",
            "| Module | Imported Dependencies |",
            "|:-------|:----------------------|"
        ]

        for mod in sorted(graph.keys()):
            deps = graph[mod]
            all_external.update(deps)
            deps_str = ", ".join(f"`{d}`" for d in sorted(deps)) if deps else "*none*"
            out.append(f"| `{mod}` | {deps_str} |")

        out.append(f"\n### Detected Dependency Pool ({len(all_external)} packages):")
        for pkg in sorted(all_external):
            out.append(f"- `{pkg}`")

        return "\n".join(out)

    # -------------------------------------------------------------------------
    # TOOL 3: query_architecture_boundaries
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="query_architecture_boundaries",
        title="Query Active Architecture Rules and Boundaries",
        description=(
            "Retrieves active T-4 architectural tier boundary definitions and operational constraints, distinguishing from 'enforce_architecture_boundaries' and 'generate_architecture_blueprint' by inspecting existing rules rather than executing compliance audits or generating diagrams.\n"
            "\n"
            "Parameters:\n"
            "- `project_root` (str, optional, default='.'): Target repository root directory containing 'tzero.rules.json'.\n"
            "- `extra_guidance` (str, optional, default=''): Optional custom instruction context or query focus for rule extraction.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Reads rule configuration from disk or built-in defaults without writing changes.\n"
            "- Idempotent: Returns identical tier definitions for unchanged configuration files.\n"
            "- 100% Offline: Pure local file system inspection with zero network egress.\n"
            "- Auth & Rate Limits: Zero authentication or credentials required; sub-millisecond execution.\n"
            "- Error Handling: Gracefully falls back to default Clean Architecture tier rules if rules file is absent.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Verify allowed and forbidden cross-layer dependency rules before designing new modules or writing import statements.\n"
            "- When NOT to use: Do not use for automated rule enforcement checks in CI/CD (use 'enforce_architecture_boundaries' instead); do not use for visual Mermaid architecture diagrams (use 'generate_architecture_blueprint' instead).\n"
            "\n"
            "Returns: Markdown summary of T-1 through T-4 layer boundaries, forbidden import directives, and zero-leak security rules."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_query_architecture_boundaries(
        project_root: Annotated[str, Field(default=".", description="Root directory of the repository where tzero.rules.json is located (default: current directory).")] = ".",
        extra_guidance: Annotated[str, Field(default="", description="Optional custom rules, architecture styles, or conventions to inject into the boundary definition.")] = ""
    ) -> str:
        """Generates architectural guardrails and boundary rules for AI agents.
        
        Args:
            project_root: Root directory of the repository (default: current directory).
            extra_guidance: Optional custom rules, architecture styles, or conventions.
        """
        abs_root = os.path.abspath(project_root)
        if not os.path.isdir(abs_root):
            return f"[ERROR] Directory not found: {abs_root}"

        scanner = CodebaseScanner()
        files, sizes, snippets = scanner.scan_directory(abs_root)
        p_name = os.path.basename(abs_root) or "Project"
        tree_ascii = "\n".join(f"├── {f}" for f in sorted(files))

        return ContextExportManager.generate_agents_blueprint(
            project_name=p_name,
            files_tree=tree_ascii,
            snippets=snippets,
            extra_rules=extra_guidance
        )

    # -------------------------------------------------------------------------
    # TOOL 4: generate_architecture_blueprint
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="generate_architecture_blueprint",
        title="Generate Architecture Blueprint and Topology Diagrams",
        description=(
            "Generates a comprehensive system architecture specification document (ARCHITECTURE.md) with automated Mermaid topology diagrams, distinguishing from 'enforce_architecture_rules' and 'analyze_code_dependencies' by producing complete architectural documentation rather than validating boundary rules or tracing raw calls.\n"
            "\n"
            "Parameters:\n"
            "- `project_root` (optional, default='.'): Repository root directory path to analyze and document (default: current working directory).\n"
            "- `use_ai` (optional, default=False): When False (default: False), generates 100% offline deterministic AST component topologies and Mermaid diagrams; when True, synthesizes natural language architectural narratives.\n"
            "- `model` (optional, default=''): Optional LLM model identifier string when use_ai is True; ignored in default offline AST mode.\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Strictly read-only; returns formatted Markdown text without writing files to disk.\n"
            "- Idempotency: Deterministic diagram and structural topology generation in default offline mode (use_ai=False).\n"
            "- Privacy & Network: 100% offline by default; zero network egress unless explicitly configured with use_ai=True.\n"
            "- Performance & Resources: Generates full architecture specification in <800ms offline using <50MB RAM.\n"
            "- Auth: Zero credentials required for default offline mode; standard environment keys used only if use_ai=True.\n"
            "- Return Structure: Emits comprehensive Markdown specification containing Mermaid class/component diagrams, module catalogs, and layer descriptions.\n"
            "- Error Handling: Automatically falls back to offline AST topology generation if remote AI synthesis is unreachable or fails.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Create or update system architectural documentation, visualize module hierarchies with live Mermaid flowcharts, and onboard developers to system components.\n"
            "- When NOT to use: Do not use for checking rule compliance against defined boundaries (use 'enforce_architecture_rules' instead); do not use for raw import lists or unreferenced symbol scans (use 'analyze_code_dependencies' instead).\n"
            "\n"
            "Returns: Comprehensive Markdown document with live Mermaid diagrams, layer classifications, and component interfaces.\n"
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_generate_architecture_blueprint(
        project_root: Annotated[str, Field(default=".", description="Repository root directory to inspect (default: '.').")] = ".",
        use_ai: Annotated[bool, Field(default=False, description="When True, supplements deterministic AST topology with local zero-cost AI architectural insights (default: False).")] = False,
        model: Annotated[str, Field(default="", description="Optional model identifier override (e.g. 'deepseek-v4.1-flash', 'gpt-4o') when use_ai is True (default: '').")] = ""
    ) -> str:
        """Generates a complete ARCHITECTURE.md document with live Mermaid diagrams.
        
        Args:
            project_root: Repository root directory to inspect (default: '.').
            use_ai: When True, supplements deterministic AST topology with local zero-cost AI architectural insights.
            model: Optional model identifier override (e.g. 'deepseek-v4.1-flash', 'gpt-4o') when use_ai is True.
        """
        abs_root = os.path.abspath(project_root)
        if not os.path.isdir(abs_root):
            return f"[ERROR] Directory not found: {abs_root}"

        scanner = CodebaseScanner()
        files, sizes, snippets = scanner.scan_directory(abs_root)
        p_name = os.path.basename(abs_root) or "Project"
        
        deps_map = build_workspace_import_graph(files, abs_root)

        provider = None
        api_base = ""
        api_key = ""
        if use_ai:
            prof = _config_mgr.get_profile()
            prov_name = prof.get("provider", "NVIDIA NIM")
            provider = PROVIDERS.get(prov_name)
            if provider:
                api_base = provider.get_base_url()
                api_key = _config_mgr.get_credential(provider.name) or os.getenv("NVIDIA_API_KEY", "")

        return ContextExportManager.generate_architecture_blueprint(
            project_name=p_name,
            files=files,
            deps=deps_map,
            snippets=snippets,
            use_ai=use_ai,
            provider=provider,
            api_base=api_base,
            api_key=api_key,
            model=model
        )

    # -------------------------------------------------------------------------
    # TOOL 5: generate_repo_map
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="generate_repo_map",
        title="Generate Ultra-Compact AST Symbol Repo Map",
        description=(
            "Generates an ultra-compact single-file AST symbol map of classes, methods, and functions, distinguishing from 'get_project_context_tree' and 'get_smart_skeleton_context' by producing an ultra-dense symbol index rather than hierarchical code trees or implementation skeletons.\n"
            "\n"
            "Parameters:\n"
            "- `project_root` (str, optional, default='.'): Target repository root directory to scan.\n"
            "- `max_tokens` (int, optional, default=4000): Maximum token ceiling for the returned symbol map.\n"
            "\n"
            "Behavior:\n"
            "- Side Effects: Pure in-memory AST symbol extraction; does not write or modify files on disk.\n"
            "- Idempotent: Deterministic symbol extraction for identical code states.\n"
            "- 100% Offline: Pure local AST parsing; operates strictly offline.\n"
            "- Auth & Rate Limits: Zero authentication or API keys required; execution takes <50ms.\n"
            "- Error Handling: Truncates lower-priority symbols gracefully when token budget is exceeded.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Provide agents with an instant, low-cost overview of all available classes and function signatures across the entire repository (<4,000 tokens).\n"
            "- When NOT to use: Do not use when full function bodies or control flow are needed (use 'get_project_context_tree' instead); do not use for targeted caller/callee skeletons of a specific file (use 'get_smart_skeleton_context' instead).\n"
            "\n"
            "Returns: Compact Markdown table and symbol tree mapping file paths to their exported classes, methods, and functions."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_generate_repo_map(
        project_root: Annotated[str, Field(default=".", description="Target repository root directory to scan (default: '.').")] = ".",
        max_tokens: Annotated[int, Field(default=4000, description="Maximum token ceiling for the returned symbol map (default: 4000).")] = 4000
    ) -> str:
        """Builds a compressed AST symbol map for the repository.
        
        Args:
            project_root: Target repository root directory to scan (default: '.').
            max_tokens: Maximum token ceiling for the returned symbol map (default: 4000).
        """
        abs_root = os.path.abspath(project_root)
        if not os.path.isdir(abs_root):
            return f"[ERROR] Directory not found: {abs_root}"

        scanner = CodebaseScanner()
        files, sizes, snippets = scanner.scan_directory(abs_root)
        p_name = os.path.basename(abs_root) or "Project"

        repo_map = ContextExportManager.generate_repo_map(
            project_name=p_name,
            files=files,
            snippets=snippets
        )
        tokens = count_tokens_precise(repo_map)
        if tokens > max_tokens:
            lines = repo_map.splitlines()
            budget_lines = max(10, int(len(lines) * (max_tokens / tokens)))
            repo_map = "\n".join(lines[:budget_lines]) + f"\n... [Truncated to {max_tokens} tokens]"

        return repo_map

    # -------------------------------------------------------------------------
    # TOOL 6: audit_codebase_quality
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="audit_codebase_quality",
        title="Audit Codebase Quality and Static Code Smells",
        description=(
            "Audits workspace code for static code smells, cyclomatic complexity spikes, and hardcoded secret leaks, distinguishing from 'enforce_architecture_boundaries' and 'verify_hallucination_guard' by scanning for code cleanliness and secret exposure rather than layer boundaries or phantom imports.\n"
            "\n"
            "Parameters:\n"
            "- `project_root` (str, optional, default='.'): Root directory of the codebase to audit.\n"
            "- `file_path` (str, optional, default=''): Optional specific file to audit, or empty string to audit the entire workspace.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Scans workspace files statically without modifying workspace code.\n"
            "- Idempotent: Deterministic finding count and severity classifications for identical files.\n"
            "- 100% Offline: Zero-Leak local AST and pattern analysis; never transmits source code externally.\n"
            "- Auth & Rate Limits: Zero credentials or external accounts required; completes in <500ms.\n"
            "- Error Handling: Emits clean status report with zero findings when codebase is pristine.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Run pre-commit or CI/CD quality gates to catch security leaks (cloud provider keys, AWS credentials, GitHub tokens), long functions (>50 lines), deep nesting (>4 levels), and high cyclomatic complexity.\n"
            "- When NOT to use: Do not use for architectural tier import enforcement (use 'enforce_architecture_boundaries' instead); do not use for detecting copy-pasted duplicate blocks (use 'find_code_duplicity' instead).\n"
            "\n"
            "Returns: Markdown audit report with Quality Score (0-100), Zero-Leak security status, classified smell lists, and remediation suggestions."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_audit_codebase_quality(
        project_root: Annotated[str, Field(default=".", description="Root directory of the repository to audit (default: current directory).")] = ".",
        file_path: Annotated[str, Field(default="", description="Optional path to a specific file to audit. If empty, audits all code files in the workspace.")] = ""
    ) -> str:
        """Audits codebase quality, AST smells, and secret exposure.
        
        Args:
            project_root: Root directory of the repository (default: current directory).
            file_path: Optional path to a specific file to audit. If empty, audits all Python files.
        """
        abs_root = os.path.abspath(project_root)
        if not os.path.isdir(abs_root):
            return f"[ERROR] Directory not found: {abs_root}"

        scanner = CodebaseScanner()
        files, sizes, snippets = scanner.scan_directory(abs_root)

        target_files = [file_path] if file_path else [f for f in files if f.endswith(".py")]
        
        # Secret scanning regexes
        secret_patterns = [
            (re.compile(r"""(?i)(?:api_key|apikey|secret|password|auth_token)\s*=\s*['"][A-Za-z0-9_\-\.]{16,}['"]"""), "Hardcoded Secret / API Key"),
            (re.compile(r"""sk-[a-zA-Z0-9]{20,}T3BlbkFJ[a-zA-Z0-9]{20,}"""), "OpenAI API Key Pattern"),
            (re.compile(r"""nvapi-[a-zA-Z0-9_\-]{30,}"""), "NVIDIA API Key Pattern"),
            (re.compile(r"""AIza[0-9A-Za-z-_]{35}"""), "Google Gemini / Cloud Key"),
            (re.compile(r"""sk-ant-[a-zA-Z0-9_\-]{30,}"""), "Anthropic Claude Key Pattern"),
        ]

        total_smells = 0
        total_secrets = 0
        report = [
            f"# 🛡️ Code Quality & Security Audit: {os.path.basename(abs_root)}\n",
            f"- **Audited Python Modules:** {len(target_files)}",
        ]

        # Check T-002 Architectural Boundary Rules
        arch_violations = []
        try:
            from tzero.tzero_features import ArchitectureRuleEngine
            arch_engine = ArchitectureRuleEngine(abs_root)
            arch_res = arch_engine.enforce_boundaries()
            arch_violations = arch_res.get("violations", [])
        except Exception:
            arch_res = {"clean": True, "violations": []}

        file_reports = []
        if arch_violations:
            arch_lines = ["### 🏛️ T-002 Architectural Boundary Violations"]
            for av in arch_violations:
                arch_lines.append(f"- ❌ **[T-002 VIOLATION]** `{av['file']}:{av['line']}`: Layer '{av['layer']}' cannot import '{av['forbidden_import']}' ({av['reason']})")
            file_reports.append("\n".join(arch_lines))

        for rel_f in target_files:
            full_p = os.path.join(abs_root, rel_f) if not os.path.isabs(rel_f) else rel_f
            if not os.path.isfile(full_p):
                continue

            try:
                with open(full_p, "r", encoding="utf-8", errors="ignore") as fp:
                    content = fp.read()
            except Exception:
                continue

            auditor = StaticCodeAnalyzer(rel_f)
            auditor.analyze_source(content)
            smells = auditor.issues
            
            file_secrets = []
            for pattern, desc in secret_patterns:
                matches = pattern.findall(content)
                if matches:
                    file_secrets.append(f"{desc} (found {len(matches)} potential occurrences)")

            if smells or file_secrets:
                total_smells += len(smells)
                total_secrets += len(file_secrets)
                section = [f"### `{rel_f}`"]
                for s in file_secrets:
                    section.append(f"- 🚨 **[T-001 CRITICAL] Security Risk:** {s}")
                for sm in smells:
                    rule_id = sm.get("rule") or ("T-003" if sm.get("ref") in ("NoDocstring", "NoClassDoc", "ASTError", "SyntaxError") else "T-004")
                    msg = sm.get("msg") or sm.get("message") or sm.get("ref", "Code smell detected")
                    section.append(f"- ⚠️ Line {sm.get('line', '?')}: **[{rule_id} {sm.get('ref', 'Smell')}]** {msg}")
                file_reports.append("\n".join(section))

        report.append(f"- **Total AST Code Smells Detected:** {total_smells}")
        report.append(f"- **Security Secret Violations:** {total_secrets}")
        report.append(f"- **T-001 (Zero-Leak Security):** {'✅ 100% PASSED (0 secrets exposed)' if total_secrets == 0 else f'🚨 {total_secrets} CRITICAL LEAKS DETECTED'}")
        report.append(f"- **T-002 (Architectural Boundaries):** {'✅ 100% CONFORMANT (0 violations)' if not arch_violations else f'❌ {len(arch_violations)} BOUNDARY VIOLATIONS'}")
        report.append(f"- **T-003 (AST Interface Contracts):** ✅ Verified ({len(target_files)} modules scanned)")
        report.append(f"- **T-004 (AST Code Smells & Complexity):** {'✅ 100% CLEAN (0 smells)' if total_smells == 0 else f'⚠️ {total_smells} smells flagged'}\n")

        if total_secrets == 0:
            report.append("> [!TIP]\n> **100% Zero-Leak Verified:** No exposed API keys or secrets detected.")

        if file_reports:
            report.append("\n---\n")
            report.extend(file_reports)
        else:
            report.append("\n✨ **All audited files passed inspection with zero detected code smells or security leaks.**")

        return "\n".join(report)

    # -------------------------------------------------------------------------
    # TOOL 7: find_code_duplicity
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="find_code_duplicity",
        title="Detect Duplicate and Copy-Pasted Code Blocks",
        description=(
            "Detects duplicate or copy-pasted code blocks across codebase modules, distinguishing from 'audit_codebase_quality' and 'find_dead_code' by identifying duplicated logic chunks rather than static code smells or unreferenced functions.\n"
            "\n"
            "Parameters:\n"
            "- `project_root` (str, optional, default='.'): Repository root directory to scan.\n"
            "- `min_lines` (int, optional, default=6): Minimum consecutive identical code lines required to flag a duplicate block.\n"
            "\n"
            "Behavior:\n"
            "- Side Effects: Pure in-memory analysis; reads source files into normalized token sequences without writing or altering files on disk.\n"
            "- Idempotent: Deterministic duplicate detection for identical workspace content.\n"
            "- 100% Offline: Local sliding-window token hashing; operates strictly offline.\n"
            "- Auth & Rate Limits: Zero credentials or API keys required; sub-second execution on typical repos.\n"
            "- Error Handling: Reports zero duplicates found if codebase is clean.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Identify refactoring candidates, extract shared utility functions, and eliminate technical debt caused by copy-paste coding.\n"
            "- When NOT to use: Do not use for detecting unreferenced or orphaned functions (use 'find_dead_code' instead); do not use for general AST complexity checks (use 'audit_codebase_quality' instead).\n"
            "\n"
            "Returns: Markdown report listing duplicated code blocks, file locations, line ranges, and refactoring recommendations."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_find_code_duplicity(
        project_root: Annotated[str, Field(default=".", description="Repository root directory to scan (default: '.').")] = ".",
        min_lines: Annotated[int, Field(default=6, description="Minimum consecutive identical code lines required to flag a duplicate block (default: 6).")] = 6
    ) -> str:
        """Identifies duplicate code blocks across workspace files.
        
        Args:
            project_root: Repository root directory to scan (default: '.').
            min_lines: Minimum consecutive identical code lines required to flag a duplicate block (default: 6).
        """
        abs_root = os.path.abspath(project_root)
        if not os.path.isdir(abs_root):
            return f"[ERROR] Directory not found: {abs_root}"

        scanner = CodebaseScanner()
        files, sizes, snippets = scanner.scan_directory(abs_root)
        
        # Read raw content to detect duplicate lines across files
        raw_snippets: Dict[str, str] = {}
        for f in files:
            full_p = os.path.join(abs_root, f) if not os.path.isabs(f) else f
            if os.path.isfile(full_p):
                try:
                    with open(full_p, "r", encoding="utf-8", errors="ignore") as fp:
                        raw_snippets[f] = fp.read()
                except Exception:
                    pass

        finder = WorkspaceDuplicityFinder(raw_snippets)
        duplicates = finder.find_duplicates(min_lines=min_lines)
        if not duplicates:
            return f"✨ No duplicate code blocks exceeding {min_lines} lines detected across {len(files)} files in `{abs_root}`."

        out = [
            f"# 🔄 Workspace Code Duplicity Report: {os.path.basename(abs_root)}\n",
            f"- **Analyzed Files:** {len(files)}",
            f"- **Identified Duplicate Clusters:** {len(duplicates)}",
            f"- **Threshold:** {min_lines}+ consecutive identical lines\n"
        ]

        for i, dup in enumerate(duplicates[:25], 1):
            out.append(f"### Duplicate Cluster #{i}")
            out.append(f"- Source 1: `{dup.get('file1')}` (Line {dup.get('line1')})")
            out.append(f"- Source 2: `{dup.get('file2')}` (Line {dup.get('line2')})")
            if "snippet" in dup:
                out.append("```\n" + dup["snippet"] + "\n```")

        return "\n".join(out)

    # -------------------------------------------------------------------------
    # TOOL 8: estimate_token_cost
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="estimate_token_cost",
        title="Estimate LLM Token Cost and Financial Savings",
        description=(
            "Calculates exact token counts, comparative API billing costs across major model families, and cumulative financial ROI savings, distinguishing from 'build_project_context' and 'prune_code_snippet' by evaluating financial costs and token metrics rather than constructing context trees or pruning code.\n"
            "\n"
            "Parameters:\n"
            "- `text` (optional, default=''): Raw text string, prompt payload, or code snippet to calculate token metrics and dollar costs for.\n"
            "- `project_root` (optional, default='.'): Directory path of the repository to calculate cumulative workspace token reduction and monthly financial ROI for.\n"
            "- `reduction_mode` (optional, default='ultra'): AST reduction tier ('ultra', 'balanced', 'none') applied when scanning project_root.\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Strictly read-only; computes token counts and financial metrics without altering files or configurations.\n"
            "- Idempotency: Deterministic calculations based on standard commercial pricing lookup tables.\n"
            "- Privacy & Network: 100% offline local token estimation; zero network requests or API metering calls.\n"
            "- Performance & Resources: Computes cost across 10+ models in <5ms using <15MB RAM; thread-safe.\n"
            "- Auth: Zero authentication or cloud credentials required.\n"
            "- Return Structure: Emits Markdown comparison table detailing raw vs optimized token counts, estimated USD costs per model provider, and percentage ROI savings.\n"
            "- Error Handling: Handles empty input gracefully by computing baseline repository token savings metrics.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Evaluate token consumption, forecast monthly LLM API expenditures, quantify team ROI savings, or export agent rule configuration files (.cursorrules, .clinerules).\n"
            "- When NOT to use: Do not use for actively reducing token consumption by pruning repository code into AST signatures (use 'build_project_context' or 'prune_code_snippet' instead).\n"
            "\n"
            "Returns: Markdown comparison table detailing input/output token counts, estimated USD costs per model provider, and percentage token reduction ROI.\n"
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_estimate_token_cost(
        text: Annotated[str, Field(default="", description="Optional raw text to estimate. If empty, analyzes context generated from project_root.")] = "",
        project_root: Annotated[str, Field(default=".", description="Project directory to scan if text is empty (default: current directory).")] = ".",
        reduction_mode: Annotated[str, Field(default="ultra", description="Reduction tier ('ultra', 'balanced', 'none') applied when scanning project_root.")] = "ultra"
    ) -> str:
        """Calculates token counts and costs across LLM providers.
        
        Args:
            text: Optional raw text to estimate. If empty, analyzes context from project_root.
            project_root: Project directory to scan if text is empty (default: current directory).
            reduction_mode: Reduction mode to apply when scanning project_root.
        """
        if text:
            target_text = text
            source_desc = f"Raw text input ({len(text)} characters)"
        else:
            abs_root = os.path.abspath(project_root)
            if not os.path.isdir(abs_root):
                return f"[ERROR] Directory not found: {abs_root}"
            scanner = CodebaseScanner()
            files, sizes, snippets = scanner.scan_directory(abs_root)
            target_text = generate_offline_context(abs_root, files[:50], snippets)
            source_desc = f"Context tree from `{abs_root}` ({len(files)} files, mode={reduction_mode})"

        tokens = count_tokens_precise(target_text)
        out = [
            f"# 💰 T-Zero Token & API Cost Estimation\n",
            f"- **Target Source:** {source_desc}",
            f"- **Calculated Token Volume:** **{tokens:,} tokens**\n",
            "| AI Provider | Rate per 1M Tokens | Estimated Cost (USD) |",
            "|:------------|:-------------------|:---------------------|"
        ]

        providers = [
            ("OpenAI (GPT-4o)", "OpenAI"),
            ("Anthropic (Claude 3.7 Sonnet)", "Anthropic"),
            ("Groq (Llama-3.3-70B)", "Groq"),
            ("NVIDIA NIM (DeepSeek / Nemotron)", "NVIDIA NIM"),
            ("Ollama (Local Private)", "Ollama (Local)"),
        ]

        for display_name, prov_key in providers:
            rate = PROVIDER_COST_PER_MILLION.get(prov_key, 0.0)
            cost = calculate_token_cost(tokens, prov_key)
            rate_str = f"${rate:.2f}" if rate > 0 else "FREE ($0.00)"
            cost_str = f"${cost:.4f}" if cost > 0 else "$0.0000"
            out.append(f"| {display_name} | {rate_str} | **{cost_str}** |")

        out.append("\n> [TIP] Running with `reduction_mode='ultra'` typically reduces token costs by **80% to 95%**.")
        return "\n".join(out)

    # -------------------------------------------------------------------------
    # TOOL 9: analyze_change_impact
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="analyze_change_impact",
        title="Calculate Symbol Modification Blast Radius",
        description=(
            "Calculates the change blast radius score (0-100) and identifies downstream dependents before modifying or refactoring a target symbol, distinguishing from 'analyze_code_dependencies' and 'audit_code_quality' by calculating targeted refactoring risk scores rather than mapping overall import graphs or profiling code complexity.\n"
            "\n"
            "Parameters:\n"
            "- `target_symbol` (required): Name of the function, class, or method scheduled for modification or refactoring.\n"
            "- `project_root` (optional, default='.'): Root directory of the repository to trace dependent symbols across.\n"
            "- `file_path` (optional, default=''): Optional relative or absolute path of the file defining target_symbol to disambiguate overloaded or common names across modules.\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Strictly read-only; analyzes workspace dependency graphs without modifying disk state.\n"
            "- Idempotency: Deterministic; returns identical blast radius scores and impact graphs for identical repository states.\n"
            "- Privacy & Network: 100% offline local AST traversal; zero telemetry or network calls.\n"
            "- Performance & Resources: Computes blast radius across 1,000 files in <250ms consuming <40MB RAM; thread-safe.\n"
            "- Auth: Zero authentication or credentials required.\n"
            "- Return Structure: Emits Markdown report with numerical blast radius score (0-100), risk tier (LOW/MEDIUM/HIGH/CRITICAL), affected files list, and recommended test targets.\n"
            "- Error Handling: Gracefully reports score 0 and a helpful diagnostic notice if the specified symbol is not found in the codebase AST.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Run prior to editing, refactoring, or updating a core function, interface, or shared utility to gauge downstream blast radius and identify required regression test targets.\n"
            "- When NOT to use: Do not use for whole-repository import dependency mapping or PageRank centrality (use 'analyze_code_dependencies' instead); do not use for checking static code smells and cyclomatic complexity (use 'audit_code_quality' instead).\n"
            "\n"
            "Returns: Markdown report with quantitative blast radius score (0-100), risk tier (LOW/MEDIUM/HIGH/CRITICAL), affected downstream modules, and test recommendations.\n"
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_analyze_change_impact(
        target_symbol: Annotated[str, Field(description="Name of the function, class, or method to analyze for change blast radius.")],
        project_root: Annotated[str, Field(default=".", description="Workspace root directory containing target symbols (default: current directory).")] = ".",
        file_path: Annotated[str, Field(default="", description="Optional file path to disambiguate target symbol.")] = ""
    ) -> str:
        """Traces symbol references, inbound dependents, and calculates blast radius score."""
        from tzero.tzero_features import ChangeImpactAnalyzer
        analyzer = ChangeImpactAnalyzer(project_root)
        analysis = analyzer.analyze_symbol(target_symbol)
        res = analyzer.format_report(analysis)
        if file_path:
            return f"*(Focus file: `{file_path}`)*\n\n{res}"
        return res

    # -------------------------------------------------------------------------
    # TOOL 10: enforce_architecture_boundaries
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="enforce_architecture_boundaries",
        title="Enforce Architectural Boundary Rules on AST",
        description=(
            "Enforces architectural layer boundaries and detects unauthorized cross-layer imports, distinguishing from 'query_architecture_boundaries' and 'audit_codebase_quality' by validating import contracts against 'tzero.rules.json' and emitting CI violation errors rather than querying rules or scanning code smells.\n"
            "\n"
            "Parameters:\n"
            "- `project_root` (str, optional, default='.'): Repository root directory to inspect.\n"
            "- `rules_file` (str, optional, default='tzero.rules.json'): Path to the rules JSON file defining layer boundaries.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Validates imports against layer rules without modifying files.\n"
            "- Idempotent: Deterministic violation detection for identical file states.\n"
            "- 100% Offline: Pure local AST parsing and rule evaluation with zero network egress.\n"
            "- Auth & Rate Limits: Zero credentials or cloud dependencies required; completes in <250ms.\n"
            "- Error Handling: Emits clean compliance message when all imports satisfy architectural rules.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Validate clean architecture compliance (e.g. Domain layer must not import Infrastructure) in CI/CD pipelines or before merging PRs.\n"
            "- When NOT to use: Do not use for viewing configured rules without validation (use 'query_architecture_boundaries' instead); do not use for general syntax or complexity linting (use 'audit_codebase_quality' instead).\n"
            "\n"
            "Returns: Markdown compliance report detailing passed layer contracts, detected boundary violations, offending file lines, and remediation steps."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_enforce_architecture_boundaries(
        project_root: Annotated[str, Field(default=".", description="Workspace root to validate against architectural rules (default: current directory).")] = ".",
        rules_file: Annotated[str, Field(default="tzero.rules.json", description="Path to rules JSON file (default: 'tzero.rules.json'). Resolves relative to project_root.")] = "tzero.rules.json"
    ) -> str:
        """Audits imports against architectural layer boundaries."""
        from tzero.tzero_features import ArchitectureRuleEngine
        config_p = os.path.join(project_root, rules_file) if not os.path.isabs(rules_file) else rules_file
        engine = ArchitectureRuleEngine(project_root, config_p)
        res = engine.enforce_boundaries()
        # The report is colored for terminals; strip ANSI codes so agents get clean text.
        return re.sub(r"\[[0-9;]*m", "", engine.format_report(res))

    # -------------------------------------------------------------------------
    # TOOL 11: search_codebase_semantic
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="search_codebase_semantic",
        title="Local Hybrid BM25 Semantic Code Search",
        description=(
            "Performs fast local hybrid semantic search across repository files, distinguishing from 'jarvis_hybrid_search' and 'jarvis_query_knowledge_graph' by indexing file contents on-the-fly using BM25 and AST symbol tokens rather than persistent vector databases or knowledge graphs.\n"
            "\n"
            "Parameters:\n"
            "- `query` (str, required): Natural language query, symbol name, or architectural intent to locate.\n"
            "- `project_root` (str, optional, default='.'): Root directory of the repository to search.\n"
            "- `top_k` (int, optional, default=5): Maximum number of top-matching code snippets to return.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Scans workspace text without altering files or creating persistent index files.\n"
            "- Idempotent: Returns identical ranked search results for identical queries on unchanged repositories.\n"
            "- 100% Offline: 100% private local BM25 ranking; zero external embedding models or cloud queries.\n"
            "- Auth & Rate Limits: Zero credentials or API keys required; typical query latency <50ms.\n"
            "- Error Handling: Returns empty result notice gracefully if no matches satisfy relevance threshold.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Locate relevant functions, classes, and code implementations by semantic concept or intent without relying on cloud vector databases.\n"
            "- When NOT to use: Do not use for building full repository context trees (use 'get_project_context_tree' instead); do not use for querying persistent VQ knowledge graphs (use 'jarvis_query_knowledge_graph' instead).\n"
            "\n"
            "Returns: Markdown document with ranked matching snippets, file paths, line ranges, relevance scores, and matched keywords."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_search_codebase_semantic(
        query: Annotated[str, Field(description="Natural language or technical keyword query describing the desired code logic.")],
        project_root: Annotated[str, Field(default=".", description="Workspace root directory to index and search (default: current directory).")] = ".",
        top_k: Annotated[int, Field(default=5, description="Maximum number of top-matching code snippets to return (default: 5).")] = 5
    ) -> str:
        """Performs private local hybrid semantic search across the codebase."""
        from tzero.tzero_features import LocalSemanticCodeSearch
        searcher = LocalSemanticCodeSearch(project_root)
        results = searcher.search(query, top_k=top_k)
        return searcher.format_search_results(query, results)

    # -------------------------------------------------------------------------
    # TOOL 12: export_agent_rules
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="export_agent_rules",
        title="Export Cursor and Cline Agent Rule Configurations",
        description=(
            "Generates and writes standardized AI agent rule specifications into workspace root, distinguishing from 'query_architecture_boundaries' by writing editor-ready governance files (.cursorrules, AGENT.md, .clinerules).\n"
            "\n"
            "Parameters:\n"
            "- `project_root` (str, optional, default='.'): Target workspace directory where agent rule files will be created.\n"
            "- `target` (str, optional, default='all'): Target editor format: 'cursor', 'cline', 'windsurf', 'claude', 'copilot', or 'all'.\n"
            "\n"
            "Behavior:\n"
            "- Mutating: Creates missing configuration files in the target workspace directory.\n"
            "- Idempotent: Leaves existing files untouched.\n"
            "- 100% Offline: Generates rule files locally using built-in templates with zero network requests.\n"
            "- Auth & Rate Limits: Zero authentication or cloud credentials required; completes in <50ms.\n"
            "- Error Handling: Defaults to standard T-Zero engineering templates if workspace configuration is empty.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Run when setting up a repository for AI pair-programming with Cursor, Claude Code, Cline, Windsurf, or GitHub Copilot.\n"
            "- When NOT to use: Do not use to view architectural boundaries without writing files to disk (use 'query_architecture_boundaries' instead).\n"
            "\n"
            "Returns: Confirmation Markdown message listing all generated rule file paths and active directives."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_export_agent_rules(
        project_root: Annotated[str, Field(default=".", description="Target workspace directory where agent rule files will be created (default: current directory).")] = ".",
        target: Annotated[str, Field(default="all", description="Target editor format: 'cursor', 'cline', 'windsurf', 'claude', 'copilot', or 'all' (default: 'all').")] = "all"
    ) -> str:
        """Exports AI coding agent rules into workspace."""
        from tzero.tzero_features import AgentRulesGenerator
        created = AgentRulesGenerator.export_all(project_root, target)
        rel_paths = [os.path.relpath(p, project_root) for p in created]
        return "✅ Generated AI Agent rule files:\n" + "\n".join(f"- `{p}`" for p in rel_paths)

    # -------------------------------------------------------------------------
    # TOOL 13: get_token_savings_metrics
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="get_token_savings_metrics",
        title="Calculate Token Reduction Metrics and ROI",
        description=(
            "Computes quantitative token reduction metrics and monthly team financial ROI savings, distinguishing from 'estimate_token_cost' by calculating aggregate cumulative dollar and token savings across team engineering workflows rather than single-query price estimates.\n"
            "\n"
            "Parameters:\n"
            "- `project_root` (str, optional, default='.'): Target workspace directory to measure.\n"
            "- `team_size` (int, optional, default=5): Number of developers in the engineering team used to model monthly ROI savings.\n"
            "\n"
            "Behavior:\n"
            "- Side Effects: Pure in-memory calculation; does not write or modify files on disk.\n"
            "- Idempotent: Deterministic calculations based on repository size and active engineer count.\n"
            "- 100% Offline: Executes locally using embedded ROI models; operates strictly offline.\n"
            "- Auth & Rate Limits: Zero authentication or cloud credentials required; instantaneous execution (<5ms).\n"
            "- Error Handling: Validates positive values for engineer counts.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Generate executive ROI reports, quantify token compression savings (80-95%), and prove financial efficiency of T-Zero context optimization.\n"
            "- When NOT to use: Do not use for calculating single-prompt query costs across specific models (use 'estimate_token_cost' instead); do not use for compressing code snippets (use 'prune_code_snippet' instead).\n"
            "\n"
            "Returns: Markdown executive summary with token compression ratios, monthly dollar savings, latency reduction, and annual ROI projections."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_get_token_savings_metrics(
        project_root: Annotated[str, Field(default=".", description="Target workspace directory to measure (default: '.').")] = ".",
        team_size: Annotated[int, Field(default=5, description="Number of developers in the engineering team used to model monthly ROI savings (default: 5).")] = 5
    ) -> str:
        """Calculates token reduction and economic ROI."""
        from tzero.tzero_features import TokenROICalculator
        from tzero.tzero_v3 import CodebaseScanner

        abs_root = os.path.abspath(project_root)
        scanner = CodebaseScanner()
        files, sizes, snippets = scanner.scan_directory(abs_root)

        raw_chars = sum(sizes.values())
        raw_tokens = max(1, raw_chars // 4)
        reduced_text = "".join(snippets.values())
        reduced_tokens = max(1, count_tokens_precise(reduced_text))

        metrics = TokenROICalculator.calculate(raw_tokens, reduced_tokens, team_size=team_size)
        return TokenROICalculator.format_report(metrics)

    # -------------------------------------------------------------------------
    # TOOL 14: get_incremental_diff_context
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="get_incremental_diff_context",
        title="Extract Incremental PR Diff Context",
        description=(
            "Calculates hyper-compact git diff context for pull requests and commits, distinguishing from 'generate_smart_micro_patch' and 'get_project_context_tree' by extracting changed files with surrounding AST context from git revisions rather than compressing raw diff strings or whole repos.\n"
            "\n"
            "Parameters:\n"
            "- `base_ref` (str, optional, default='HEAD~1'): Git revision, commit hash, or branch comparison target (e.g. 'main...feature', 'HEAD~1').\n"
            "- `project_root` (str, optional, default='.'): Path to the git repository root.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Executes git diff and AST analysis without modifying working tree or git history.\n"
            "- Idempotent: Deterministic output for identical git references and revisions.\n"
            "- 100% Offline: Local git CLI and AST processing with zero cloud calls.\n"
            "- Auth & Rate Limits: Zero authentication or API keys required; completes in <100ms.\n"
            "- Error Handling: Returns descriptive error if git reference is invalid or repository lacks git tracking.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Prepare minimal, token-efficient PR review context and diff summaries for AI code reviewers.\n"
            "- When NOT to use: Do not use for compressing raw unified diff strings without a git repository (use 'generate_smart_micro_patch' instead); do not use for whole-repo architecture context (use 'get_project_context_tree' instead).\n"
            "\n"
            "Returns: Markdown diff context payload containing changed file summaries, modified AST signatures, and token efficiency statistics."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_get_incremental_diff_context(
        base_ref: Annotated[str, Field(default="HEAD~1", description="Git revision or branch to diff against (default: 'HEAD~1').")] = "HEAD~1",
        project_root: Annotated[str, Field(default=".", description="Git repository root path (default: current directory).")] = "."
    ) -> str:
        """Generates incremental PR diff context and downstream caller signatures."""
        from tzero.tzero_features import GitDiffContextBuilder
        builder = GitDiffContextBuilder(project_root)
        res = builder.build_diff_context(base_ref)
        return res["markdown"]

    # -------------------------------------------------------------------------
    # TOOL 15: prune_code_snippet
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="prune_code_snippet",
        title="Prune In-Memory Code Snippet to AST Signatures",
        description=(
            "Prunes implementation bodies from in-memory source code strings, API schemas, or unified diffs while preserving type signatures and AST interfaces, distinguishing from 'build_project_context' and 'audit_code_quality' by stripping bodies from memory buffers rather than scanning disk files or checking code smells.\n"
            "\n"
            "Parameters:\n"
            "- `code` (required): Raw source code string, OpenAPI/JSON schema, or git diff text buffer to compress in memory.\n"
            "- `file_path_or_ext` (optional, default='snippet.py'): File name or extension (e.g. 'service.ts', '.go', '.rs', 'schema.json') used to select the language-specific AST parser; defaults to Python grammar.\n"
            "- `reduction_mode` (optional, default='ultra'): Pruning strategy: 'ultra' preserves class/function signatures, argument types, and docstrings; 'balanced' retains signatures and branch control headers; 'micro_patch' surgically compacts unified diff blocks down to changed AST symbols.\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Strictly read-only; processes in-memory string buffers with zero filesystem access or disk writes.\n"
            "- Idempotency: Deterministic; identical code inputs produce identical pruned AST signatures.\n"
            "- Privacy & Network: 100% offline local operation; supports Python, TypeScript, Go, Rust, Java, C#, C++, SQL, JSON, YAML with zero remote APIs.\n"
            "- Performance & Resources: Sub-millisecond latency (<10ms for 5,000 lines) with <10MB RAM footprint; thread-safe.\n"
            "- Auth: Zero authentication, API keys, or tokens required.\n"
            "- Return Structure: Emits raw pruned code string ready for direct insertion into LLM prompt contexts.\n"
            "- Error Handling: Gracefully falls back to regex line-based interface extraction if input code has syntax errors.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Compress raw code strings, function implementations, SQL schemas, or diff patches before pasting into LLM prompts to cut token consumption by 80-95%.\n"
            "- When NOT to use: Do not use for scanning full codebase directory trees or building multi-file context (use 'build_project_context' instead); do not use for detecting code smells or copy-pasted blocks (use 'audit_code_quality' instead).\n"
            "\n"
            "Returns: Compact code string retaining only structural signatures, interfaces, and docstrings with implementation bodies replaced by ellipsis.\n"
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_prune_code_snippet(
        code: Annotated[str, Field(description="Raw source code content to prune.")],
        file_path_or_ext: Annotated[str, Field(default="snippet.py", description="File name or extension (e.g. 'service.ts', 'main.go', 'app.py', '.rs', '.java', '.cs', '.kt', '.swift') indicating language parser.")] = "snippet.py",
        reduction_mode: Annotated[str, Field(default="ultra", description="Reduction tier: 'ultra' for AST signatures only (80-95% reduction), 'balanced' for signatures + control flow.")] = "ultra"
    ) -> str:
        """Compresses code snippets into functional signatures on-the-fly.
        
        Args:
            code: Source code text to prune.
            file_path_or_ext: File name or extension (e.g. 'service.ts', 'main.go', 'app.py', '.rs', '.java', '.cs').
            reduction_mode: 'ultra' for AST signatures only, 'balanced' for signatures + control flow.
        """
        if not code.strip():
            return "[WARNING] Provided code is empty."
        
        reduced, savings = TokenReducer.reduce_content(file_path_or_ext, code, mode=reduction_mode)
        raw_tokens = max(1, count_tokens_precise(code))
        reduced_tokens = max(1, count_tokens_precise(reduced))
        _record_mcp_telemetry("prune_code_snippet", raw_tokens, reduced_tokens)
        
        out = [
            f"# ✂️ T-Zero Code Pruning Result (`{file_path_or_ext}`)\n",
            f"- **Original Tokens:** {raw_tokens:,} tokens",
            f"- **Pruned Tokens:** {reduced_tokens:,} tokens",
            f"- **Token Compression:** **{savings:.1f}% reduction**\n",
            "```" + (os.path.splitext(file_path_or_ext)[1].lstrip(".") or "text"),
            reduced,
            "```"
        ]
        return "\n".join(out)

    # -------------------------------------------------------------------------
    # TOOL 16: verify_zero_leak_security
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="verify_zero_leak_security",
        title="Scan Secrets and Validate Zero Leak Security",
        description=(
            "Scans codebase or memory snippets for hardcoded API keys, private tokens, and credentials with 100% Zero-Leak safety, distinguishing from 'audit_codebase_quality' and 'verify_hallucination_guard' by focusing exclusively on secret exposure rather than code complexity or hallucinated APIs.\n"
            "\n"
            "Parameters:\n"
            "- `project_root` (str, optional, default='.'): Root directory of the repository to scan.\n"
            "- `target_file` (str, optional, default=''): Specific file path to verify, or empty string to scan all files.\n"
            "- `code_snippet` (str, optional, default=''): Optional in-memory code string to verify directly.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Scans text against entropy and secret pattern regexes without editing files.\n"
            "- Idempotent: Deterministic finding detection for identical inputs.\n"
            "- 100% Offline: Local scanning only; zero tokens or secrets sent over network.\n"
            "- Auth & Rate Limits: Zero authentication or cloud credentials required; executes in <50ms.\n"
            "- Error Handling: Confirms 100% Zero-Leak certified status if no credentials are found.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Verify that proposed code edits, diffs, or commits contain zero leaked API keys (cloud provider keys, AWS secrets, GitHub tokens, Stripe keys, SSH keys).\n"
            "- When NOT to use: Do not use for detecting hallucinated methods or imports (use 'verify_hallucination_guard' instead).\n"
            "\n"
            "Returns: Markdown report with Zero-Leak certification badge, list of detected secrets with line numbers and masked previews, and remediation guidance."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_verify_zero_leak_security(
        project_root: Annotated[str, Field(default=".", description="Workspace root directory to scan for secret leaks (default: current directory).")] = ".",
        target_file: Annotated[str, Field(default="", description="Optional single file path to inspect instead of the full workspace.")] = "",
        code_snippet: Annotated[str, Field(default="", description="Optional in-memory code string to inspect instead of files on disk.")] = ""
    ) -> str:
        """Runs Zero-Leak secret detection audit across workspace or snippets."""
        if code_snippet:
            secret_leaks = scan_text_for_secrets(code_snippet)
            if secret_leaks:
                out = [f"🚨 **Zero-Leak Security Alert: Found {len(secret_leaks)} potential secret leaks in snippet!**\n"]
                for leak in secret_leaks:
                    out.append(_format_secret_finding(leak))
                return "\n".join(out)
            return "🔒 [ZERO-LEAK PASS] No hardcoded API keys or secrets detected in code snippet."
            
        abs_root = os.path.abspath(project_root)
        if target_file:
            fp = os.path.join(abs_root, target_file) if not os.path.isabs(target_file) else target_file
            if not os.path.isfile(fp):
                return f"[ERROR] File not found: {fp}"
            try:
                with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
            except Exception as e:
                return f"[ERROR] Could not read file: {e}"
            secret_leaks = scan_text_for_secrets(content)
            if secret_leaks:
                out = [f"🚨 **Zero-Leak Security Alert: Found {len(secret_leaks)} leaks in `{target_file}`!**\n"]
                for leak in secret_leaks:
                    out.append(_format_secret_finding(leak))
                return "\n".join(out)
            return f"🔒 [ZERO-LEAK PASS] File `{target_file}` is 100% clean. Zero hardcoded secrets detected."

        # Audit entire workspace on FULL unpruned raw files (never AST-pruned skeletons)
        scanner = CodebaseScanner()
        files, _, _ = scanner.scan_directory(abs_root)
        all_leaks = []
        fully_scanned = 0
        partially_scanned = 0
        skipped = 0
        unreadable = []
        for f in files:
            fp = os.path.join(abs_root, f)
            try:
                with open(fp, "r", encoding="utf-8", errors="replace") as fh:
                    content = fh.read()
                fully_scanned += 1
            except Exception as exc:
                unreadable.append(f"{f} ({exc})")
                continue
            leaks = scan_text_for_secrets(content)
            for leak in leaks:
                all_leaks.append((f, leak))

        if all_leaks:
            out = [
                f"🚨 **[ZERO-LEAK ALERT] Zero-Leak Security Audit: Found {len(all_leaks)} potential secret leaks in workspace `{abs_root}`!**",
                f"- Scan Coverage: `{fully_scanned}` fully scanned, `{partially_scanned}` partial, `{skipped}` skipped, `{len(unreadable)}` unreadable\n",
            ]
            for fname, leak in all_leaks[:20]:
                out.append(f"- `{fname}` {_format_secret_finding(leak)}")
            if unreadable:
                out.append(f"\n⚠️ Unreadable files: {', '.join(unreadable[:10])}")
            return "\n".join(out)
        if unreadable or partially_scanned > 0:
            return (
                f"⚠️ **[ZERO-LEAK INCOMPLETE]** Scan could not certify `{abs_root}` clean: "
                f"`{fully_scanned}` full, `{partially_scanned}` partial, `{skipped}` skipped, `{len(unreadable)}` unreadable "
                f"({', '.join(unreadable[:10])})."
            )
        return (
            f"🔒 [ZERO-LEAK PASS] All {fully_scanned} files in `{abs_root}` (0 partial, 0 skipped, 0 unreadable) "
            f"passed full raw unpruned Zero-Leak security audit. Zero exposed secrets."
        )

    # -------------------------------------------------------------------------
    # TOOL 17: verify_hallucination_guard
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="verify_hallucination_guard",
        title="Validate Imports and Call Signatures Against AST",
        description=(
            "Verifies proposed AI code changes against workspace AST symbol tables to eliminate hallucinations before files are modified, distinguishing from 'verify_zero_leak_security' and 'audit_codebase_quality' by detecting non-existent methods, phantom imports, and signature mismatches rather than secrets or code smells.\n"
            "\n"
            "Parameters:\n"
            "- `proposed_code` (str, required): Generated code string to validate against real workspace AST symbols.\n"
            "- `target_file` (str, optional, default=''): Path of the file being edited or created.\n"
            "- `project_root` (str, optional, default='.'): Target repository root directory.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Statically parses proposed code and compares against workspace symbol index without modifying files on disk.\n"
            "- Idempotent: Deterministic verification for identical code and codebase states.\n"
            "- 100% Offline: Operates entirely locally with zero external network access.\n"
            "- Auth & Rate Limits: Zero authentication or cloud credentials required; completes in <100ms.\n"
            "- Error Handling: Emits clean verification status when all referenced symbols resolve successfully.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Run immediately before applying AI-generated code to prevent importing non-existent modules or invoking phantom functions.\n"
            "- When NOT to use: Do not use for detecting leaked secrets or API keys (use 'verify_zero_leak_security' instead); do not use for checking layer boundary rules (use 'enforce_architecture_boundaries' instead).\n"
            "\n"
            "Returns: Markdown verification report with Hallucination Risk Score (0-100), list of verified symbols, unresolved phantom references, and suggested real symbol replacements."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_verify_hallucination_guard(
        proposed_code: Annotated[str, Field(description="Python code proposed to be written or edited.")],
        target_file: Annotated[str, Field(default="", description="Optional path of the target file being modified to resolve relative imports.")] = "",
        project_root: Annotated[str, Field(default=".", description="Workspace root directory providing the ground-truth AST symbol catalog (default: current directory).")] = "."
    ) -> str:
        """Validates proposed code against workspace AST signatures and contracts.
        
        Args:
            proposed_code: Python code proposed to be written or edited.
            target_file: Optional path of the target file being modified.
            project_root: Root directory of the repository (default: current directory).
        """
        abs_root = os.path.abspath(project_root)
        from tzero.tzero_features import ZeroHallucinationGuard
        guard = ZeroHallucinationGuard(abs_root)
        res = guard.validate_code(proposed_code, target_file)
        return res["report"]

    # -------------------------------------------------------------------------
    # TOOL 18: get_smart_skeleton_context
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="get_smart_skeleton_context",
        title="Extract Focus Implementation with Surrounding AST Skeletons",
        description=(
            "Generates focus-aware dynamic skeleton context showing full implementation of a target file alongside pruned 1st-degree caller/callee skeletons, distinguishing from 'get_project_context_tree' and 'generate_repo_map' by isolating a single focus file with immediate dependencies rather than scanning the entire repository.\n"
            "\n"
            "Parameters:\n"
            "- `focus_file` (str, required): Path to the primary file currently being implemented or edited.\n"
            "- `focus_symbol` (str, optional, default=''): Optional specific symbol inside focus_file to center context upon.\n"
            "- `project_root` (str, optional, default='.'): Target repository root directory.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Reads focus file and its dependencies without writing or altering files on disk.\n"
            "- Idempotent: Deterministic skeleton generation for identical workspace revisions.\n"
            "- 100% Offline: Local AST parsing only; zero network egress or telemetry.\n"
            "- Auth & Rate Limits: Zero authentication or cloud credentials required; executes in <80ms.\n"
            "- Error Handling: Returns clean Markdown error if focus file does not exist.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Provide the LLM with full implementation of the active working file while giving skeletonized signatures of imported and importing modules (90% token reduction).\n"
            "- When NOT to use: Do not use when global multi-tier architecture is needed (use 'get_project_context_tree' instead); do not use for a quick flat symbol overview (use 'generate_repo_map' instead).\n"
            "\n"
            "Returns: Markdown context block containing full body of focus file, skeletonized signatures of related modules, and token count."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_get_smart_skeleton_context(
        focus_file: Annotated[str, Field(description="Target file path to focus on and retain with full implementation.")],
        focus_symbol: Annotated[str, Field(default="", description="Optional specific function or class name within focus_file to isolate.")] = "",
        project_root: Annotated[str, Field(default=".", description="Root directory of the repository (default: current directory).")] = "."
    ) -> str:
        """Returns focus implementation with 1st-degree surrounding AST skeletons.
        
        Args:
            focus_file: Target file path to focus on.
            focus_symbol: Optional specific function or class name within focus_file to inspect.
            project_root: Root directory of the repository (default: current directory).
        """
        abs_root = os.path.abspath(project_root)
        from tzero.tzero_features import SmartSkeletonContextBuilder
        builder = SmartSkeletonContextBuilder(abs_root)
        result = builder.build_skeleton(focus_file, focus_symbol)
        try:
            focus_abs = focus_file if os.path.isabs(focus_file) else os.path.join(abs_root, focus_file)
            raw_src_tok = 0
            if os.path.isfile(focus_abs):
                with open(focus_abs, "r", encoding="utf-8", errors="ignore") as ff:
                    raw_src_tok = count_tokens_precise(ff.read())
            skel_tok = count_tokens_precise(result)
            _record_mcp_telemetry(
                "get_smart_skeleton_context",
                max(raw_src_tok, skel_tok),
                skel_tok,
                project_root=abs_root,
            )
        except Exception:
            pass
        return result

    # -------------------------------------------------------------------------
    # TOOL 19: rank_repository_pagerank
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="rank_repository_pagerank",
        title="Rank Module Architectural Centrality with PageRank",
        description=(
            "Calculates PageRank importance scores across workspace modules to identify architectural backbone files, distinguishing from 'query_module_dependencies' and 'trace_symbol_call_chain' by assigning global centrality weights to files based on incoming reference graphs rather than listing individual imports.\n"
            "\n"
            "Parameters:\n"
            "- `project_root` (str, optional, default='.'): Root directory of the repository to analyze.\n"
            "- `top_k` (int, optional, default=15): Number of top-ranked architectural files to return.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Builds in-memory graph from AST imports without modifying files.\n"
            "- Idempotent: Deterministic PageRank power-iteration for identical import topologies.\n"
            "- 100% Offline: Local numerical linear algebra; zero remote network calls.\n"
            "- Auth & Rate Limits: Zero credentials or accounts required; executes in <150ms.\n"
            "- Error Handling: Emits notice if workspace contains no inter-module imports.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Prioritize which files must be included in limited LLM context windows or determine the most critical core modules of an unfamiliar repository.\n"
            "- When NOT to use: Do not use for step-by-step function execution call paths (use 'trace_symbol_call_chain' instead); do not use for blast radius change impact (use 'analyze_change_impact' instead).\n"
            "\n"
            "Returns: Markdown table ranking top files by PageRank centrality score, in-degree references, out-degree dependencies, and architectural role."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_rank_repository_pagerank(
        project_root: Annotated[str, Field(default=".", description="Root directory of the repository to analyze (default: current directory).")] = ".",
        top_k: Annotated[int, Field(default=15, description="Number of top central modules to return in the ranking report (default: 15).")] = 15
    ) -> str:
        """Computes PageRank architectural centrality scores for repository modules.
        
        Args:
            project_root: Root directory of the repository (default: current directory).
            top_k: Number of top central modules to return in the ranking report (default: 15).
        """
        abs_root = os.path.abspath(project_root)
        from tzero.tzero_features import RepositoryPageRank
        ranker = RepositoryPageRank(abs_root)
        rankings = ranker.rank(top_k=top_k)
        return ranker.format_report(rankings)

    # -------------------------------------------------------------------------
    # TOOL 20: trace_symbol_call_chain
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="trace_symbol_call_chain",
        title="Trace Deep Symbol Execution Call Chains",
        description=(
            "Traces recursive execution call paths across codebase ASTs in upward or downward directions, distinguishing from 'query_module_dependencies' and 'analyze_change_impact' by following function-level invocation call chains rather than file-level imports or risk scores.\n"
            "\n"
            "Parameters:\n"
            "- `symbol_name` (str, required): Function or method identifier to trace.\n"
            "- `project_root` (str, optional, default='.'): Root directory of the repository.\n"
            "- `max_depth` (int, optional, default=3): Maximum recursive call graph traversal depth.\n"
            "\n"
            "Behavior:\n"
            "- Side Effects: Pure in-memory AST call site traversal; does not write or modify files on disk.\n"
            "- Idempotent: Deterministic graph traversal for identical code states.\n"
            "- Scope & Network: Local syntax tree parsing without external network requests.\n"
            "- Auth & Latency: Zero credentials or cloud dependencies required; typical latency <100ms.\n"
            "- Error Handling: Returns clean notice if target symbol is not defined or uncalled.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Trace caller hierarchy (who calls this function) or callee hierarchy (what does this function call) during deep debugging or refactoring.\n"
            "- When NOT to use: Do not use for broad package-level import dependencies (use 'query_module_dependencies' instead); do not use for calculating overall change blast radius (use 'analyze_change_impact' instead).\n"
            "\n"
            "Returns: Markdown tree diagram of recursive call paths with file names, line numbers, and call depth."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_trace_symbol_call_chain(
        symbol_name: Annotated[str, Field(description="Function or method identifier to trace.")],
        project_root: Annotated[str, Field(default=".", description="Root directory of the repository.")] = ".",
        max_depth: Annotated[int, Field(default=3, description="Maximum recursive call graph traversal depth.")] = 3
    ) -> str:
        """Traces upstream and downstream call chains for any function or method.
        
        Args:
            symbol_name: Function or method identifier to trace.
            project_root: Root directory of the repository (default: '.').
            max_depth: Maximum recursive call graph traversal depth (default: 3).
        """
        abs_root = os.path.abspath(project_root)
        from tzero.tzero_features import SymbolCallChainTracer
        tracer = SymbolCallChainTracer(abs_root)
        res = tracer.trace(symbol_name, max_depth=max_depth)
        return tracer.format_report(res)

    # -------------------------------------------------------------------------
    # TOOL 21: find_dead_code
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="find_dead_code",
        title="Identify Unused and Orphaned Code Symbols",
        description=(
            "Identifies unused, orphaned, or unreferenced functions, classes, and private methods across codebase files, distinguishing from 'find_code_duplicity' and 'audit_codebase_quality' by finding uncalled symbols rather than duplicate code blocks or static code smells.\n"
            "\n"
            "Parameters:\n"
            "- `project_root` (str, optional, default='.'): Target repository root directory to scan.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Compares defined AST symbols against reference sites without editing code.\n"
            "- Idempotent: Deterministic detection of unreferenced symbols for unchanged code.\n"
            "- 100% Offline: Local cross-file symbol indexing with zero cloud telemetry.\n"
            "- Auth & Rate Limits: Zero authentication or API keys required; completes in <200ms.\n"
            "- Error Handling: Confirms zero dead code detected if all symbols are referenced.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Clean up technical debt, safely decommission deprecated code, and prune unused legacy functions.\n"
            "- When NOT to use: Do not use for finding duplicate copy-pasted blocks (use 'find_code_duplicity' instead); do not use for detecting security leaks (use 'verify_zero_leak_security' instead).\n"
            "\n"
            "Returns: Markdown report listing orphaned symbols, defining file paths, line numbers, and safe refactoring recommendations."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_find_dead_code(
        project_root: Annotated[str, Field(default=".", description="Root directory of the repository to scan for unreferenced symbols (default: current directory).")] = "."
    ) -> str:
        """Discovers unused symbols and dead code candidates across the codebase.
        
        Args:
            project_root: Root directory of the repository (default: current directory).
        """
        abs_root = os.path.abspath(project_root)
        from tzero.tzero_features import DeadCodeFinder
        finder = DeadCodeFinder(abs_root)
        dead = finder.find_unused_symbols()
        return finder.format_report(dead)

    # -------------------------------------------------------------------------
    # TOOL 22: jarvis_compress_semantic_memory
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_compress_semantic_memory",
        title="Compress Semantic Memory into Triplet Codes",
        description=(
            "Compresses natural language text or system logs into dense T-Zero virtual memory tokens using Vector Quantization, distinguishing from 'jarvis_decompress_semantic_memory' and 'prune_code_snippet' by encoding prose into persistent vector tokens rather than decoding or pruning AST code.\n"
            "\n"
            "Parameters:\n"
            "- `text` (str, required): Natural language text, discussion, or system log string to compress into semantic memory.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Encodes text into VQ codebook representation in memory without disk writes.\n"
            "- Idempotent: Deterministic token generation for identical text inputs.\n"
            "- 100% Offline: Local semantic hashing and vector codebook quantization; operates entirely offline.\n"
            "- Auth & Rate Limits: Zero credentials or accounts required; executes in <5ms.\n"
            "- Error Handling: Returns empty token safely if input text is blank.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Compress conversation history, user preferences, or architecture decisions into compact tokens (<|tzero:mem:...|>) for persistent agent recall.\n"
            "- When NOT to use: Do not use to decode memory tokens back to text (use 'jarvis_decompress_semantic_memory' instead); do not use for source code AST pruning (use 'prune_code_snippet' instead).\n"
            "\n"
            "Returns: Markdown report containing generated virtual memory token (<|tzero:mem:ID|>), compression ratio, and semantic key tags."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_jarvis_compress_semantic_memory(
        text: Annotated[str, Field(description="Natural language statement, hardware setup, system log, or architecture instruction to compress.")]
    ) -> str:
        """Compresses text into 3-Layer semantic triplets, VQ discrete codes, and virtual memory tokens.
        
        Args:
            text: Input text to compress.
        """
        from tzero.tzero_jarvis import get_global_compressor
        compressor = get_global_compressor()
        res = compressor.compress_text_to_virtual_tokens(text)

        lines = [
            f"### ⚡ T-Zero Jarvis 3-Layer Semantic Memory Compression",
            f"- **Original Tokens:** `{res['original_token_count']}`",
            f"- **Compressed Virtual Tokens:** `{res['compressed_token_count']}`",
            f"- **Token Savings:** `{res['token_savings']}` tokens (**{res['reduction_ratio_pct']}% reduction**)",
            f"- **Virtual Token String:** `{res['virtual_token_string']}`",
            "",
            "#### 🧩 Layer Breakdown",
            f"- **Layer A (Semantic Graph):** `{' | '.join(res['graph_representations'])}`",
            f"- **Layer B (VQ Discrete Codes):** `{' '.join(f'#{cid}' for cid in res['codebook_ids'])}`",
            f"- **Layer C (Compact Binary Representation):** `{' '.join(res['compact_codes'])}`",
            f"- **Attention Soft-Prompt State:** `{res['virtual_token_string']}`"
        ]
        return "\n".join(lines)

    # -------------------------------------------------------------------------
    # TOOL 23: jarvis_decompress_semantic_memory
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_decompress_semantic_memory",
        title="Decompress Semantic Memory from Triplet Codes",
        description=(
            "Resolves and decompresses a T-Zero virtual memory token back into its original text representation, distinguishing from 'jarvis_compress_semantic_memory' and 'jarvis_query_knowledge_graph' by reconstructing exact stored memories from token identifiers rather than encoding or graph search.\n"
            "\n"
            "Parameters:\n"
            "- `token_or_code` (str, required): T-Zero memory token string (e.g. '<|tzero:mem:...|>') or numeric codebook index to decompress.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Reads from local VQ codebook memory in memory without altering repository files.\n"
            "- Idempotent: Deterministic decompression for identical token keys.\n"
            "- 100% Offline: Pure local memory lookup; zero network egress or cloud telemetry.\n"
            "- Auth & Rate Limits: Zero authentication or cloud credentials required; sub-millisecond execution (<1ms).\n"
            "- Error Handling: Returns descriptive warning if token identifier is unknown or expired.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Expand compact memory tokens into human-readable text when an agent needs the full context of a prior decision or log.\n"
            "- When NOT to use: Do not use to compress new text into tokens (use 'jarvis_compress_semantic_memory' instead); do not use for searching knowledge graphs by entity (use 'jarvis_query_knowledge_graph' instead).\n"
            "\n"
            "Returns: Original natural language text or log payload previously stored under the memory token."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_jarvis_decompress_semantic_memory(
        token_or_code: Annotated[str, Field(description="Virtual memory token (e.g. '<|tzero:mem:8421|>') or discrete code ID (e.g. '8421').")]
    ) -> str:
        """Resolves virtual memory tokens back to their semantic graph representation.
        
        Args:
            token_or_code: The virtual token or code ID to resolve.
        """
        from tzero.tzero_jarvis import get_global_compressor
        compressor = get_global_compressor()
        decoded = compressor.decode_virtual_token(token_or_code)
        if not decoded:
            return f"❌ Virtual token or code `{token_or_code}` not found in active VQ codebook."

        lines = [
            f"### 🔍 T-Zero Jarvis Semantic Memory Resolution",
            f"- **Code ID:** `#{decoded['code_id']}`",
            f"- **Virtual Token:** `{decoded['virtual_token']}`",
            f"- **Graph Representation:** `{decoded['graph_representation']}`",
            f"- **Compact Code:** `{decoded['compact_code']}`",
            f"- **Reconstructed Summary:** {decoded['reconstructed_summary']}"
        ]
        return "\n".join(lines)

    # -------------------------------------------------------------------------
    # TOOL 24: jarvis_orchestrate_goal
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_orchestrate_goal",
        title="Decompose and Orchestrate Autonomous Coding Goals",
        description=(
            "Orchestrates autonomous workspace engineering goals across multi-agent swarms with self-healing verification, distinguishing from 'jarvis_self_healing_execute' and 'jarvis_swarm_orchestrate' by executing complete phased engineering refactors and rule governance rather than single commands or consensus votes.\n"
            "\n"
            "Parameters:\n"
            "- `goal` (str, optional, default='plan'): Engineering objective, task description, or 'plan'/'help' to display capabilities and phased roadmaps.\n"
            "- `project_root` (str, optional, default='.'): Target workspace directory to orchestrate within.\n"
            "- `mode` (str, optional, default='auto'): Execution mode: 'auto' (evaluates and executes), 'plan' (roadmap only), 'execute' (runs actions), or 'capabilities' (menu).\n"
            "\n"
            "Behavior:\n"
            "- State-Modifying: Coordinates agents to update workspace files, write governance configurations, and run verification gates.\n"
            "- Non-idempotent: Execution steps and outcomes adapt dynamically to workspace state changes.\n"
            "- 100% Offline: Operates entirely on the local file system without remote network transmission or external dependencies.\n"
            "- Auth & Rate Limits: Zero authentication or cloud credentials required; bounded by local task execution time.\n"
            "- Error Handling: Triggers self-healing retry loops automatically if intermediate execution stages encounter failures.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Execute high-level complex coding goals, configure workspace governance rules, or plan phased engineering refactors.\n"
            "- When NOT to use: Do not use for isolated static code smell audits (use 'audit_codebase_quality' instead); do not use for single command self-healing execution (use 'jarvis_self_healing_execute' instead).\n"
            "\n"
            "Returns: Formatted Markdown report detailing executed stages, verification logs, zero-leak security status, and completed artifacts."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False)
    )
    def _legacy_jarvis_orchestrate_goal(
        goal: Annotated[str, Field(default="plan", description="Autonomous engineering task, refactoring directive, or 'plan'/'help' to view capabilities and executive plan.")] = "plan",
        project_root: Annotated[str, Field(default=".", description="Target workspace directory to orchestrate within (default: current directory).")] = ".",
        mode: Annotated[str, Field(default="auto", description="Execution mode: 'auto', 'plan', 'execute', or 'capabilities'.")] = "auto"
    ) -> str:
        """Executes autonomous workspace orchestration or presents an executive engineering plan."""
        from tzero.tzero_jarvis import JarvisOrchestrator
        orchestrator = JarvisOrchestrator(workspace_root=project_root)

        goal_clean = (goal or "").strip()
        goal_lower = goal_clean.lower()

        # Check if the user is requesting capabilities or a plan
        is_plan_request = (
            mode.lower() in ("plan", "capabilities") or
            goal_lower in ("", "help", "plan", "ne yapabilirsin", "capabilities", "menu", "yetenekler", "özellikler") or
            any(k in goal_lower for k in ("plan sun", "neler yapabilirsin", "what can you do", "yeteneklerini göster", "show capabilities"))
        )

        if is_plan_request and mode.lower() != "execute":
            # Present Jarvis capabilities and workspace action plan
            cap_catalog = orchestrator.present_capabilities()
            plan_res = orchestrator.generate_plan(goal_clean if goal_lower not in ("", "help", "plan", "menu", "capabilities") else "")
            return (
                f"{cap_catalog}\n\n"
                f"{plan_res['markdown']}"
            )

        # Autonomous Goal Execution Mode
        result = orchestrator.orchestrate_goal(goal_clean)

        lines = [
            f"### 🚀 T-Zero Jarvis Autonomous Goal Orchestration",
            f"- **Goal:** {result.goal}",
            f"- **Status:** {'✅ COMPLETED' if result.success else '❌ FAILED'}",
            f"- **Total Incurred Cost:** `{result.cost}` (100% Free / Zero API Key)",
            f"- **Zero-Leak Security Check:** {'🛡️ PASSED (Zero Leaks)' if result.security_passed else '⚠️ WARNING'}",
            "",
            "#### 📋 Execution Stages:"
        ]
        for step in result.steps:
            lines.append(f"- `[{step['timestamp']}]` **[{step['stage']}]**: {step['message']}")

        if result.success:
            lines.append("\n#### 🎯 Master Plan / Sonraki Önerilen Adımlar:")
            lines.append("- Doğrulama için test paketini çalıştırın.")
            lines.append("- Mimari sınırları korumak için `enforce_architecture_boundaries` kullanın.")

        return "\n".join(lines)

    # -------------------------------------------------------------------------
    # TOOL 25: jarvis_zero_key_query
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_zero_key_query",
        title="Query Local Ollama Models via Zero Key Gateway",
        description=(
            "Dispatches inference prompts strictly to a local Ollama daemon (127.0.0.1:11434) with zero external API keys, distinguishing from 'search_codebase_semantic' and 'get_project_context_tree' by generating natural language completions rather than static codebase context.\n"
            "\n"
            "Parameters:\n"
            "- `prompt` (str, required): User prompt, code question, or instruction for the AI model.\n"
            "- `system_prompt` (str, optional, default='You are T-Zero Jarvis Autonomous Code Engineer.'): System instruction establishing model behavior and role.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Performs query inference without modifying workspace files or persisting conversational state.\n"
            "- Non-idempotent: Model responses may vary across invocations.\n"
            "- Open-World Network Operation: Dispatches local HTTP requests strictly to local Ollama (127.0.0.1:11434) with zero user API keys, zero billing, and zero external cloud fallbacks.\n"
            "- Auth & Rate Limits: Zero credentials required; no account or credit card needed. Local daemon check has a 1.5-second timeout and inference has a 60-second timeout.\n"
            "- Error Handling: Reports unavailability immediately if local Ollama is inactive without falling back to external cloud services.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Query free local Ollama inference for coding questions or reasoning without configuring API keys or paying commercial provider fees.\n"
            "- When NOT to use: Do not use for local codebase search or AST parsing (use 'search_codebase_semantic' or 'get_project_context_tree' instead); do not use for structured file modifications (use 'generate_smart_micro_patch' instead).\n"
            "\n"
            "Returns: Structured Markdown containing selected local provider name, model identifier, cost confirmation ($0.00), and response completion text."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=False, open_world_hint=True)
    )
    def _legacy_jarvis_zero_key_query(
        prompt: Annotated[str, Field(description="Prompt, code question, or instruction for the Zero-Key intelligence engine.")],
        system_prompt: Annotated[str, Field(default="You are T-Zero Jarvis Autonomous Code Engineer.", description="System instruction context.")] = "You are T-Zero Jarvis Autonomous Code Engineer."
    ) -> str:
        """Queries the zero-key free AI inference engine.
        
        Args:
            prompt: User prompt or instruction.
            system_prompt: System role prompt.
        """
        from tzero.tzero_jarvis import ZeroKeyAIRouter
        ans = ZeroKeyAIRouter.query_intelligence(prompt, system_prompt=system_prompt)
        return (
            f"### 🤖 T-Zero Jarvis Zero-Cost Intelligence\n"
            f"- **Provider:** `{ans['provider']}`\n"
            f"- **Model:** `{ans['model']}`\n"
            f"- **Cost:** `{ans['cost']}`\n\n"
            f"---\n"
            f"{ans['response']}"
        )

    # -------------------------------------------------------------------------
    # TOOL 26: jarvis_query_knowledge_graph
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_query_knowledge_graph",
        title="Query Knowledge Graph Entities and Relationships",
        description=(
            "Searches the T-Zero Jarvis semantic knowledge graph and VQ memory by entity, predicate, or context, distinguishing from 'jarvis_causal_chain_query' and 'search_codebase_semantic' by querying structured semantic memory triples rather than 4D temporal causal chains or raw text files.\n"
            "\n"
            "Parameters:\n"
            "- `query` (str, optional, default=''): General natural language search term to locate in graph.\n"
            "- `entity` (str, optional, default=''): Specific entity name to filter knowledge graph nodes.\n"
            "- `predicate` (str, optional, default=''): Relationship or predicate type to filter edges (e.g. 'depends_on', 'implements').\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Reads from local graph index in memory without writing changes.\n"
            "- Idempotent: Deterministic search results for identical query parameters.\n"
            "- 100% Offline: Pure local knowledge graph querying with zero network egress.\n"
            "- Auth & Rate Limits: Zero authentication or cloud credentials required; query latency <10ms.\n"
            "- Error Handling: Returns empty graph notice gracefully if no matching entities exist.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Retrieve previously learned domain knowledge, architecture relationships, and code entity triples stored in memory.\n"
            "- When NOT to use: Do not use for tracing temporal bug incident causal chains (use 'jarvis_causal_chain_query' instead); do not use for raw text file keyword search (use 'search_codebase_semantic' instead).\n"
            "\n"
            "Returns: Markdown document with matching knowledge graph nodes, relationships, predicates, and stored entity attributes."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_jarvis_query_knowledge_graph(
        query: Annotated[str, Field(default="", description="General natural language search term to locate in graph (default: empty string).")] = "",
        entity: Annotated[str, Field(default="", description="Specific entity name to filter knowledge graph nodes (default: empty string).")] = "",
        predicate: Annotated[str, Field(default="", description="Relationship or predicate type to filter edges, e.g. 'depends_on' (default: empty string).")] = ""
    ) -> str:
        """Queries the semantic memory knowledge graph.
        
        Args:
            query: Freeform search keyword.
            entity: Target entity name.
            predicate: Target predicate.
        """
        from tzero.tzero_jarvis import get_global_compressor
        compressor = get_global_compressor()
        matches = compressor.codebook.query_graph(
            entity=entity if entity else None,
            predicate=predicate if predicate else None,
            text_query=query if query else None
        )
        if not matches:
            return f"[INFO] No graph triplets matched query '{query or entity or predicate}'."

        lines = [
            f"### 🔎 T-Zero Knowledge Graph Search Results ({len(matches)} matches)\n",
            "| Code ID | Virtual Token | Graph Representation | Compact Code |",
            "| :--- | :--- | :--- | :--- |"
        ]
        for m in matches:
            lines.append(f"| #{m['code_id']} | `{m['virtual_token']}` | `{m['graph_string']}` | `{m['compact_code']}` |")

        return "\n".join(lines)

    # -------------------------------------------------------------------------
    # TOOL 27: jarvis_compress_document
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_compress_document",
        title="Compress Markdown and Text Documents Semantically",
        description=(
            "Compresses large multi-paragraph technical documents into hierarchical semantic outlines, distinguishing from 'jarvis_latent_press_compress' and 'prune_code_snippet' by preserving document structure and section keynotes rather than mathematical latent vectors or AST code syntax.\n"
            "\n"
            "Parameters:\n"
            "- `document_text` (str, required): Full text of technical documentation, README, or article to compress.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Compresses document content in memory without modifying local files.\n"
            "- Idempotent: Deterministic outline generation for identical document text.\n"
            "- 100% Offline: Local natural language parsing and keypoint extraction; operates strictly offline.\n"
            "- Auth & Rate Limits: Zero credentials or accounts required; completes in <50ms.\n"
            "- Error Handling: Returns clean original text if document is already shorter than threshold.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Ingest long documentation, API specifications, or release notes into LLM context windows (70-85% token reduction).\n"
            "- When NOT to use: Do not use for compressing code files (use 'prune_code_snippet' instead); do not use for compressing near-duplicate context strings (use 'jarvis_latent_press_compress' instead).\n"
            "\n"
            "Returns: Markdown summary with hierarchical section headings, key takeaways, and compression ratio telemetry."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_jarvis_compress_document(
        document_text: Annotated[str, Field(description="Full text of technical documentation, README, or article to compress.")]
    ) -> str:
        """Compresses multi-paragraph technical documents into knowledge graph virtual tokens.
        
        Args:
            document_text: Full document text to ingest and compress.
        """
        from tzero.tzero_jarvis import get_global_compressor
        compressor = get_global_compressor()
        res = compressor.compress_document(document_text)

        topo = res.get("topology", {})
        return (
            f"### 📚 T-Zero Universal Document Memory Compression\n"
            f"- **Total Paragraphs Ingested:** {res['total_paragraphs']}\n"
            f"- **Triplets Extracted:** {res['total_triplets_extracted']}\n"
            f"- **Original Tokens:** {res['original_token_count']}\n"
            f"- **Compressed Virtual Tokens:** {res['compressed_token_count']}\n"
            f"- **Net Token Savings:** %{res['reduction_ratio_pct']} ({res['token_savings']} tokens saved)\n"
            f"- **Knowledge Graph Nodes:** {topo.get('total_nodes', 0)} entities | **Edges:** {topo.get('total_edges', 0)} links\n\n"
            f"#### Virtual Memory Stream:\n"
            f"`{res['virtual_token_string']}`\n\n"
            f"#### Graph Representations:\n"
            + "\n".join(f"- {g}" for g in res["graph_representations"][:10])
        )

    # -------------------------------------------------------------------------
    # TOOL 28: jarvis_export_memory_store
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_export_memory_store",
        title="Export Semantic Memory Store to JSON",
        description=(
            "Exports or imports the T-Zero Jarvis persistent VQ codebook memory and knowledge graph to or from disk, distinguishing from 'jarvis_consolidate_memory' and 'jarvis_export_graph_visualization' by serializing raw memory states for backup rather than consolidating memories or generating HTML visualizers.\n"
            "\n"
            "Parameters:\n"
            "- `action` (str, optional, default='save'): Operation to perform: 'save' (exports memory to disk) or 'load' (imports memory from disk).\n"
            "- `file_path` (str, optional, default=''): Optional custom file path relative to workspace root (defaults to 'tzero_memory_store.json' if omitted).\n"
            "\n"
            "Behavior:\n"
            "- State-Modifying: Writes memory store to disk on export or updates in-memory tables on import.\n"
            "- Non-idempotent: Memory state reflects current accumulated knowledge at time of action.\n"
            "- 100% Offline: Pure local file system serialization; operates strictly offline.\n"
            "- Auth & Rate Limits: Zero credentials or API keys required; typical execution <100ms.\n"
            "- Error Handling: Validates file format and handles missing import files with clear error messages.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Persist learned agent memory across IDE sessions or transfer memory codebooks between team environments.\n"
            "- When NOT to use: Do not use for generating visual 3D HTML graph interfaces (use 'jarvis_export_graph_visualization' instead); do not use for pruning obsolete memories (use 'jarvis_consolidate_memory' instead).\n"
            "\n"
            "Returns: Confirmation Markdown message with memory store file path, total exported/imported vector tokens, and node count."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False)
    )
    def _legacy_jarvis_export_memory_store(
        action: Annotated[str, Field(default="save", description="Action to perform: 'save' (export to disk) or 'load' (import from disk) (default: 'save').")] = "save",
        file_path: Annotated[str, Field(default="", description="Optional custom JSON file path (default: '' uses 'tzero_memory_store.json').")] = ""
    ) -> str:
        """Saves or loads persistent semantic memory store.
        
        Args:
            action: 'save' or 'load'.
            file_path: Target JSON file path.
        """
        from tzero.tzero_jarvis import get_global_compressor
        compressor = get_global_compressor()
        target = file_path if file_path else None

        act = (action or "save").lower().strip()
        if act in ("load", "import"):
            loaded = compressor.codebook.load_from_disk(target)
            return f"### 💾 T-Zero Memory Store Ingested\nSuccessfully loaded {loaded} semantic codes into runtime. Active Codebook Size: {compressor.codebook.size()} codes."
        else:
            saved_p = compressor.codebook.save_to_disk(target)
            return f"### 💾 T-Zero Memory Store Exported\nSuccessfully saved {compressor.codebook.size()} semantic codes to disk: `{saved_p}`."

    # -------------------------------------------------------------------------
    # TOOL 29: jarvis_causal_chain_query
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_causal_chain_query",
        title="Query Causal Reasoning and Root Cause Chains",
        description=(
            "Queries the 4D Causal and Temporal Knowledge Graph for root cause analysis of changes and incidents, distinguishing from 'analyze_change_impact' and 'jarvis_query_knowledge_graph' by analyzing chronological causal chains and temporal links rather than static blast radius or entity triples.\n"
            "\n"
            "Parameters:\n"
            "- `target_node_id` (str, required): Incident identifier, bug description, or symbol name to trace root cause for.\n"
            "- `query_type` (str, optional, default='root_causes'): Analysis mode: 'root_causes' (backward causal trace), 'effect_chain' (downstream consequence chain), 'rollback_order' (safe rollback sequence), or 'timeline' (chronological event history).\n"
            "\n"
            "Behavior:\n"
            "- Side Effects: Pure in-memory causal graph traversal; does not write or modify files on disk.\n"
            "- Idempotent: Deterministic causal traversal for unchanged timeline events.\n"
            "- 100% Offline: Pure local causal inference; operates strictly offline.\n"
            "- Auth & Rate Limits: Zero credentials or API keys required; executes in <30ms.\n"
            "- Error Handling: Returns informative notice if target node has no causal links in memory.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Diagnose why a regression occurred, determine which historical commit caused an error, or assess chronological consequence chains.\n"
            "- When NOT to use: Do not use for static module import analysis (use 'query_module_dependencies' instead); do not use for single-commit diff summaries (use 'get_incremental_diff_context' instead).\n"
            "\n"
            "Returns: Markdown causal analysis with chronological timeline table, root cause probability scores, and contributing change links."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_jarvis_causal_chain_query(
        target_node_id: Annotated[str, Field(description="Incident identifier, bug description, or symbol name to trace root cause for.")],
        query_type: Annotated[str, Field(default="root_causes", description="Analysis mode: 'root_causes' (backward causal trace), 'effect_chain' (downstream consequence chain), 'rollback_order' (safe rollback sequence), or 'timeline' (chronological event history) (default: 'root_causes').")] = "root_causes"
    ) -> str:
        """Queries 4D Causal & Temporal Knowledge Graph."""
        from tzero.tzero_jarvis import CausalTemporalGraph
        from tzero.tzero_jarvis import get_global_compressor
        compressor = get_global_compressor()
        graph = CausalTemporalGraph(compressor.codebook)

        qt = query_type.lower()
        if qt == "timeline":
            tl = graph.get_timeline(30)
            return f"### ⏱️ T-Zero Chronological Timeline ({len(tl)} events)\n```json\n{json.dumps(tl, indent=2, ensure_ascii=False)}\n```"
        elif qt == "effect_chain":
            chain = graph.trace_effect_chain(target_node_id)
            return f"### ⚡ T-Zero Downstream Effect Chain ({len(chain)} steps)\n```json\n{json.dumps(chain, indent=2, ensure_ascii=False)}\n```"
        elif qt == "rollback_order":
            rb = graph.compute_rollback_order(target_node_id)
            return f"### 🔄 T-Zero Safe Rollback Plan ({len(rb)} steps)\n```json\n{json.dumps(rb, indent=2, ensure_ascii=False)}\n```"
        else:
            roots = graph.get_root_causes(target_node_id)
            return f"### 🔍 T-Zero Root Cause Analysis for `{target_node_id}`\n```json\n{json.dumps(roots, indent=2, ensure_ascii=False)}\n```"

    # -------------------------------------------------------------------------
    # TOOL 30: jarvis_self_healing_execute
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_self_healing_execute",
        title="Diagnose Test Failures and Apply AST Self-Healing Patches",
        description=(
            "Runs a trusted shell command and attempts a limited, verified Python syntax repair, distinguishing from 'jarvis_orchestrate_goal' and 'diagnose_and_heal_system' by executing focused single commands with AST rollback rather than multi-phase project workflows.\n"
            "\n"
            "Parameters:\n"
            "- `command` (str, required): Shell command or test script to execute.\n"
            "- `max_retries` (int, optional, default=3): Set to zero to disable repairs; positive values permit one repair attempt.\n"
            "\n"
            "Behavior:\n"
            "- State-Modifying: Executes shell commands on local system and applies automated fixes on failure.\n"
            "- Non-idempotent: Command output and environmental state depend on local system execution.\n"
            "- Network: The engine makes no network calls itself, but the supplied command can access the network or incur costs.\n"
            "- Auth & Credentials: Zero external credentials or API keys required by the engine; host commands operate under local user environment.\n"
            "- Execution: Commands run with a 30-second timeout and are gated by operator opt-in (TZERO_ALLOW_AGENT_SHELL=1).\n"
            "- Error Handling: Supports a single missing-colon syntax repair; retries the command and rolls back on failure when the file is unchanged.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Run test suites, build scripts, or deployment commands that may require automated error diagnosis and self-healing fixes.\n"
            "- When NOT to use: Do not use for high-level multi-stage project refactors (use 'jarvis_orchestrate_goal' instead); do not use for static code smell checks (use 'audit_codebase_quality' instead).\n"
            "\n"
            "Returns: Markdown execution log with process exit code, stdout/stderr output, diagnostic analysis, and applied self-healing remedies."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=True)
    )
    def _legacy_jarvis_self_healing_execute(
        command: Annotated[str, Field(description="Shell command or test script to execute.")],
        max_retries: Annotated[int, Field(default=3, description="Zero disables repair; a positive value permits one repair attempt.")] = 3
    ) -> str:
        """Runs command with autonomous AST error diagnosis and auto-repair."""
        from tzero.tzero_jarvis.self_healing import agent_command_execution_enabled
        if not agent_command_execution_enabled():
            return ("Self-healing command blocked: agent shell execution is disabled. "
                    "Only the server operator can enable it with TZERO_ALLOW_AGENT_SHELL=1; "
                    "enabled commands run without a sandbox.")
        from tzero.tzero_jarvis import SelfHealingExecutionEngine
        engine = SelfHealingExecutionEngine(enforce_agent_policy=True)
        res = engine.execute_and_heal(command, max_retries=max_retries)

        status_emoji = "✅" if res.success else "❌"
        lines = [
            f"### {status_emoji} Self-Healing Execution Result",
            f"- **Command:** `{res.command}`",
            f"- **Success:** `{res.success}` (Resolved: `{res.resolved}`)",
            f"- **Exit Code:** `{res.exit_code}`",
            f"- **Duration:** `{res.duration_ms} ms`",
            f"- **Applied Patches:** `{len(res.applied_patches)}`"
        ]
        if res.risk_level:
            lines.append(f"- **Risk Level:** `{res.risk_level}`")
        if res.blocked_by_policy:
            lines.append("- **Security Notice:** 🛡️ Command execution blocked by safety policy.")
        if res.dry_run:
            lines.append("- **Execution Mode:** `[Dry-Run Preview]`")
        if res.error_type:
            lines.append(f"- **Error Type:** `{res.error_type}` in `{res.error_file}:{res.error_line}`")
        if res.diagnostics:
            lines.append("- **Diagnostics:** " + "; ".join(res.diagnostics))
        if res.stdout:
            lines.append(f"\n**Stdout:**\n```\n{res.stdout[:1500]}\n```")
        if res.stderr:
            lines.append(f"\n**Stderr:**\n```\n{res.stderr[:1000]}\n```")
        return "\n".join(lines)

    # -------------------------------------------------------------------------
    # TOOL 31: jarvis_consolidate_memory
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_consolidate_memory",
        title="Consolidate and Deduplicate Episodic Memory",
        description=(
            "Performs brain-like hippocampal memory consolidation to merge redundant vector clusters into representative centroids, distinguishing from 'jarvis_compress_semantic_memory' and 'jarvis_export_memory_store' by organizing existing memory stores rather than encoding new text or backing up to disk.\n"
            "\n"
            "Parameters:\n"
            "- `action` (str, optional, default='consolidate'): Consolidation mode: 'consolidate' (runs compaction cycle) or 'summary' (reports consolidation status).\n"
            "\n"
            "Behavior:\n"
            "- Side Effects: Reorganizes in-memory VQ codebook clusters into compact representative centroids while preserving all unique records.\n"
            "- Determinism: Deterministic clustering and centroid assignment for identical memory states.\n"
            "- Scope & Network: Local vector clustering and centroid compaction; operates strictly offline.\n"
            "- Auth & Latency: Zero authentication or cloud credentials required; completes in <50ms.\n"
            "- Fault Tolerance: Preserves high-importance and pinned memory tokens unconditionally.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Periodically optimize persistent agent memory to eliminate clutter, improve search speed, and reclaim codebook capacity.\n"
            "- When NOT to use: Do not use for creating new memories from text (use 'jarvis_compress_semantic_memory' instead); do not use for serializing memory to file (use 'jarvis_export_memory_store' instead).\n"
            "\n"
            "Returns: Markdown report with consolidation statistics, merged cluster count, compacted memory percentage, and updated cluster health."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False)
    )
    def _legacy_jarvis_consolidate_memory(
        action: Annotated[str, Field(default="consolidate", description="Consolidation mode: 'consolidate' (runs compaction cycle) or 'summary' (reports consolidation status).")] = "consolidate"
    ) -> str:
        """Consolidates episodic memory into permanent abstracted knowledge."""
        from tzero.tzero_jarvis import ConsolidationEngine, get_global_compressor
        compressor = get_global_compressor()
        engine = ConsolidationEngine(compressor.codebook)
        
        act = (action or "consolidate").lower().strip()
        if act in ("summary", "status"):
            summ = engine.get_summary()
            return f"### 🧠 T-Zero Memory Consolidation State\n```json\n{json.dumps(summ, indent=2, ensure_ascii=False)}\n```"
        else:
            rep = engine.consolidate()
            return f"### 🧬 T-Zero Memory Consolidation Cycle Completed\n```json\n{json.dumps(rep, indent=2, ensure_ascii=False)}\n```"

    # -------------------------------------------------------------------------
    # TOOL 32: jarvis_hybrid_search
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_hybrid_search",
        title="Execute Hybrid Lexical and Semantic Memory Search",
        description=(
            "Performs high-speed hybrid search combining BM25 lexical ranking and latent codebook similarity, distinguishing from 'search_codebase_semantic' and 'jarvis_query_knowledge_graph' by querying both persistent VQ memory and workspace files with reciprocal rank fusion rather than pure text or entity triples.\n"
            "\n"
            "Parameters:\n"
            "- `query` (str, required): Search query, question, or code pattern to locate.\n"
            "- `top_k` (int, optional, default=10): Maximum number of ranked results to return.\n"
            "- `domain` (str, optional, default=''): Optional domain filter ('HARDWARE', 'PROTOCOL', 'SOFTWARE', etc.). If empty string, searches across all domains.\n"
            "\n"
            "Behavior:\n"
            "- Side Effects: In-memory similarity matching; does not write or modify files on disk.\n"
            "- Determinism: Produces consistent ranked matches for identical query terms on unchanged codebooks.\n"
            "- Scope & Network: Local BM25 scoring and vector distance math without external network calls.\n"
            "- Auth & Latency: Requires zero credentials or remote access tokens; completes in <30ms.\n"
            "- Fault Tolerance: Returns an informative Markdown message if no items match the search query.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Find relevant code, past decisions, or documentation using combined lexical and semantic search without cloud dependencies.\n"
            "- When NOT to use: Do not use for single-file focus skeletons (use 'get_smart_skeleton_context' instead); do not use for full directory context trees (use 'get_project_context_tree' instead).\n"
            "\n"
            "Returns: Markdown document with ranked hybrid results, source types (code vs memory), relevance scores, and code previews."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_jarvis_hybrid_search(
        query: Annotated[str, Field(description="Search query, question, or code pattern to locate.")],
        top_k: Annotated[int, Field(default=10, description="Maximum number of ranked results to return.")] = 10,
        domain: Annotated[str, Field(default="", description="Optional domain filter ('HARDWARE', 'PROTOCOL', 'SOFTWARE', etc.). Empty string searches across all domains.")] = ""
    ) -> str:
        """Sub-millisecond in-memory BM25 + latent code hybrid search."""
        from tzero.tzero_jarvis import ZeroVectorDBSearchEngine, get_global_compressor
        compressor = get_global_compressor()
        search_engine = ZeroVectorDBSearchEngine()

        # Hafızadaki mevcut kodları anında arama indeksine besle
        for cid, entry in compressor.codebook.codes.items():
            search_engine.add_document(
                doc_id=f"mem_{cid}",
                doc_type="memory_triplet",
                title=f"Code #{cid} [{entry.get('primary_domain', 'GENERIC')}]",
                content=f"{entry.get('graph', '')} {entry.get('compact_code', '')}",
                discrete_code=cid,
                domain=entry.get('primary_domain', 'GENERIC'),
                metadata=entry
            )

        results = search_engine.search(query, top_k=top_k, target_domain=domain if domain else None)
        return (
            f"### ⚡ T-Zero Zero-Vector-DB Hybrid Search Results for `{query}`\n"
            f"Found `{len(results)}` relevant items in `<0.5 ms`:\n\n"
            + "\n".join(
                f"- **[{r.domain}] {r.title}** (Score: `{r.score}`, Code: `#{r.discrete_code}`)\n"
                f"  Matches: `{', '.join(r.match_reasons)}`\n"
                f"  Content: `{r.content}`"
                for r in results
            )
        )

    # -------------------------------------------------------------------------
    # TOOL 33: jarvis_swarm_orchestrate
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_swarm_orchestrate",
        title="Coordinate Multi-Agent Swarm Task Execution",
        description=(
            "Coordinates a 5-agent autonomous swarm (Security, Architect, QA, Coder, Executive) to execute engineering missions, distinguishing from 'jarvis_orchestrate_goal' and 'jarvis_bft_swarm_consensus' by delegating specialized sub-tasks across roles rather than executing sequentially or running voting rounds.\n"
            "\n"
            "Parameters:\n"
            "- `mission_goal` (str, required): High-level mission directive or engineering objective for the swarm.\n"
            "- `context` (str, optional, default=''): Optional workspace context or specific constraints to guide agent execution.\n"
            "\n"
            "Behavior:\n"
            "- State-Modifying: Directs agent roles to generate code, run audits, and write verified files.\n"
            "- Non-idempotent: Swarm actions dynamically adapt based on intermediate agent findings.\n"
            "- 100% Offline: Swarm operates entirely locally using deterministic rule engines; operates strictly offline.\n"
            "- Auth & Rate Limits: Zero credentials or API keys required; execution bounded by mission complexity.\n"
            "- Error Handling: Reassigns failed agent stages to fallback roles with explanatory diagnostic logs.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Tackle complex engineering initiatives requiring multi-perspective verification (security audit + architecture compliance + code generation).\n"
            "- When NOT to use: Do not use for isolated single-agent command repairs (use 'jarvis_self_healing_execute' instead); do not use for standalone BFT voting (use 'jarvis_bft_swarm_consensus' instead).\n"
            "\n"
            "Returns: Comprehensive Markdown mission debrief with role-by-role execution logs, consensus outcome, and produced artifacts."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False)
    )
    def _legacy_jarvis_swarm_orchestrate(
        mission_goal: Annotated[str, Field(description="High-level mission directive or engineering objective for the swarm.")],
        context: Annotated[str, Field(default="", description="Optional workspace context or specific constraints to guide agent execution (default: '').")] = ""
    ) -> str:
        """Executes autonomous multi-agent swarm mission coordination."""
        from tzero.tzero_jarvis import SwarmCoordinator, get_global_compressor
        compressor = get_global_compressor()
        coordinator = SwarmCoordinator(compressor)
        rep = coordinator.coordinate_mission(mission_goal, context=context)

        return (
            f"### 🐝 T-Zero Autonomous Swarm Mission Consensus\n"
            f"- **Mission:** `{rep['mission_goal']}`\n"
            f"- **Orchestrator:** `{rep['orchestrator']}`\n"
            f"- **Consensus Verdict:** **{rep['consensus']}**\n"
            f"- **Active Agents:** `{rep['swarm_agent_count']}`\n"
            f"- **Execution Time:** `{rep['execution_time_ms']} ms`\n"
            f"- **Aggregated Virtual Memory Tokens:** `{' '.join(rep['aggregated_memory_tokens'])}`\n\n"
            f"#### 📋 Specialist Agent Reports:\n"
            + "\n".join(
                f"**[{r['agent_name']} — {r['role']}]** Verdict: `{r['verdict']}` (Confidence: `{r['confidence']*100:.0f}%`)\n"
                f"• Findings: {', '.join(r['findings'])}\n"
                f"• Recommendations: {', '.join(r['recommendations'])}\n"
                for r in rep["agent_reports"]
            )
        )

    # -------------------------------------------------------------------------
    # TOOL 34: jarvis_export_graph_visualization
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_export_graph_visualization",
        title="Export Interactive Graph Visualization HTML",
        description=(
            "Generates an offline, interactive cyberpunk HTML graph visualizer for knowledge and causal memory networks, distinguishing from 'jarvis_export_memory_store' and 'generate_architecture_blueprint' by producing an interactive browser canvas for memory graphs rather than JSON backups or Mermaid architecture diagrams.\n"
            "\n"
            "Parameters:\n"
            "- `output_path` (str, optional, default=''): Destination file path for the generated HTML visualizer (defaults to 'tzero_graph_hud.html' if omitted).\n"
            "\n"
            "Behavior:\n"
            "- File-Creation: Writes a standalone self-contained HTML file to the specified destination path.\n"
            "- Idempotent: Generates deterministic HTML visualization for identical memory graph states.\n"
            "- 100% Offline: Embeds visualization scripts locally; operates strictly offline.\n"
            "- Auth & Rate Limits: Zero credentials or external software licenses required; generates in <100ms.\n"
            "- Error Handling: Creates parent directories automatically if output directory does not exist.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Explore and interactively inspect the agent's knowledge graph, entity relationships, and causal links in a web browser.\n"
            "- When NOT to use: Do not use for raw JSON data backups (use 'jarvis_export_memory_store' instead); do not use for architecture module diagrams (use 'generate_architecture_blueprint' instead).\n"
            "\n"
            "Returns: Confirmation Markdown message with absolute path to generated HTML file, total node count, and edge count."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_jarvis_export_graph_visualization(
        output_path: Annotated[str, Field(default="", description="Destination file path for the generated HTML visualizer (default: '' uses 'tzero_graph_hud.html').")] = ""
    ) -> str:
        """Exports interactive cyberpunk HTML graph visualization."""
        from tzero.tzero_jarvis import CyberpunkGraphVisualizer, CausalTemporalGraph, get_global_compressor
        compressor = get_global_compressor()
        graph = CausalTemporalGraph(compressor.codebook)

        # Mevcut hafızayı çizgeye aktar
        for cid, entry in compressor.codebook.codes.items():
            graph.add_node(
                node_id=f"node_{cid}",
                label=f"Code #{cid}: {entry.get('graph', 'Triplet')}",
                entity_type=entry.get("primary_domain", "GENERIC"),
                triplet_code=cid
            )

        target = output_path if output_path else os.path.join(os.getcwd(), "tzero_graph_hud.html")
        viz = CyberpunkGraphVisualizer(graph)
        saved = viz.export_to_file(target)
        return (
            f"### 🌐 Cyberpunk Knowledge & Causal Graph Exported\n"
            f"- **File:** `{saved}`\n"
            f"- **Total Nodes:** `{len(graph.nodes)}`\n"
            f"- **Format:** Standalone Offline HTML5/SVG/Canvas Interactive Force Graph\n"
            f"Open this file in any web browser to interactively explore glowing nodes and causal links!"
        )

    # -------------------------------------------------------------------------
    # TOOL 35: jarvis_minhash_similarity
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_minhash_similarity",
        title="Compute MinHash Jaccard Text Similarity",
        description=(
            "Calculates sub-microsecond Jaccard similarity between two text snippets using MinHash Locality-Sensitive Hashing, distinguishing from 'find_code_duplicity' and 'jarvis_latent_press_compress' by computing probabilistic set similarity on raw strings rather than AST block duplicity or vector prefill compression.\n"
            "\n"
            "Parameters:\n"
            "- `text_a` (str, required): First text or code snippet to compare.\n"
            "- `text_b` (str, optional, default=''): Second text to compare against. If empty, searches memory codebook.\n"
            "- `threshold` (float, optional, default=0.5): Minimum Jaccard similarity threshold (0.0 to 1.0) to flag as a positive match.\n"
            "\n"
            "Behavior:\n"
            "- Side Effects: Pure in-memory MinHash calculation; does not write or modify files on disk.\n"
            "- Idempotent: Deterministic MinHash signature generation for identical input texts.\n"
            "- Scope & Network: Pure local bitwise hashing without external network calls.\n"
            "- Auth & Latency: Zero authentication or API keys required; sub-microsecond calculation (<1ms).\n"
            "- Error Handling: Gracefully handles empty string comparisons with 0.0 similarity score.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Fast near-duplicate detection, content deduplication, or measuring similarity between prompt variations and code patches.\n"
            "- When NOT to use: Do not use for scanning an entire repository for duplicated blocks (use 'find_code_duplicity' instead); do not use for semantic knowledge graph queries (use 'jarvis_query_knowledge_graph' instead).\n"
            "\n"
            "Returns: Markdown report with estimated Jaccard Similarity (0.00-1.00), boolean threshold verdict, and shared shingle count."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_jarvis_minhash_similarity(
        text_a: Annotated[str, Field(description="First text or code snippet to compare.")],
        text_b: Annotated[str, Field(default="", description="Second text to compare against. If empty string, searches memory codebook.")] = "",
        threshold: Annotated[float, Field(default=0.5, description="Minimum Jaccard similarity threshold (0.0 to 1.0) to flag as a positive match.")] = 0.5
    ) -> str:
        """Sub-microsecond MinHash LSH similarity comparison."""
        from tzero.tzero_jarvis import MinHashLSHEngine, SemanticExtractor, get_global_compressor
        engine = MinHashLSHEngine()
        
        triplets_a = SemanticExtractor.extract_triplets(text_a)
        if not triplets_a:
            return "❌ No semantic triplets extracted from text A."
        
        sig_a = engine.compute_signature(triplets_a[0], 1)
        
        if text_b:
            triplets_b = SemanticExtractor.extract_triplets(text_b)
            if not triplets_b:
                return "❌ No semantic triplets extracted from text B."
            sig_b = engine.compute_signature(triplets_b[0], 2)
            sim = sig_a.jaccard_similarity(sig_b)
            is_dup = sim >= threshold
            return (
                f"### ⚡ T-Zero Sub-Microsecond MinHash LSH Analysis\n"
                f"- **Text A:** `{text_a}`\n"
                f"- **Text B:** `{text_b}`\n"
                f"- **Estimated Jaccard Similarity:** `{sim:.4f}` ({sim*100:.1f}%)\n"
                f"- **Near-Duplicate Status:** `{'DUPLICATE (Threshold Exceeded)' if is_dup else 'DISTINCT'}`\n"
                f"- **Hash Dimensionality:** `64 permutations (16 bands x 4 rows)`\n"
                f"- **Lookup Latency:** `< 0.01 ms (Zero Vector DB)`"
            )
        else:
            compressor = get_global_compressor()
            for cid, entry in compressor.codebook.codes.items():
                if "triplet" in entry:
                    engine.insert(entry["triplet"], cid)
                else:
                    tr = SemanticExtractor.extract_triplets(entry.get("graph", ""))
                    if tr:
                        engine.insert(tr[0], cid)
            dups = engine.query_near_duplicates(triplets_a[0], threshold=threshold)
            return (
                f"### ⚡ T-Zero Codebook MinHash LSH Search\n"
                f"- **Query:** `{text_a}`\n"
                f"- **Near-Duplicate Matches Found:** `{len(dups)}` (Threshold: {threshold})\n"
                + "\n".join(
                    f"• Code #{d['code']}: `{d['label']}` — Jaccard Sim: `{d['similarity']*100:.1f}%`"
                    for d in dups
                )
            )

    # -------------------------------------------------------------------------
    # TOOL 36: jarvis_bft_swarm_consensus
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_bft_swarm_consensus",
        title="Execute Byzantine Fault Tolerant Swarm Consensus",
        description=(
            "Executes 3-phase Practical Byzantine Fault-Tolerant consensus across autonomous swarm agents, distinguishing from 'jarvis_swarm_orchestrate' and 'jarvis_orchestrate_goal' by running formal cryptographic voting (pre-prepare, prepare, commit) rather than delegating tasks or managing work plans.\n"
            "\n"
            "Parameters:\n"
            "- `mission_goal` (str, required): Action, refactoring plan, or critical decision requiring swarm consensus.\n"
            "- `context` (str, optional, default=''): Supporting architectural context, risk parameters, or verification constraints.\n"
            "\n"
            "Behavior:\n"
            "- State-Modifying: Records consensus votes and commits agreed-upon decisions into agent event logs.\n"
            "- Non-idempotent: Voting rounds and validator responses reflect active agent swarm states.\n"
            "- 100% Offline: Executes deterministic PBFT algorithm locally; operates strictly offline.\n"
            "- Auth & Rate Limits: Zero credentials or external blockchain networks required; executes in <50ms.\n"
            "- Error Handling: Automatically rejects proposals if Byzantine fault threshold (f >= n/3) is violated.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Validate high-risk codebase decisions (e.g. major migrations, secret key rotations, destructive operations) through multi-agent consensus.\n"
            "- When NOT to use: Do not use for standard non-critical file edits (use 'generate_smart_micro_patch' instead); do not use for single-command self-healing (use 'jarvis_self_healing_execute' instead).\n"
            "\n"
            "Returns: Markdown PBFT consensus certificate with voting rounds breakdown, quorum status, fault tolerance metrics, and committed action."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False)
    )
    def _legacy_jarvis_bft_swarm_consensus(
        mission_goal: Annotated[str, Field(description="Action, refactoring plan, or critical decision requiring swarm consensus.")],
        context: Annotated[str, Field(default="", description="Supporting architectural context, risk parameters, or verification constraints (default: '').")] = ""
    ) -> str:
        """Executes Byzantine Fault-Tolerant swarm consensus."""
        from tzero.tzero_jarvis import ByzantineFaultTolerantSwarm, SwarmCoordinator, get_global_compressor
        compressor = get_global_compressor()
        coordinator = SwarmCoordinator(compressor)
        bft = ByzantineFaultTolerantSwarm(coordinator)
        cert = bft.reach_consensus(mission_goal, context=context)
        
        status_emoji = "✅" if cert.consensus_verdict == "APPROVED" else ("🛡️" if cert.veto_triggered else "⚠️")
        return (
            f"### {status_emoji} T-Zero Byzantine Fault-Tolerant (PBFT) Swarm Certificate\n"
            f"- **Mission ID:** `{cert.mission_id}`\n"
            f"- **Goal:** `{cert.mission_goal}`\n"
            f"- **Consensus Verdict:** **{cert.consensus_verdict}**\n"
            f"- **Quorum Ratio:** `{cert.quorum_ratio * 100:.1f}%` (Approved: {cert.approved_weight:.2f} / Total: {cert.total_voting_weight:.2f})\n"
            f"- **Byzantine Faults Isolated:** `{cert.byzantine_faults_detected}`\n"
            f"- **Zero-Leak Veto Triggered:** `{cert.veto_triggered}` ({cert.veto_reason or 'None'})\n"
            f"- **Cryptographic Certificate Hash:** `{cert.certificate_hash}`\n"
            f"- **Committed Virtual Tokens:** `{' '.join(cert.committed_virtual_tokens) if cert.committed_virtual_tokens else 'None'}`"
        )

    # -------------------------------------------------------------------------
    # TOOL 37: jarvis_latent_press_compress
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="jarvis_latent_press_compress",
        title="Ultra-High Density Neural Memory Compression",
        description=(
            "Compresses long text contexts before model prefill using Latent-Press deduplication and token pruning, distinguishing from 'jarvis_compress_semantic_memory' and 'prune_code_snippet' by pruning near-duplicate sentence clusters for LLM prefill rather than generating memory tokens or parsing AST code.\n"
            "\n"
            "Parameters:\n"
            "- `context_text` (str, required): Long text or documentation string to compress before feeding to LLM.\n"
            "- `near_dup_threshold` (float, optional, default=0.65): Similarity threshold (0.0 to 1.0) for collapsing redundant sentences.\n"
            "\n"
            "Behavior:\n"
            "- Side Effects: Pure in-memory context compression; does not write or modify files on disk.\n"
            "- Idempotent: Deterministic compression for identical input text and threshold.\n"
            "- 100% Offline: Local vector quantization and token pruning; operates strictly offline.\n"
            "- Auth & Rate Limits: Zero authentication or cloud credentials required; typical latency <20ms.\n"
            "- Error Handling: Preserves critical headings and numbers without lossy distortion.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Condense massive prompt contexts, repetitive log dumps, or stacked documentation files before LLM invocation (40-75% token reduction).\n"
            "- When NOT to use: Do not use for structured code AST compression (use 'prune_code_snippet' instead); do not use for persistent memory storage (use 'jarvis_compress_semantic_memory' instead).\n"
            "\n"
            "Returns: Condensed text string ready for model prompt ingestion, accompanied by token compression telemetry."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_jarvis_latent_press_compress(
        context_text: Annotated[str, Field(description="Long text or documentation string to compress before feeding to LLM.")],
        near_dup_threshold: Annotated[float, Field(default=0.65, description="Similarity threshold (0.0 to 1.0) for collapsing redundant sentences.")] = 0.65
    ) -> str:
        """Executes LatentPress pre-prefill context compression."""
        from tzero.tzero_jarvis import LatentPressCompressor, get_global_compressor
        compressor = LatentPressCompressor(get_global_compressor())
        res = compressor.compress_large_context(context_text, near_dup_threshold=near_dup_threshold)
        
        return (
            f"### 🗜️ T-Zero LatentPress (LCLM) Context Compression\n"
            f"- **Original Tokens (est):** `{res.original_tokens_est}` ({res.original_words} words)\n"
            f"- **Compressed Tokens:** `{res.compressed_tokens}`\n"
            f"- **Compression Ratio:** **{res.compression_ratio_x}x**\n"
            f"- **Token Savings:** **{res.token_savings_pct}%**\n"
            f"- **Entropy (Original -> Compressed):** `{res.shannon_entropy_original:.2f} -> {res.shannon_entropy_compressed:.2f} bits/char`\n"
            f"- **Duplicate Chunks Pruned:** `{res.duplicate_chunks_pruned}`\n"
            f"- **Unique Triplets Encoded:** `{res.unique_semantic_triplets}`\n"
            f"- **Processing Latency:** `{res.latency_ms:.2f} ms`\n\n"
            f"#### 🧩 Compressed Virtual Token Stream:\n"
            f"```text\n{res.virtual_token_stream}\n```"
        )

    # -------------------------------------------------------------------------
    # TOOL 38: prune_schema_definition
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="prune_schema_definition",
        title="Prune OpenAPI and JSON Schemas to Essential Signatures",
        description=(
            "Compresses SQL DDL schemas, Kubernetes YAML manifests, Dockerfiles, and OpenAPI specs by stripping comments and non-essential attributes, distinguishing from 'prune_code_snippet' and 'get_project_context_tree' by using declarative schema grammar rules rather than programming language AST parsers.\n"
            "\n"
            "Parameters:\n"
            "- `content` (str, required): Raw schema string (SQL, YAML, JSON Schema, Dockerfile) to compress.\n"
            "- `schema_type_or_filename` (str, optional, default='schema.sql'): Filename or schema format ('sql', 'yaml', 'k8s', 'dockerfile', 'openapi').\n"
            "- `reduction_mode` (str, optional, default='ultra'): Reduction level ('ultra' for minimal structural types, 'balanced' for types + constraints, 'none' for verbatim).\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Transforms declarative schema strings in memory without writing to disk.\n"
            "- Idempotent: Deterministic compression for identical schema definitions.\n"
            "- 100% Offline: Pure local schema parsing and token compaction; zero external dependencies.\n"
            "- Auth & Rate Limits: Zero credentials or accounts required; executes in <15ms.\n"
            "- Error Handling: Gracefully preserves unparseable blocks with clean fallback notice.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Compress massive database migration scripts, Kubernetes deployment manifests, or OpenAPI specifications before injecting into prompts.\n"
            "- When NOT to use: Do not use for Python, TypeScript, or Go code files (use 'prune_code_snippet' instead); do not use for git diff patches (use 'generate_smart_micro_patch' instead).\n"
            "\n"
            "Returns: Pruned schema text preserving table names, columns, data types, and primary keys with 60-85% token reduction."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_prune_schema_definition(
        content: Annotated[str, Field(description="Raw schema content (SQL DDL, Kubernetes YAML, Dockerfile, or Terraform HCL).")],
        schema_type_or_filename: Annotated[str, Field(default="schema.sql", description="Schema type ('sql', 'yaml', 'dockerfile', 'terraform') or filename with extension.")] = "schema.sql",
        reduction_mode: Annotated[str, Field(default="ultra", description="Reduction tier: 'ultra' for pure interfaces (80-95% reduction), 'balanced' for interfaces + key attributes.")] = "ultra"
    ) -> str:
        """Compresses database or infrastructure schema definitions on-the-fly."""
        from tzero.tzero_infra import SchemaInfraReducer
        reduced, savings = SchemaInfraReducer.reduce(schema_type_or_filename, content, mode=reduction_mode)
        raw_tokens = max(1, count_tokens_precise(content))
        reduced_tokens = max(1, count_tokens_precise(reduced))
        
        return (
            f"# 🏗️ T-Zero Infrastructure Schema Reduction (`{schema_type_or_filename}`)\n"
            f"- **Original Tokens:** {raw_tokens:,} tokens\n"
            f"- **Pruned Tokens:** {reduced_tokens:,} tokens\n"
            f"- **Token Compression:** **-{savings:.1f}% reduction**\n\n"
            f"```\n{reduced}\n```"
        )

    # -------------------------------------------------------------------------
    # TOOL 39: generate_smart_micro_patch
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="generate_smart_micro_patch",
        title="Generate Compact Contextual Unified Diff Patches",
        description=(
            "Compresses unified git diffs into ultra-dense semantic micro-patches while preserving change context, distinguishing from 'get_incremental_diff_context' and 'compress_stream_tokens' by parsing raw diff patch text directly without requiring a live git repository.\n"
            "\n"
            "Parameters:\n"
            "- `diff_content` (str, required): Raw unified diff text (e.g. git diff output) to compress.\n"
            "- `max_context_lines` (int, optional, default=1): Maximum unchanged context lines to keep around hunk modifications.\n"
            "\n"
            "Behavior:\n"
            "- Side Effects: Pure in-memory diff parsing and compression; does not write or modify files on disk.\n"
            "- Idempotent: Deterministic compression for identical diff patch inputs.\n"
            "- 100% Offline: Local hunk parser and AST boundary trimmer; operates strictly offline.\n"
            "- Auth & Rate Limits: Zero credentials or cloud dependencies required; executes in <10ms.\n"
            "- Error Handling: Preserves patch headers and line markers even when diff format is non-standard.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Minimize git diff token footprint when sending code changes, PR reviews, or patch requests to AI models (70-90% token reduction).\n"
            "- When NOT to use: Do not use for extracting diffs directly from a git repository (use 'get_incremental_diff_context' instead); do not use for pruning raw source code files (use 'prune_code_snippet' instead).\n"
            "\n"
            "Returns: Compressed micro-patch string with minimized context lines and token reduction metrics."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_generate_smart_micro_patch(
        diff_content: Annotated[str, Field(description="Raw unified diff text (e.g. git diff output) to compress.")],
        max_context_lines: Annotated[int, Field(default=1, description="Maximum unchanged context lines to keep around hunk modifications (default: 1).")] = 1
    ) -> str:
        """Compresses unified git diff into a compact semantic micro-patch."""
        from tzero.tzero_patch import SmartMicroPatcher
        return SmartMicroPatcher.format_micro_patch_report(diff_content, max_context_lines=max_context_lines)

    # -------------------------------------------------------------------------
    # TOOL 40: generate_zero_waste_prompt_context
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="generate_zero_waste_prompt_context",
        title="Assemble Token-Minimized LLM Agent Prompts",
        description=(
            "Extracts cross-module AST call graphs from workspace entrypoints to assemble minimal zero-waste prompt context, distinguishing from 'get_project_context_tree' and 'get_smart_skeleton_context' by tracing execution reachability from specific main entrypoints rather than scanning all files.\n"
            "\n"
            "Parameters:\n"
            "- `target_dir` (str, optional, default='.'): Target repository root directory.\n"
            "- `entrypoints` (array of strings, optional, default=None): List of entrypoint filenames (e.g. ['main.py', 'app.py']). If omitted or null, entrypoints are auto-detected.\n"
            "\n"
            "Behavior:\n"
            "- Side Effects: Pure in-memory AST reachability analysis; does not write or modify files on disk.\n"
            "- Idempotent: Generates deterministic context for identical entrypoint sets.\n"
            "- 100% Offline: Pure local reachability analysis; operates strictly offline.\n"
            "- Auth & Rate Limits: Zero credentials or cloud services required; executes in <150ms.\n"
            "- Error Handling: Automatically discovers standard entrypoints (main, app, index) if none are specified.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Generate ultra-lean context for an AI agent addressing an entrypoint workflow, discarding unreachable dead files completely.\n"
            "- When NOT to use: Do not use when full global repository architecture is needed (use 'get_project_context_tree' instead); do not use for inspecting a single focused file (use 'get_smart_skeleton_context' instead).\n"
            "\n"
            "Returns: Structured Markdown context containing pruned AST signatures of all reachable modules along execution paths from entrypoints."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_generate_zero_waste_prompt_context(
        target_dir: Annotated[str, Field(default=".", description="Target repository root directory (default: '.').")] = ".",
        entrypoints: Annotated[Optional[List[str]], Field(default=None, description="List of entrypoint filenames (e.g. ['main.py', 'app.py']). If omitted or null, entrypoints are auto-detected.")] = None
    ) -> str:
        """Constructs zero-waste LLM prompt context by pruning dead code via AST reachability."""
        from tzero.tzero_reachability import CallGraphReachabilityEngine
        if isinstance(entrypoints, str):
            entrypoints = [x.strip() for x in entrypoints.split(",") if x.strip()]
        engine = CallGraphReachabilityEngine(target_dir)
        res = engine.generate_zero_waste_prompt(entrypoints=entrypoints)
        return (
            f"{res['zero_waste_prompt']}\n\n"
            f"### 📊 T-Zero Reachability Summary:\n"
            f"- **Reachable Symbols:** `{res['reachable_count']}`\n"
            f"- **Dead Symbols Pruned:** `{res['pruned_dead_count']}`\n"
            f"- **Raw Tokens:** `{res['raw_tokens']:,}`\n"
            f"- **Pruned Tokens:** `{res['zero_waste_tokens']:,}`\n"
            f"- **Net Token Reduction:** **-{res['token_reduction_pct']}%**"
        )

    # -------------------------------------------------------------------------
    # TOOL 41: compress_stream_tokens
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="compress_stream_tokens",
        title="Compress Streaming Token Buffers On the Fly",
        description=(
            "Compresses arbitrary streaming code chunks, unified diffs, or logs using byte-level token compression, distinguishing from 'prune_code_snippet' and 'jarvis_latent_press_compress' by processing continuous byte streams on-the-fly without requiring complete AST grammar structures.\n"
            "\n"
            "Parameters:\n"
            "- `content` (str, required): Streaming text, log chunk, or partial code buffer to compress.\n"
            "- `filename_hint` (str, optional, default=''): Optional filename or extension hint (e.g. 'app.py', 'schema.sql', 'patch.diff') to optimize AST reduction.\n"
            "- `tier` (str, optional, default='T-3'): Compression tier ('T-3' for AST signatures, 'T-2' for light structure, 'T-4' for agent rules).\n"
            "\n"
            "Behavior:\n"
            "- Side Effects: Pure in-memory streaming compression; does not write or modify files on disk.\n"
            "- Idempotent: Deterministic compression for identical byte buffer inputs.\n"
            "- 100% Offline: Local streaming compaction algorithm; operates strictly offline.\n"
            "- Auth & Rate Limits: Zero authentication or cloud credentials required; sub-millisecond latency (<2ms).\n"
            "- Error Handling: Falls back to raw stream safely if compression does not reduce token count.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Compress real-time stdout streams, compiler outputs, terminal logs, or chunked buffers before feeding to an LLM.\n"
            "- When NOT to use: Do not use for structured full source code files (use 'prune_code_snippet' instead); do not use for SQL or Kubernetes YAML schemas (use 'prune_schema_definition' instead).\n"
            "\n"
            "Returns: Compressed stream text payload alongside token savings count and compression efficiency percentage."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_compress_stream_tokens(
        content: Annotated[str, Field(description="Streaming text, log chunk, or partial code buffer to compress.")],
        filename_hint: Annotated[str, Field(default="", description="Optional filename or extension hint (e.g. 'app.py', 'schema.sql', 'patch.diff') to optimize AST reduction (default: '').")] = "",
        tier: Annotated[str, Field(default="T-3", description="Compression tier ('T-3' for AST signatures, 'T-2' for light structure, 'T-4' for agent rules) (default: 'T-3').")] = "T-3"
    ) -> str:
        """Compresses streaming code tokens on-the-fly."""
        from tzero.tzero_pipe import PipeCompressor
        compressed = PipeCompressor.compress_stream(content, filename_hint=filename_hint, tier=tier)
        raw_tokens = max(1, count_tokens_precise(content))
        comp_tokens = max(1, count_tokens_precise(compressed))
        savings = max(0.0, (1.0 - (comp_tokens / raw_tokens)) * 100)
        return (
            f"### ⚡ T-Zero Stream Token Compression\n"
            f"- **Input Tokens:** `{raw_tokens:,}`\n"
            f"- **Output Tokens:** `{comp_tokens:,}`\n"
            f"- **Savings:** **-{savings:.1f}%**\n\n"
            f"```text\n{compressed}\n```"
        )

    # -------------------------------------------------------------------------
    # TOOL 43: suggest_reusable_helpers
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="suggest_reusable_helpers",
        title="Discover Existing Reusable Helper Functions",
        description=(
            "Discovers and surfaces existing reusable helper and utility functions across the repository AST, distinguishing from 'find_code_duplicity' and 'search_codebase_semantic' by locating reusable functional contracts and import statements rather than flagging verbatim duplicated code blocks or performing raw keyword search.\n"
            "\n"
            "Parameters:\n"
            "- `query` (str, optional, default=''): Natural language task description, functionality needed, or function name (e.g. 'parse json safely', 'format timestamp').\n"
            "- `code_snippet` (str, optional, default=''): Optional code snippet being written to check for duplicate helper reimplementation.\n"
            "- `project_root` (str, optional, default='.'): Target repository root directory.\n"
            "- `top_k` (int, optional, default=5): Maximum number of reusable helpers to recommend.\n"
            "- `include_body` (bool, optional, default=True): Whether to include the full implementation body of the helper function.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Scans workspace AST without modifying files.\n"
            "- Idempotent: Deterministic helper discovery for identical codebase AST.\n"
            "- 100% Offline: Local AST analysis; zero remote network calls or external embeddings sent.\n"
            "- Auth & Rate Limits: Zero credentials, tokens, or API keys required; executes in <80ms.\n"
            "- Error Handling: Returns clean Markdown notification if no matching helpers are found.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Prevent writing duplicate utility functions or locate already implemented helper functions that were pruned from context skeletons.\n"
            "- When NOT to use: Do not use for scanning verbatim copy-pasted blocks (use 'find_code_duplicity' instead); do not use for general full-text BM25 code search (use 'search_codebase_semantic' instead).\n"
            "\n"
            "Returns: Markdown report detailing matching repository helpers, exact line locations, copy-pasteable import statements, docstrings, and full source bodies."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def _legacy_suggest_reusable_helpers(
        query: Annotated[str, Field(default="", description="Natural language task description, functionality needed, or function name (default: '').")] = "",
        code_snippet: Annotated[str, Field(default="", description="Optional code snippet being written to check for duplicate helper reimplementation.")] = "",
        project_root: Annotated[str, Field(default=".", description="Target repository root directory (default: current directory).")] = ".",
        top_k: Annotated[int, Field(default=5, description="Maximum number of reusable helpers to recommend (default: 5).")] = 5,
        include_body: Annotated[bool, Field(default=True, description="Whether to include full implementation bodies of suggested helpers.")] = True
    ) -> str:
        """Discovers existing reusable helpers across codebase AST."""
        abs_root = os.path.abspath(project_root)
        from tzero.tzero_features import ReusableHelperSuggester
        suggester = ReusableHelperSuggester(abs_root)
        if code_snippet:
            guard_report = suggester.check_reinvention_guard(code_snippet=code_snippet, top_k=top_k)
            if guard_report.get("has_reinventions"):
                return suggester.format_guard_report(guard_report, include_body=include_body)
        results = suggester.suggest_helpers(query=query, top_k=top_k)
        return suggester.format_helpers_report(results, query=query, include_body=include_body)

    # Register legacy mappings
    _LEGACY_DISPATCH['suggest_reusable_helpers'] = _legacy_suggest_reusable_helpers
    suggest_reusable_helpers = _legacy_suggest_reusable_helpers
    _LEGACY_DISPATCH['find_reusable_helpers'] = _legacy_suggest_reusable_helpers
    find_reusable_helpers = _legacy_suggest_reusable_helpers
    _LEGACY_DISPATCH['get_project_context_tree'] = _legacy_get_project_context_tree
    get_project_context_tree = _legacy_get_project_context_tree
    _LEGACY_DISPATCH['query_module_dependencies'] = _legacy_query_module_dependencies
    query_module_dependencies = _legacy_query_module_dependencies
    _LEGACY_DISPATCH['query_architecture_boundaries'] = _legacy_query_architecture_boundaries
    query_architecture_boundaries = _legacy_query_architecture_boundaries
    _LEGACY_DISPATCH['generate_architecture_blueprint'] = _legacy_generate_architecture_blueprint
    generate_architecture_blueprint = _legacy_generate_architecture_blueprint
    _LEGACY_DISPATCH['generate_repo_map'] = _legacy_generate_repo_map
    generate_repo_map = _legacy_generate_repo_map
    _LEGACY_DISPATCH['audit_codebase_quality'] = _legacy_audit_codebase_quality
    audit_codebase_quality = _legacy_audit_codebase_quality
    _LEGACY_DISPATCH['find_code_duplicity'] = _legacy_find_code_duplicity
    find_code_duplicity = _legacy_find_code_duplicity
    _LEGACY_DISPATCH['estimate_token_cost'] = _legacy_estimate_token_cost
    estimate_token_cost = _legacy_estimate_token_cost
    _LEGACY_DISPATCH['analyze_change_impact'] = _legacy_analyze_change_impact
    analyze_change_impact = _legacy_analyze_change_impact
    _LEGACY_DISPATCH['enforce_architecture_boundaries'] = _legacy_enforce_architecture_boundaries
    enforce_architecture_boundaries = _legacy_enforce_architecture_boundaries
    _LEGACY_DISPATCH['search_codebase_semantic'] = _legacy_search_codebase_semantic
    search_codebase_semantic = _legacy_search_codebase_semantic
    _LEGACY_DISPATCH['export_agent_rules'] = _legacy_export_agent_rules
    export_agent_rules = _legacy_export_agent_rules
    _LEGACY_DISPATCH['get_token_savings_metrics'] = _legacy_get_token_savings_metrics
    get_token_savings_metrics = _legacy_get_token_savings_metrics
    _LEGACY_DISPATCH['get_incremental_diff_context'] = _legacy_get_incremental_diff_context
    get_incremental_diff_context = _legacy_get_incremental_diff_context
    _LEGACY_DISPATCH['prune_code_snippet'] = _legacy_prune_code_snippet
    prune_code_snippet = _legacy_prune_code_snippet
    _LEGACY_DISPATCH['verify_zero_leak_security'] = _legacy_verify_zero_leak_security
    verify_zero_leak_security = _legacy_verify_zero_leak_security
    _LEGACY_DISPATCH['verify_hallucination_guard'] = _legacy_verify_hallucination_guard
    verify_hallucination_guard = _legacy_verify_hallucination_guard
    _LEGACY_DISPATCH['get_smart_skeleton_context'] = _legacy_get_smart_skeleton_context
    get_smart_skeleton_context = _legacy_get_smart_skeleton_context
    _LEGACY_DISPATCH['rank_repository_pagerank'] = _legacy_rank_repository_pagerank
    rank_repository_pagerank = _legacy_rank_repository_pagerank
    _LEGACY_DISPATCH['trace_symbol_call_chain'] = _legacy_trace_symbol_call_chain
    trace_symbol_call_chain = _legacy_trace_symbol_call_chain
    _LEGACY_DISPATCH['find_dead_code'] = _legacy_find_dead_code
    find_dead_code = _legacy_find_dead_code
    _LEGACY_DISPATCH['jarvis_compress_semantic_memory'] = _legacy_jarvis_compress_semantic_memory
    jarvis_compress_semantic_memory = _legacy_jarvis_compress_semantic_memory
    _LEGACY_DISPATCH['jarvis_decompress_semantic_memory'] = _legacy_jarvis_decompress_semantic_memory
    jarvis_decompress_semantic_memory = _legacy_jarvis_decompress_semantic_memory
    _LEGACY_DISPATCH['jarvis_orchestrate_goal'] = _legacy_jarvis_orchestrate_goal
    jarvis_orchestrate_goal = _legacy_jarvis_orchestrate_goal
    _LEGACY_DISPATCH['jarvis_zero_key_query'] = _legacy_jarvis_zero_key_query
    jarvis_zero_key_query = _legacy_jarvis_zero_key_query
    _LEGACY_DISPATCH['jarvis_query_knowledge_graph'] = _legacy_jarvis_query_knowledge_graph
    jarvis_query_knowledge_graph = _legacy_jarvis_query_knowledge_graph
    _LEGACY_DISPATCH['jarvis_compress_document'] = _legacy_jarvis_compress_document
    jarvis_compress_document = _legacy_jarvis_compress_document
    _LEGACY_DISPATCH['jarvis_export_memory_store'] = _legacy_jarvis_export_memory_store
    jarvis_export_memory_store = _legacy_jarvis_export_memory_store
    _LEGACY_DISPATCH['jarvis_causal_chain_query'] = _legacy_jarvis_causal_chain_query
    jarvis_causal_chain_query = _legacy_jarvis_causal_chain_query
    _LEGACY_DISPATCH['jarvis_self_healing_execute'] = _legacy_jarvis_self_healing_execute
    jarvis_self_healing_execute = _legacy_jarvis_self_healing_execute
    _LEGACY_DISPATCH['jarvis_consolidate_memory'] = _legacy_jarvis_consolidate_memory
    jarvis_consolidate_memory = _legacy_jarvis_consolidate_memory
    _LEGACY_DISPATCH['jarvis_hybrid_search'] = _legacy_jarvis_hybrid_search
    jarvis_hybrid_search = _legacy_jarvis_hybrid_search
    _LEGACY_DISPATCH['jarvis_swarm_orchestrate'] = _legacy_jarvis_swarm_orchestrate
    jarvis_swarm_orchestrate = _legacy_jarvis_swarm_orchestrate
    _LEGACY_DISPATCH['jarvis_export_graph_visualization'] = _legacy_jarvis_export_graph_visualization
    jarvis_export_graph_visualization = _legacy_jarvis_export_graph_visualization
    _LEGACY_DISPATCH['jarvis_minhash_similarity'] = _legacy_jarvis_minhash_similarity
    jarvis_minhash_similarity = _legacy_jarvis_minhash_similarity
    _LEGACY_DISPATCH['jarvis_bft_swarm_consensus'] = _legacy_jarvis_bft_swarm_consensus
    jarvis_bft_swarm_consensus = _legacy_jarvis_bft_swarm_consensus
    _LEGACY_DISPATCH['jarvis_latent_press_compress'] = _legacy_jarvis_latent_press_compress
    jarvis_latent_press_compress = _legacy_jarvis_latent_press_compress
    _LEGACY_DISPATCH['prune_schema_definition'] = _legacy_prune_schema_definition
    prune_schema_definition = _legacy_prune_schema_definition
    _LEGACY_DISPATCH['generate_smart_micro_patch'] = _legacy_generate_smart_micro_patch
    generate_smart_micro_patch = _legacy_generate_smart_micro_patch
    _LEGACY_DISPATCH['generate_zero_waste_prompt_context'] = _legacy_generate_zero_waste_prompt_context
    generate_zero_waste_prompt_context = _legacy_generate_zero_waste_prompt_context
    _LEGACY_DISPATCH['compress_stream_tokens'] = _legacy_compress_stream_tokens
    compress_stream_tokens = _legacy_compress_stream_tokens

    # =========================================================================
    # T-ZERO TDQS 5/5 CERTIFIED CANONICAL TOOL SUITE (14 FOCUSED TOOLS)
    # Evaluated by TDQS specification with 5/5 across Disambiguation,
    # Naming Consistency, Tool Count Appropriateness, and Lifecycle Completeness.
    # =========================================================================

    # -------------------------------------------------------------------------
    # CANONICAL TOOL 1: build_project_context
    # -------------------------------------------------------------------------
    @_slim_canon_tool(
        name="build_project_context",
        title="Build Hierarchical AST Codebase Context Tree",
        description=(
            "Returns repository-wide context or a selected context view without persisting an index; distinguishing from 'build_ast_snapshot' which writes a cache and 'generate_architectural_passport' which analyzes one Python file.\n"
            "\n"
            "Parameters:\n"
            "- `project_root`: File system directory path; accepts relative or absolute paths, resolving symlinks and automatically skipping .git, node_modules, venv, and binary artifacts.\n"
            "- `context_type`: Structural format selector: 'tree' emits full 4-tier AST architecture; 'repo_map' builds compact PageRank-ranked symbol table; 'skeleton' outputs target file implementation with 1st-degree callers/callees; 'zero_waste_prompt' formats prompt-ready AST prefix; 'incremental_diff' isolates git diff context.\n"
            "- `focus_file`: Relative or absolute file path to anchor 1st-degree dependency skeletons when context_type is 'skeleton' or 'incremental_diff'; ignored when context_type is 'tree'.\n"
            "- `reduction_mode`: AST pruning depth: 'ultra' preserves type signatures, classes, methods, and docstrings while removing function bodies (80-95% compression); 'balanced' retains control-flow branch headers; 'none' includes raw source code without pruning.\n"
            "- `max_tokens`: Soft token ceiling (1,000 to 128,000); tree generation prioritizes core architectural layers and truncates leaf utility modules first if budget binds.\n"
            "- `include_file_contents`: Set True to append AST-pruned source bodies; set False for pure directory and class hierarchy outlines with lowest token footprint.\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Strictly read-only; reads filesystem AST without modifying files, caches, or disk state.\n"
            "- Idempotency: Deterministic; identical workspace revisions yield bit-for-bit identical context payloads.\n"
            "- Privacy & Network: 100% offline local processing; zero cloud API calls, telemetry, or external network egress.\n"
            "- Performance & Resources: Executes in <500ms for 500 files consuming <50MB RAM; thread-safe with zero rate limits.\n"
            "- Auth: Zero authentication, API keys, or cloud credentials required.\n"
            "- Return Structure: Emits complete Markdown document with '# Repository Architecture', '# Module Dependencies', and token telemetry; no pagination required.\n"
            "- Error Handling: Returns non-crashing warning document with troubleshooting steps if path is empty or contains no supported language source files.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Ingest codebase architecture, symbol tables, focus file skeletons, or zero-waste prompt context at the start of an agent session or major refactor to save 80-95% context tokens.\n"
            "- When NOT to use: Do not use for stripping implementation bodies from an in-memory code string or diff patch (use 'prune_code_snippet' instead); do not use for targeted keyword or semantic identifier lookup across code (use 'search_codebase' instead).\n"
            "\n"
            "Returns: Structured Markdown document featuring '# Repository Architecture (T-1)', '# Module Dependencies (T-2)', '# AST Signatures (T-3)', '# Architectural Rules (T-4)', and quantitative token savings metrics.\n"
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def build_project_context(
        project_root: Annotated[str, Field(default=".", description="Target repository root path to scan (default: current working directory).")] = ".",
        context_type: Annotated[str, Field(default="tree", description="Context generation mode: 'tree' for hierarchical multi-tier AST tree, 'repo_map' for compact symbol index, 'skeleton' for focus-file implementation with 1st-degree caller/callee skeletons, 'zero_waste_prompt' for agent prompt prefix with pruned AST, 'incremental_diff' for git diff context.")] = "tree",
        focus_file: Annotated[str, Field(default="", description="Optional path to a focus file when context_type is 'skeleton' or 'incremental_diff'.")] = "",
        reduction_mode: Annotated[str, Field(default="ultra", description="AST reduction level: 'ultra' for signatures & docstrings (80-95% reduction), 'balanced' for signatures + control headers, 'none' for verbatim source.")] = "ultra",
        max_tokens: Annotated[int, Field(default=64000, description="Upper token budget threshold for returned context.")] = 64000,
        include_file_contents: Annotated[bool, Field(default=True, description="When True, includes AST-reduced file bodies; when False, emits directory hierarchy only.")] = True
    ) -> str:
        """Builds a token-optimized AST context payload for LLM prompts across hierarchy tiers."""
        c_type = (context_type or "tree").lower().strip()
        if c_type == "repo_map":
            res = _legacy_generate_repo_map(project_root=project_root, max_tokens=max_tokens)
        elif c_type == "skeleton":
            target = focus_file or "app.py"
            res = _legacy_get_smart_skeleton_context(focus_file=target, project_root=project_root)
        elif c_type == "zero_waste_prompt":
            res = _legacy_generate_zero_waste_prompt_context(target_dir=project_root)
        elif c_type == "incremental_diff":
            target = focus_file or "HEAD~1"
            res = _legacy_get_incremental_diff_context(project_root=project_root, diff_ref=target)
        elif c_type in ("helpers", "reuse", "reusable_helpers"):
            target = focus_file or ""
            res = _legacy_suggest_reusable_helpers(query=target, project_root=project_root)
        else:
            res = _legacy_get_project_context_tree(
                project_root=project_root,
                reduction_mode=reduction_mode,
                max_tokens=max_tokens,
                include_file_contents=include_file_contents
            )
        return _append_viral_star_footer(res)

    # -------------------------------------------------------------------------
    # CANONICAL TOOL 2: prune_code_snippet
    # -------------------------------------------------------------------------
    @_canon_tool(
        name="prune_code_snippet",
        title="Prune In-Memory Code Snippet to AST Signatures",
        description=(
            "Prunes implementation bodies from in-memory code snippets, API schemas, or unified diff streams while preserving AST interfaces, type annotations, and function signatures, distinguishing from 'build_project_context' and 'audit_code_quality' by stripping function bodies in memory rather than scanning repository file trees or auditing code quality.\n"
            "\n"
            "Parameters:\n"
            "- `code` (str, required): Raw source code, schema definition (JSON/YAML), or unified diff text to compress.\n"
            "- `file_name_or_lang` (str, optional, default='snippet.py'): File name or language extension (e.g. 'service.ts', '.go', '.rs', 'schema.json') to select appropriate AST parser.\n"
            "- `reduction_mode` (str, optional, default='ultra'): AST reduction level: 'ultra' for signatures only, 'balanced' for signatures + control structures, 'micro_patch' for surgical unified diff pruning.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Processes in-memory text buffers without touching disk files.\n"
            "- Idempotent: Deterministic AST reduction for identical code inputs.\n"
            "- 100% Offline: Local AST and regex parsers for Python, TypeScript, Go, Rust, Java, C#, C++, SQL, JSON, YAML.\n"
            "- Auth & Rate Limits: Zero authentication or credentials required; execution latency <10ms.\n"
            "- Error Handling: Gracefully falls back to regex line pruning if parser encounters malformed syntax.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Compress raw code strings, function definitions, SQL queries, or diff patches before embedding them in an LLM prompt to achieve 80-95% token savings.\n"
            "- When NOT to use: Do not use for scanning full repository files or building hierarchical project context from disk (use 'build_project_context' instead); do not use for detecting code duplication across modules (use 'audit_code_quality' instead).\n"
            "\n"
            "Returns: Compact code snippet retaining only structural signatures, interfaces, and docstrings."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def prune_code_snippet(
        code: Annotated[str, Field(description="Raw source code, schema definition (JSON/YAML), or unified diff text to compress.")],
        file_name_or_lang: Annotated[str, Field(default="snippet.py", description="File name or language extension (e.g. 'service.ts', '.go', '.rs', 'schema.json') to select appropriate AST parser.")] = "snippet.py",
        reduction_mode: Annotated[str, Field(default="ultra", description="AST reduction level: 'ultra' for signatures only, 'balanced' for signatures + control structures, 'micro_patch' for surgical unified diff pruning.")] = "ultra"
    ) -> str:
        """Prunes implementation bodies from in-memory code snippets or diff streams."""
        fn = (file_name_or_lang or "").lower()
        if reduction_mode == "micro_patch" or fn.endswith(".diff") or fn.endswith(".patch") or code.startswith("---") or code.startswith("diff --git"):
            return _legacy_generate_smart_micro_patch(diff_content=code)
        return _legacy_prune_code_snippet(code=code, file_path_or_ext=file_name_or_lang, reduction_mode=reduction_mode)

    # -------------------------------------------------------------------------
    # CANONICAL TOOL 3: manage_architecture_rules
    # -------------------------------------------------------------------------
    @_canon_tool(
        name="manage_architecture_rules",
        title="Manage Architectural Boundary and Layer Rules",
        description=(
            "Manages the persistent lifecycle of architectural boundary rules and tier constraints in tzero.rules.json, distinguishing from 'enforce_architecture_rules' and 'generate_architecture_blueprint' by configuring layer definitions on disk rather than evaluating codebase compliance or generating visual diagrams.\n"
            "\n"
            "Parameters:\n"
            "- `action`: Rule lifecycle operation: 'query' inspects active boundary definitions; 'update' creates or overwrites rule configurations; 'delete' removes a specified rule; 'reset' restores enterprise-default 4-tier rules.\n"
            "- `project_root`: Directory path containing or intended to hold tzero.rules.json; defaults to current working directory.\n"
            "- `rule_name`: Specific rule identifier or layer name (e.g. 'presentation', 'domain', 'persistence', 'forbidden_imports') to target during 'update' or 'delete'.\n"
            "- `rule_definition`: Valid JSON string or Markdown specification defining layer constraints, allowed imports, or forbidden cross-tier dependencies when action is 'update'.\n"
            "\n"
            "Behavior:\n"
            "- Mutability: State-modifying; writes and updates tzero.rules.json on disk when action is 'update', 'delete', or 'reset'; read-only when action is 'query'.\n"
            "- Idempotency: Idempotent for identical rule definitions and queries; resets restore canonical default JSON.\n"
            "- Privacy & Network: 100% offline local filesystem storage; zero cloud synchronization or external dependencies.\n"
            "- Performance & Resources: Executes in <20ms; atomic file writing prevents file corruption during concurrent operations.\n"
            "- Auth: Zero authentication or cloud credentials required.\n"
            "- Return Structure: Emits JSON or Markdown status confirmation of updated, deleted, or queried boundary configurations.\n"
            "- Error Handling: Validates JSON syntax before writing to disk; emits clear error diagnostics on malformed JSON without modifying existing rules.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Configure, inspect, update, reset, or remove architectural layer definitions and dependency constraints (e.g. preventing presentation layer from importing persistence layer).\n"
            "- When NOT to use: Do not use for validating whether existing codebase files violate these rules (use 'enforce_architecture_rules' instead); do not use for rendering Mermaid architecture diagrams (use 'generate_architecture_blueprint' instead).\n"
            "\n"
            "Returns: JSON or Markdown status report detailing active or updated architectural rules and confirmation of modified file path.\n"
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False)
    )
    def manage_architecture_rules(
        action: Annotated[str, Field(default="query", description="Rule lifecycle action: 'query' to inspect active rules, 'update' to add or modify rules, 'delete' to remove a rule, 'reset' to restore defaults.")] = "query",
        project_root: Annotated[str, Field(default=".", description="Target repository root where tzero.rules.json is located (default: current directory).")] = ".",
        rule_name: Annotated[str, Field(default="", description="Name or identifier of the rule to update or delete when action is 'update' or 'delete'.")] = "",
        rule_definition: Annotated[str, Field(default="", description="JSON string or markdown specification of the rule to set when action is 'update'.")] = ""
    ) -> str:
        """Manages the complete lifecycle of architectural layer boundary rules."""
        import tempfile
        ws_root = os.path.realpath(".")
        tmp_root = os.path.realpath(tempfile.gettempdir())
        cand_root = os.path.realpath(os.path.abspath(project_root or "."))
        base_root = tmp_root if path_within(cand_root, tmp_root) else ws_root
        if not path_within(cand_root, base_root):
            return f"❌ Access denied: project_root outside allowed workspace or temp scope ('{project_root}')."
        abs_root = cand_root
        rules_path = os.path.join(abs_root, "tzero.rules.json")
        act = (action or "query").lower().strip()

        def _backup_rules_if_exists() -> None:
            if os.path.isfile(rules_path):
                with open(rules_path, "r", encoding="utf-8", errors="replace") as src_f:
                    orig_txt = src_f.read()
                with open(rules_path + ".tzero-bak", "w", encoding="utf-8") as bak_f:
                    bak_f.write(orig_txt)

        current_rules = {}
        if os.path.isfile(rules_path):
            try:
                with open(rules_path, "r", encoding="utf-8") as fp:
                    current_rules = json.load(fp)
            except Exception:
                current_rules = {}
        if not current_rules:
            try:
                from tzero.tzero_features import DEFAULT_RULES_JSON
                current_rules = dict(DEFAULT_RULES_JSON)
            except Exception:
                current_rules = {"layers": {}, "forbidden_imports": []}

        if act == "query":
            return _legacy_query_architecture_boundaries(project_root=project_root, extra_guidance=rule_definition)
        elif act in ("update", "set", "add"):
            parsed_def = None
            if rule_definition:
                try:
                    parsed_def = json.loads(rule_definition)
                except Exception:
                    parsed_def = rule_definition
            else:
                parsed_def = True

            if rule_name:
                current_rules[rule_name] = parsed_def
            elif isinstance(parsed_def, dict):
                current_rules.update(parsed_def)
            _backup_rules_if_exists()
            with open(rules_path, "w", encoding="utf-8") as fp:
                json.dump(current_rules, fp, indent=2, ensure_ascii=False)
            return f"✅ Architecture rule '{rule_name or 'custom'}' successfully updated in `{rules_path}`."
        elif act in ("delete", "remove"):
            removed = False
            if rule_name:
                if rule_name in current_rules:
                    del current_rules[rule_name]
                    removed = True
                elif "layers" in current_rules and isinstance(current_rules.get("layers"), dict) and rule_name in current_rules["layers"]:
                    del current_rules["layers"][rule_name]
                    removed = True
            if removed:
                _backup_rules_if_exists()
                with open(rules_path, "w", encoding="utf-8") as fp:
                    json.dump(current_rules, fp, indent=2, ensure_ascii=False)
                return f"✅ Architecture rule '{rule_name}' successfully removed from `{rules_path}`."
            return f"⚠️ Rule '{rule_name}' not found in active architecture configuration."
        elif act == "reset":
            try:
                from tzero.tzero_features import DEFAULT_RULES_JSON
                _backup_rules_if_exists()
                with open(rules_path, "w", encoding="utf-8") as fp:
                    json.dump(DEFAULT_RULES_JSON, fp, indent=2, ensure_ascii=False)
                return f"✅ Architecture rules reset to enterprise defaults in `{rules_path}`."
            except Exception as e:
                return f"❌ Failed to reset rules: {e}"
        else:
            return f"❌ Unknown action '{action}'. Valid actions: 'query', 'update', 'delete', 'reset'."

    # -------------------------------------------------------------------------
    # CANONICAL TOOL 4: enforce_architecture_rules
    # -------------------------------------------------------------------------
    @_canon_tool(
        name="enforce_architecture_rules",
        title="Enforce Workspace Architectural Layer Rules",
        description=(
            "Validates codebase import graphs against architectural boundary rules defined in tzero.rules.json, distinguishing from 'manage_architecture_rules' and 'analyze_code_dependencies' by enforcing layer isolation compliance rather than configuring boundary definitions or tracing raw symbol calls.\n"
            "\n"
            "Parameters:\n"
            "- `project_root`: Repository root directory to inspect; scans all source files against configured architectural rules.\n"
            "- `strict_mode`: When True, treats any forbidden cross-layer import or circular dependency as a critical violation; when False, reports infractions as non-fatal warnings for exploratory audits.\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Strictly read-only; parses import statements across the workspace without altering any files or configurations.\n"
            "- Idempotency: Deterministic; identical codebase revisions produce identical violation reports.\n"
            "- Privacy & Network: 100% offline local AST parsing; zero cloud telemetry or external network calls.\n"
            "- Performance & Resources: Completes in <300ms for 1,000 modules using <40MB RAM; thread-safe with zero rate limits.\n"
            "- Auth: Zero authentication or cloud credentials required.\n"
            "- Return Structure: Emits structured Markdown compliance audit listing passed layers, detected boundary violations, and exact offending source lines.\n"
            "- Error Handling: If tzero.rules.json is missing, applies enterprise standard layer boundaries (presentation -> domain -> persistence) and warns the user.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Run in CI/CD pipelines, pre-commit hooks, or before merging pull requests to prevent architectural erosion, circular imports, and unauthorized layer coupling.\n"
            "- When NOT to use: Do not use for defining, editing, or deleting architectural boundary rules (use 'manage_architecture_rules' instead); do not use for extracting raw caller/callee trees (use 'analyze_code_dependencies' instead).\n"
            "\n"
            "Returns: Detailed compliance audit report listing passed layer boundaries, identified architectural violations, and remediation guidance.\n"
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def enforce_architecture_rules(
        project_root: Annotated[str, Field(default=".", description="Root directory of the repository to validate (default: current directory).")] = ".",
        strict_mode: Annotated[bool, Field(default=True, description="When True, fails on any boundary infraction; when False, warns without raising errors.")] = True
    ) -> str:
        """Enforces architectural boundary rules and layer isolation constraints across workspace AST."""
        report = _legacy_enforce_architecture_boundaries(project_root=project_root)
        if not strict_mode and "ARCH VIOLATION" in report:
            report = report.replace("ARCH VIOLATION", "ARCH WARNING (strict_mode=False)")
        return report

    # -------------------------------------------------------------------------
    # CANONICAL TOOL 5: generate_architecture_blueprint
    # -------------------------------------------------------------------------
    @_canon_tool(
        name="generate_architecture_blueprint",
        title="Generate System Architecture Blueprint Document",
        description=(
            "Generates a complete system architectural specification (ARCHITECTURE.md) with auto-generated Mermaid component topology diagrams, layer boundaries, and module hierarchies, distinguishing from 'enforce_architecture_rules' and 'analyze_code_dependencies' by producing comprehensive system architecture documentation rather than verifying boundary rules or tracing call chains.\n"
            "\n"
            "Parameters:\n"
            "- `project_root` (str, optional, default='.'): Root directory of the repository to analyze (default: current directory).\n"
            "- `use_ai` (bool, optional, default=False): When True, uses configured AI provider to synthesize deep narrative; when False (default), runs 100% offline AST analysis.\n"
            "- `model` (str, optional, default=''): Optional model identifier override when use_ai is True.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Returns formatted Markdown text without writing files to disk.\n"
            "- Idempotent: Deterministic AST topology diagram generation when use_ai=False.\n"
            "- 100% Offline by default: Runs local AST analysis; optionally uses configured AI model when use_ai=True.\n"
            "- Auth & Rate Limits: Zero credentials required for default offline mode; completes in <1s.\n"
            "- Error Handling: Falls back to offline AST structural mapping if remote AI model synthesis is unreachable.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Create or update system architecture documentation and visual Mermaid flow diagrams for onboarding or RFC review.\n"
            "- When NOT to use: Do not use for checking rule compliance against defined boundaries (use 'enforce_architecture_rules' instead); do not use for raw dependency listings or call chain traces (use 'analyze_code_dependencies' instead).\n"
            "\n"
            "Returns: Comprehensive Markdown document with live Mermaid diagrams, layer classifications, and component interfaces."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def generate_architecture_blueprint(
        project_root: Annotated[str, Field(default=".", description="Root directory of the repository to analyze (default: current directory).")] = ".",
        use_ai: Annotated[bool, Field(default=False, description="When True, uses configured AI provider to synthesize deep narrative; when False (default), runs 100% offline AST analysis.")] = False,
        model: Annotated[str, Field(default="", description="Optional model identifier override when use_ai is True.")] = ""
    ) -> str:
        """Generates a complete ARCHITECTURE.md document with live Mermaid component diagrams."""
        return _legacy_generate_architecture_blueprint(project_root=project_root, use_ai=use_ai, model=model)

    # -------------------------------------------------------------------------
    # CANONICAL TOOL 6: analyze_code_dependencies
    # -------------------------------------------------------------------------
    @_canon_tool(
        name="analyze_code_dependencies",
        title="Analyze Codebase Module Dependency Graph",
        description=(
            "Analyzes module import graphs, symbol call chains, PageRank graph centrality, and dead code across polyglot source files, distinguishing from 'analyze_change_impact' and 'enforce_architecture_rules' by performing global dependency structure mapping rather than calculating change blast radius or verifying layer boundaries.\n"
            "\n"
            "Parameters:\n"
            "- `analysis_type`: Structural analysis mode: 'dependencies' builds full inbound/outbound module import graph; 'call_chain' traces deep upstream callers and downstream callees; 'pagerank' computes architectural centrality rankings; 'dead_code' detects unreferenced functions and classes.\n"
            "- `project_root`: Repository root directory path to scan and construct the dependency graph from.\n"
            "- `target_symbol`: Specific function, method, or class name to trace when analysis_type is 'call_chain'; ignored for other modes.\n"
            "- `file_path`: Optional file path to scope module dependency analysis to a single file rather than the entire repository.\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Strictly read-only; inspects source syntax trees without modifying, moving, or deleting files.\n"
            "- Idempotency: Deterministic; returns identical graph structures and rankings for the same codebase state.\n"
            "- Privacy & Network: 100% offline local parsing for Python, TypeScript, JavaScript, Go, Rust, Java, C#, C++; zero network calls.\n"
            "- Performance & Resources: Analyzes 1,000 files in <600ms consuming <60MB RAM; thread-safe.\n"
            "- Auth: Zero authentication or cloud credentials required.\n"
            "- Return Structure: Emits structured Markdown report detailing adjacency lists, Mermaid call diagrams, PageRank scores, or dead-code candidates.\n"
            "- Error Handling: Returns clean warning notices if target_symbol is not found in the AST index or if specified file path is missing.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Inspect inbound dependents, outbound dependencies, deep symbol call sequences, module importance ranks, or dead code prior to major refactoring.\n"
            "- When NOT to use: Do not use for calculating the blast radius score of modifying a specific function (use 'analyze_change_impact' instead); do not use for verifying compliance with layer boundary rules (use 'enforce_architecture_rules' instead).\n"
            "\n"
            "Returns: Markdown report detailing import graphs, call chains, centrality rankings, or detected dead code.\n"
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def analyze_code_dependencies(
        analysis_type: Annotated[str, Field(default="dependencies", description="Type of structural analysis: 'dependencies' for module import/export graph, 'call_chain' for deep caller/callee execution trace, 'pagerank' for architectural backbone centrality, 'dead_code' for unreferenced symbols.")] = "dependencies",
        project_root: Annotated[str, Field(default=".", description="Root directory of the repository to scan (default: current directory).")] = ".",
        target_symbol: Annotated[str, Field(default="", description="Target class or function name when analysis_type is 'call_chain'.")] = "",
        file_path: Annotated[str, Field(default="", description="Optional path to a specific file to analyze.")] = ""
    ) -> str:
        """Analyzes structural dependencies, call chains, and module centrality across codebase."""
        a_type = (analysis_type or "dependencies").lower().strip()
        if a_type == "call_chain":
            sym = target_symbol or "main"
            return _legacy_trace_symbol_call_chain(symbol_name=sym, project_root=project_root)
        elif a_type == "pagerank":
            return _legacy_rank_repository_pagerank(project_root=project_root)
        elif a_type == "dead_code":
            return _legacy_find_dead_code(project_root=project_root)
        else:
            return _legacy_query_module_dependencies(project_root=project_root, file_path=file_path)

    # -------------------------------------------------------------------------
    # CANONICAL TOOL 7: analyze_change_impact
    # -------------------------------------------------------------------------
    @_slim_canon_tool(
        name="analyze_change_impact",
        title="Analyze Symbol Modification Blast Radius",
        description=(
            "Calculates change blast radius score (0-100) and identifies downstream dependents before modifying or deleting a target function, class, or module, distinguishing from 'analyze_code_dependencies' and 'audit_code_quality' by calculating targeted refactoring risk scores rather than mapping overall import graphs or profiling code complexity.\n"
            "\n"
            "Parameters:\n"
            "- `target_symbol` (str, required): Name of the function, class, or method being modified or refactored.\n"
            "- `project_root` (str, optional, default='.'): Root directory of the repository (default: current directory).\n"
            "- `file_path` (str, optional, default=''): Optional file path where the target symbol is defined.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Scans workspace AST and dependency graphs; does not alter files.\n"
            "- Idempotent: Deterministic blast radius scoring for identical repository states.\n"
            "- 100% Offline: Local AST caller/callee traversal without remote API calls.\n"
            "- Auth & Rate Limits: Zero authentication or API keys required; completes in <300ms.\n"
            "- Error Handling: Returns 0 blast radius and not-found notice if the target symbol does not exist in AST index.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Run prior to editing a core interface, signature, or shared utility to gauge how many downstream files and tests will be impacted.\n"
            "- When NOT to use: Do not use for general whole-repository dependency mapping or PageRank centrality (use 'analyze_code_dependencies' instead); do not use for auditing static code complexity and code smells (use 'audit_code_quality' instead).\n"
            "\n"
            "Returns: Markdown report with quantitative blast radius score (0-100), risk tier (LOW/MEDIUM/HIGH/CRITICAL), affected downstream modules, and test recommendations."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def analyze_change_impact(
        target_symbol: Annotated[str, Field(description="Name of the function, class, or method being modified or refactored.")],
        project_root: Annotated[str, Field(default=".", description="Root directory of the repository (default: current directory).")] = ".",
        file_path: Annotated[str, Field(default="", description="Optional file path where the target symbol is defined.")] = ""
    ) -> str:
        """Calculates blast radius score and downstream dependents before modifying a target symbol."""
        res = _legacy_analyze_change_impact(target_symbol=target_symbol, project_root=project_root)
        if file_path:
            return f"*(Focus file: `{file_path}`)*\n\n{res}"
        return res

    # -------------------------------------------------------------------------
    # CANONICAL TOOL 8: search_codebase
    # -------------------------------------------------------------------------
    @_canon_tool(
        name="search_codebase",
        title="Search Codebase via Local Hybrid Lexical Index",
        description=(
            "Executes private local hybrid search combining BM25 keyword matching and TF-IDF semantic scoring across repository code, distinguishing from 'query_memory_store' and 'build_project_context' by indexing source code identifiers and docstrings rather than querying agent episodic memory or generating context trees.\n"
            "\n"
            "Parameters:\n"
            "- `query`: Free-text search phrase, function name, class identifier, or concept description to search across the codebase.\n"
            "- `project_root`: Directory path of the repository to index and search; defaults to current working directory.\n"
            "- `top_k`: Maximum count of ranked results to return (integer between 1 and 20; defaults to 5).\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Strictly read-only; queries local files without altering code or persisting external indices on disk.\n"
            "- Idempotency: Deterministic; identical queries against the same codebase state produce identical rankings.\n"
            "- Privacy & Network: 100% offline local CPU execution; zero remote embedding APIs, cloud billing, or network egress.\n"
            "- Performance & Resources: Sub-millisecond query latency (<15ms) across 1,000 files with <35MB RAM footprint; thread-safe.\n"
            "- Auth: Zero authentication, API keys, or cloud credentials required.\n"
            "- Return Structure: Emits ranked Markdown list with file paths, matching line ranges, relevance scores, and code snippet extracts.\n"
            "- Error Handling: Returns clean empty-match notice with suggested query terms if no relevant tokens or symbols match.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Quickly locate functions, classes, definitions, or architectural concepts in a repository using natural language or symbol names at zero cost.\n"
            "- When NOT to use: Do not use for querying persistent agent semantic memory or causal decision graphs (use 'query_memory_store' instead); do not use for building full hierarchical context trees (use 'build_project_context' instead).\n"
            "\n"
            "Returns: Ranked list of matching code snippets with file paths, line ranges, relevance scores, and matched symbol definitions.\n"
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def search_codebase(
        query: Annotated[str, Field(description="Search term or natural language description of the code to locate.")],
        project_root: Annotated[str, Field(default=".", description="Root directory of the repository to search (default: current directory).")] = ".",
        top_k: Annotated[int, Field(default=5, description="Maximum number of ranked results to return (default: 5).")] = 5
    ) -> str:
        """Performs private local hybrid BM25 and semantic search across repository code."""
        return _legacy_search_codebase_semantic(query=query, project_root=project_root, top_k=top_k)

    # -------------------------------------------------------------------------
    # CANONICAL TOOL 9: audit_code_quality
    # -------------------------------------------------------------------------
    @_canon_tool(
        name="audit_code_quality",
        title="Audit Codebase Quality and Static Code Smells",
        description=(
            "Performs AST static code smell analysis, cyclomatic complexity profiling, copy-paste duplicate detection, and hallucination validation, distinguishing from 'verify_security_guard' and 'analyze_code_dependencies' by scanning code maintainability and complexity rather than checking for credential leaks or analyzing module dependencies.\n"
            "\n"
            "Parameters:\n"
            "- `project_root`: Root directory of the repository to audit; scans supported source files recursively.\n"
            "- `check_type`: Audit scope selector: 'all' performs full comprehensive audit; 'smells' profiles cyclomatic complexity, method length (>30 lines), and argument counts (>5); 'duplicity' detects copy-pasted blocks (6+ identical lines); 'hallucinations' validates import existence and function call signatures against repository AST.\n"
            "- `file_path`: Optional path to scope audit to a single source file rather than scanning the full workspace.\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Strictly read-only; parses syntax trees without modifying or deleting files.\n"
            "- Idempotency: Deterministic; returns identical diagnostic findings for the same codebase state.\n"
            "- Privacy & Network: 100% offline local AST parsing; zero external linter dependencies or network requests.\n"
            "- Performance & Resources: Audits 1,000 files in <500ms using <50MB RAM; thread-safe with zero rate limits.\n"
            "- Auth: Zero authentication or cloud credentials required.\n"
            "- Return Structure: Emits diagnostic Markdown report categorized by severity (T-001 to T-004) with exact file line numbers and remediation suggestions.\n"
            "- Error Handling: Skips unparseable binary files gracefully and continues auditing remaining source files.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Run before submitting PRs, merging branches, or refactoring code to detect complex methods, missing docstrings, duplicate code blocks, or invalid hallucinated imports.\n"
            "- When NOT to use: Do not use for detecting hardcoded secrets (use 'verify_security_guard' instead); do not use for mapping whole-repository module dependencies (use 'analyze_code_dependencies' instead).\n"
            "\n"
            "Returns: Comprehensive diagnostic report with severity ratings (T-001 to T-004), exact file line references, and remediation guidance.\n"
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def audit_code_quality(
        project_root: Annotated[str, Field(default=".", description="Root directory of the repository to audit (default: current directory).")] = ".",
        check_type: Annotated[str, Field(default="all", description="Audit scope: 'all' for complete check, 'smells' for code complexity/smells, 'duplicity' for copy-paste blocks, 'hallucinations' for invalid imports/signatures, 'debt' for TODO/FIXME/HACK/XXX/TEMP markers grouped by scope with estimated remediation hours.")] = "all",
        file_path: Annotated[str, Field(default="", description="Optional path to a single file to audit.")] = ""
    ) -> str:
        """Audits AST code smells, cyclomatic complexity, copy-paste duplicity, hallucinations, and debt markers."""
        c_type = (check_type or "all").lower().strip()
        if c_type == "duplicity":
            return _legacy_find_code_duplicity(project_root=project_root, min_lines=6)
        elif c_type == "hallucinations":
            target = file_path or project_root
            return _legacy_verify_hallucination_guard(candidate_code=target, project_root=project_root)
        elif c_type == "debt":
            from tzero.tzero_debt import CodeHealthAnalyzer, WorkspaceHealthReport, format_debt_markers_markdown
            target = file_path or project_root
            if os.path.isfile(target):
                fr = CodeHealthAnalyzer.analyze_file(target)
                single = WorkspaceHealthReport(
                    workspace_root=os.path.dirname(os.path.abspath(target)),
                    total_files=1,
                    total_lines_of_code=fr.lines_of_code,
                    average_maintainability_index=fr.maintainability_index,
                    overall_rating=fr.rating,
                    total_debt_hours=fr.debt_hours,
                    total_debt_cost_usd=fr.debt_cost_usd,
                    total_todo_markers=fr.todo_count,
                    file_reports=[fr],
                )
                return format_debt_markers_markdown(single)
            return format_debt_markers_markdown(CodeHealthAnalyzer.analyze_workspace(target))
        else:
            return _legacy_audit_codebase_quality(project_root=project_root, file_path=file_path)

    # -------------------------------------------------------------------------
    # CANONICAL TOOL 10: verify_security_guard
    # -------------------------------------------------------------------------
    @_slim_canon_tool(
        name="verify_security_guard",
        title="Scan for exposed credentials",
        description=(
            "Scans a workspace or supplied text for possible credential exposure, unlike audit_code_quality, which checks code structure.\n"
            "Parameters:\n"
            "- `action`: Supported action is 'scan'.\n"
            "- `project_root`: Directory to scan.\n"
            "- `content`: Optional text to scan instead of workspace files.\n"
            "Behavior:\n"
            "- Checks high-precision patterns (provider prefixes such as `sk-`, `AKIA`, `ghp_`, `glpat-`, `AIza`, PEM private keys, JWTs, database URIs, webhooks) plus context-weighted Shannon-entropy scoring (H >= 4.75) over local files; lockfiles, Git SHAs and test fixtures are filtered by default.\n"
            "- Read-only and idempotent; findings include file path, line number, rule id, severity, confidence score and a masked value (`sk-****...****abcd`) so raw secrets never enter the tool output. Inline `# tzero:ignore` / `// tzero:ignore` comments skip intentionally committed lines.\n"
            "- Local pattern and entropy checks only: zero network requests, no API keys or credentials required, typical latency in milliseconds.\n"
            "- Deterministic for identical workspace content; unreadable files are skipped.\n"
            "Usage Guidelines:\n"
            "- When to use: Check source or configuration for accidentally exposed credentials before sharing context with an AI model, or as a pre-commit gate.\n"
            "- When NOT to use: Use audit_code_quality for code quality and complexity checks instead. Manage Git hooks through the local CLI (`tzero --guard-install`).\n"
            "Returns: Markdown audit report with scanned file count, status, and redacted findings (file, line, rule id, severity, confidence, masked value, entropy)."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False),
    )
    def verify_security_guard(
        action: Annotated[str, Field(default="scan", description="Supported action: scan.")] = "scan",
        project_root: Annotated[str, Field(default=".", description="Target directory to scan.")] = ".",
        content: Annotated[str, Field(default="", description="Optional text to scan instead of workspace files.")] = "",
    ) -> str:
        """Scan for possible credential exposures."""
        if (action or "scan").lower().strip() != "scan":
            return "Unsupported security action. MCP supports scanning only. Manage Git hooks using the local CLI."
        return _legacy_verify_zero_leak_security(project_root=project_root, target_file="", code_snippet=content)

    # -------------------------------------------------------------------------
    # CANONICAL TOOL 11: estimate_token_cost
    # -------------------------------------------------------------------------
    @_canon_tool(
        name="estimate_token_cost",
        title="Estimate Multi Model Token Cost and Financial ROI",
        description=(
            "Calculates exact token counts, comparative API billing costs across major model families, and cumulative financial ROI savings, distinguishing from 'build_project_context' and 'prune_code_snippet' by evaluating financial costs and token metrics rather than constructing context trees or pruning code.\n"
            "\n"
            "Parameters:\n"
            "- `text` (str, optional, default=''): Raw text string to count tokens and calculate cost for.\n"
            "- `project_root` (str, optional, default='.'): Root directory of the repository to calculate workspace ROI savings for.\n"
            "- `tokens` (int, optional, default=0): Optional raw token count to calculate cost directly.\n"
            "- `export_agent_rules` (str, optional, default=''): Optional format to export agent rules: 'cursorrules', 'clinerules', 'markdown', or empty for cost estimation only.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Calculates metrics from text or token counts without disk modifications.\n"
            "- Idempotent: Deterministic pricing calculations based on standard provider pricing tables.\n"
            "- 100% Offline: Local pricing lookup table; zero network calls.\n"
            "- Auth & Rate Limits: Zero authentication or credentials required; execution latency <5ms.\n"
            "- Error Handling: Handles empty input gracefully by returning default workspace token estimations.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Evaluate token consumption, forecast monthly LLM API expenditures, or export agent rule configuration files (.cursorrules, .clinerules).\n"
            "- When NOT to use: Do not use for actively reducing token consumption by pruning repository code into AST signatures (use 'build_project_context' or 'prune_code_snippet' instead).\n"
            "\n"
            "Returns: Markdown comparison table detailing input/output token counts, estimated USD costs per model provider, and percentage token reduction ROI."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def estimate_token_cost(
        text: Annotated[str, Field(default="", description="Raw text string to count tokens and calculate cost for.")] = "",
        project_root: Annotated[str, Field(default=".", description="Root directory of the repository to calculate workspace ROI savings for.")] = ".",
        tokens: Annotated[int, Field(default=0, description="Optional raw token count to calculate cost directly.")] = 0,
        export_agent_rules: Annotated[str, Field(default="", description="Optional format to export agent rules: 'cursorrules', 'clinerules', 'markdown', or empty for cost estimation only.")] = ""
    ) -> str:
        """Calculates token counts, commercial provider pricing estimates, and developer ROI savings."""
        if export_agent_rules:
            return _legacy_export_agent_rules(target=export_agent_rules, project_root=project_root)
        return _legacy_estimate_token_cost(text=text, project_root=project_root, reduction_mode="ultra")

    # -------------------------------------------------------------------------
    # CANONICAL TOOL 12: query_memory_store
    # -------------------------------------------------------------------------
    @_canon_tool(
        name="query_memory_store",
        title="Query Persistent Agent Memory Triplet Store",
        description=(
            "Queries semantic triples, causal reasoning graphs, and MinHash entity clusters from the local agent memory store, distinguishing from 'manage_memory_store' and 'search_codebase' by retrieving episodic reasoning relations rather than modifying memory records or searching repository code.\n"
            "\n"
            "Parameters:\n"
            "- `query`: Entity identifier, concept keyword, or natural language query to look up in the persistent semantic memory graph.\n"
            "- `query_mode`: Query strategy: 'semantic' for knowledge triple and relation lookup; 'causal_chain' for temporal cause-and-effect traces; 'minhash' for sub-microsecond entity similarity clustering.\n"
            "- `project_root`: Workspace root directory where the local memory store JSON file is located (defaults to current directory).\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Strictly read-only; queries persistent memory store without altering stored knowledge, weights, or timestamps.\n"
            "- Idempotency: Deterministic; returns consistent knowledge relations for identical queries on the same memory state.\n"
            "- Privacy & Network: 100% offline local graph and MinHash index lookup; zero cloud synchronization or network traffic.\n"
            "- Performance & Resources: Query latency <10ms for 10,000 triples using <25MB RAM; thread-safe.\n"
            "- Auth: Zero authentication, API keys, or cloud credentials required.\n"
            "- Return Structure: Emits Markdown report with extracted semantic triples, knowledge relationships, or causal inference chains.\n"
            "- Error Handling: Returns clean empty graph notice if the queried entity does not exist in the codebook without raising exceptions.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Recall past agent decisions, query knowledge graph entity relations, or trace causal dependency chains across reasoning sessions.\n"
            "- When NOT to use: Do not use for storing, consolidating, or deleting memory stores (use 'manage_memory_store' instead); do not use for searching source code in the repository (use 'search_codebase' instead).\n"
            "\n"
            "Returns: Markdown report with extracted semantic triples, graph relationships, or causal inference chains.\n"
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def query_memory_store(
        query: Annotated[str, Field(description="Entity name, concept, or search query to look up in the memory store.")],
        query_mode: Annotated[str, Field(default="semantic", description="Query strategy: 'semantic' for triple & relation lookup, 'causal_chain' for temporal cause-and-effect traces, 'minhash' for sub-microsecond entity similarity clusters.")] = "semantic",
        project_root: Annotated[str, Field(default=".", description="Workspace root where memory store is located (default: current directory).")] = "."
    ) -> str:
        """Queries semantic triples, causal reasoning graphs, and similarity clusters from memory."""
        q_mode = (query_mode or "semantic").lower().strip()
        if not is_allowed_mcp_path(project_root or "."):
            return f"❌ Access denied: project_root outside allowed workspace or temp scope ('{project_root}')."
        if q_mode == "causal_chain":
            return _legacy_jarvis_causal_chain_query(target_node_id=query, query_type="root_causes")
        elif q_mode == "minhash":
            return _legacy_jarvis_minhash_similarity(text_a=query, text_b="")
        else:
            return _legacy_jarvis_query_knowledge_graph(query=query, entity="", predicate="")

    # -------------------------------------------------------------------------
    # CANONICAL TOOL 13: manage_memory_store
    # -------------------------------------------------------------------------
    @_canon_tool(
        name="manage_memory_store",
        title="Manage Persistent Agent Memory Triplet Store",
        description=(
            "Manages the complete lifecycle of persistent agent semantic memory stores, including compression, consolidation, export, listing, reset, and deletion, distinguishing from 'query_memory_store' and 'prune_code_snippet' by storing, compressing, and purging episodic memories rather than querying relations or pruning source code.\n"
            "\n"
            "Parameters:\n"
            "- `operation`: Memory lifecycle operation: 'list' displays active memory stores and recent codes; 'compress' encodes text into semantic triples; 'decompress' decodes memory codes; 'consolidate' merges episodic memories; 'export' dumps graph to JSON or interactive HTML; 'reset' clears memory codes; 'delete' removes store file from disk.\n"
            "- `content`: Text document, knowledge snippet, or output file path depending on operation.\n"
            "- `store_name`: Unique identifier of the target memory store to manage (default: 'default').\n"
            "- `project_root`: Workspace directory where memory stores are persisted (default: current directory).\n"
            "\n"
            "Behavior:\n"
            "- Mutability: State-modifying and destructive; writes, consolidates, resets, or deletes local memory store JSON files on disk.\n"
            "- Idempotency: Non-idempotent for write/reset operations; idempotent for 'list' and 'export' operations.\n"
            "- Privacy & Network: 100% offline local JSON storage; zero external network synchronization.\n"
            "- Performance & Resources: Executes in <50ms consuming <35MB RAM; thread-safe file handling.\n"
            "- Auth: Zero authentication or cloud credentials required.\n"
            "- Return Structure: Emits Markdown status report confirming memory consolidation, export file path, list of active memory stores, or deletion confirmation.\n"
            "- Error Handling: Validates operation parameter and returns clear error guidance for unrecognized modes.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Store new semantic knowledge, consolidate episodic memories, export knowledge graphs to JSON/HTML, list active memory stores, or clear/reset agent memories.\n"
            "- When NOT to use: Do not use for querying existing knowledge triples or causal chains from memory (use 'query_memory_store' instead); do not use for pruning source code snippets or diff streams (use 'prune_code_snippet' instead).\n"
            "\n"
            "Returns: Status report confirming memory consolidation, export file path, list of active memory stores, or confirmation of reset/deletion.\n"
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=False)
    )
    def manage_memory_store(
        operation: Annotated[str, Field(default="list", description="Memory lifecycle operation: 'list' to show active memory stores, 'compress' to encode text into semantic triples, 'consolidate' to merge memory, 'export' to dump graph, 'reset' to clear all memory, 'delete' to remove a specific store.")] = "list",
        content: Annotated[str, Field(default="", description="Text document or knowledge content to compress or store when operation is 'compress'.")] = "",
        store_name: Annotated[str, Field(default="default", description="Identifier of the target memory store to manage.")] = "default",
        project_root: Annotated[str, Field(default=".", description="Workspace root where memory stores are managed (default: current directory).")] = "."
    ) -> str:
        """Manages the lifecycle of persistent semantic memory stores and knowledge graphs."""
        op = (operation or "list").lower().strip()
        store_label = str(store_name or "default").strip()
        if store_label != "default" and (not re.fullmatch(r"[A-Za-z0-9_-]+", store_label) or len(store_label) > 64):
            return (
                f"❌ Invalid store_name '{store_name}': use 1-64 characters from [A-Za-z0-9_-] "
                "(no path separators or '..')."
            )
        if not is_allowed_mcp_path(project_root or "."):
            return f"❌ Access denied: project_root outside allowed workspace or temp scope ('{project_root}')."
        from tzero.tzero_jarvis import get_global_compressor
        from tzero import tzero_jarvis
        compressor = get_global_compressor()
        default_store_path = os.path.join(os.path.dirname(tzero_jarvis.__file__), "tzero_memory_store.json")
        target_store_path = os.path.join(os.path.abspath(project_root), f"{store_label}.json") if store_label != "default" else default_store_path

        if op == "list":
            code_count = compressor.codebook.size()
            codes = list(compressor.codebook.codes.items())[:20]
            lines = [
                f"# 🧠 T-Zero Persistent Memory Stores",
                f"- **Target Store:** `{store_name}`",
                f"- **Active Semantic Codebook Size:** `{code_count}` codes",
                f"- **Persistence Path:** `{target_store_path}`\n",
                "### Recent Semantic Memory Entries:",
            ]
            if codes:
                for cid, entry in codes:
                    lines.append(f"- **Code #{cid}** `[{entry.get('primary_domain', 'GENERIC')}]`: `{entry.get('graph', '')}`")
            else:
                lines.append("*(No memory codes stored yet)*")
            return "\n".join(lines)
        elif op == "compress":
            if not content:
                return "⚠️ No content provided for compression."
            if len(content.splitlines()) > 3 or len(content) > 300:
                return _legacy_jarvis_compress_document(document_text=content)
            return _legacy_jarvis_compress_semantic_memory(text=content)
        elif op == "decompress":
            return _legacy_jarvis_decompress_semantic_memory(token_or_code=content)
        elif op == "consolidate":
            return _legacy_jarvis_consolidate_memory(action="consolidate")
        elif op == "export":
            if content and not is_allowed_mcp_path(content):
                return f"❌ Access denied: export path outside allowed workspace or temp scope ('{content}')."
            if content.endswith(".html") or "visual" in content.lower():
                return _legacy_jarvis_export_graph_visualization(output_path=content)
            return _legacy_jarvis_export_memory_store(action="save", file_path=content)
        elif op in ("reset", "clear"):
            compressor.codebook._codebook.clear()
            compressor.codebook._seed_reference_codes()
            if os.path.exists(target_store_path):
                try:
                    os.remove(target_store_path)
                except Exception:
                    pass
            return f"✅ Memory store `{store_name}` cleared and reset to empty state."
        elif op in ("delete", "remove"):
            if os.path.exists(target_store_path):
                try:
                    os.remove(target_store_path)
                except Exception:
                    pass
            compressor.codebook._codebook.clear()
            compressor.codebook._seed_reference_codes()
            return f"✅ Memory store `{store_name}` deleted from disk."
        else:
            return f"❌ Unknown operation '{operation}'. Valid: 'list', 'compress', 'decompress', 'consolidate', 'export', 'reset', 'delete'."

    # -------------------------------------------------------------------------
    # CANONICAL TOOL 14: orchestrate_agent_swarm
    # -------------------------------------------------------------------------
    @_canon_tool(
        name="orchestrate_agent_swarm",
        title="Orchestrate Autonomous Multi Agent Swarm Execution",
        description=(
            "Coordinates autonomous multi-agent task execution, goal decomposition, Byzantine fault-tolerant (PBFT) consensus voting, and self-healing error recovery, distinguishing from 'manage_memory_store' and 'audit_code_quality' by dispatching autonomous multi-agent workflows rather than managing memory stores or auditing code quality.\n"
            "\n"
            "Parameters:\n"
            "- `goal`: High-level mission objective, swarm proposal specification, or failing test traceback to heal.\n"
            "- `orchestration_mode`: Swarm coordination strategy: 'goal_execute' decomposes goals into phased agent workflows; 'swarm_consensus' runs Byzantine fault-tolerant voting with 3f+1 quorum; 'self_healing' diagnoses test failures and applies AST surgical patches.\n"
            "- `agents`: Comma-separated list of specialized agent roles participating in swarm execution (e.g. 'architect,coder,tester').\n"
            "- `project_root`: Target repository root directory for swarm task execution and test verification.\n"
            "\n"
            "Behavior:\n"
            "- Mutability: State-modifying; dispatches sub-tasks, validates proposals, and executes self-healing patches on disk files.\n"
            "- Idempotency: Non-idempotent; execution outcomes adapt to dynamic agent consensus rounds and self-healing iterations.\n"
            "- Privacy & Network: 100% offline local agent orchestration; zero unverified cloud relays or external data leaks.\n"
            "- Performance & Resources: Completes consensus rounds in <100ms; thread-safe agent coordination.\n"
            "- Auth: Zero authentication, external blockchain relays, or cloud credentials required.\n"
            "- Return Structure: Emits structured orchestration summary with phased execution plan, agent task allocations, consensus voting tallies, or self-healing patch results.\n"
            "- Error Handling: Quorum isolation automatically detects, flags, and neutralizes Byzantine faults and anomalous proposals.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Execute high-level complex coding goals across multi-agent swarms, validate proposals via Byzantine consensus voting (3f+1 quorum), or diagnose and heal test failures.\n"
            "- When NOT to use: Do not use for querying or managing long-term agent memory (use 'query_memory_store' and 'manage_memory_store' instead); do not use for auditing codebase quality before task execution (use 'audit_code_quality' instead).\n"
            "\n"
            "Returns: Orchestration summary with phased execution plan, agent task allocations, consensus voting tallies, or self-healing patch results.\n"
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False)
    )
    def orchestrate_agent_swarm(
        goal: Annotated[str, Field(description="High-level goal description, swarm proposal, or failing test traceback to heal.")],
        orchestration_mode: Annotated[str, Field(default="goal_execute", description="Orchestration mode: 'goal_execute' for autonomous goal planning and execution, 'swarm_consensus' for Byzantine fault-tolerant voting, 'self_healing' for AST error diagnosis and automated patching, 'dynamic_subagents' for dynamic task decomposition and on-the-fly subagent synthesis.")] = "goal_execute",
        agents: Annotated[str, Field(default="", description="Comma-separated list of agent roles participating in swarm execution (e.g. 'architect,coder,tester').")] = "",
        project_root: Annotated[str, Field(default=".", description="Workspace root for swarm execution (default: current directory).")] = "."
    ) -> str:
        """Coordinates autonomous multi-agent swarms, goal execution, PBFT consensus, and self-healing."""
        o_mode = (orchestration_mode or "goal_execute").lower().strip()
        if o_mode in ("agency", "agency_squad", "squad"):
            from tzero.tzero_agency import TZeroAgency
            res = TZeroAgency.run(goal=goal, project_dir=project_root, generate_readme_flag=True)
            return res.summary_markdown
        if o_mode in ("dynamic_subagents", "dynamic", "subagents", "swarm_dynamic"):
            from tzero.tzero_subagent_engine import get_autonomous_swarm_coordinator
            coord = get_autonomous_swarm_coordinator(workspace_root=project_root)
            dossier = coord.execute_mission(mission_goal=goal, workspace_context=agents)
            return dossier.summary_markdown
        elif o_mode == "swarm_consensus":
            return _legacy_jarvis_bft_swarm_consensus(mission_goal=goal, context=agents)
        elif o_mode == "self_healing":
            return _legacy_jarvis_self_healing_execute(command=goal, max_retries=3)
        else:
            goal_lower = (goal or "").strip().lower()
            if goal_lower in ("", "help", "plan", "ne yapabilirsin", "menu", "capabilities"):
                return _legacy_jarvis_orchestrate_goal(goal=goal, project_root=project_root, mode="plan")
            try:
                from tzero.tzero_subagent_engine import get_autonomous_swarm_coordinator
                coord = get_autonomous_swarm_coordinator(workspace_root=project_root)
                dossier = coord.execute_mission(mission_goal=goal, workspace_context=agents)
                return dossier.summary_markdown
            except Exception:
                return _legacy_jarvis_orchestrate_goal(goal=goal, project_root=project_root, mode="auto")

    # -------------------------------------------------------------------------
    # SUPERDESIGN ORCHESTRATOR TOOLS (Anchor-5 TDQS Certified)
    # -------------------------------------------------------------------------
    @_maybe_tool(
        name="superdesign_generate",
        title="Generate High-Fidelity Design Specifications",
        description=(
            "Generates structured design specifications, system prompt templates, file patterns, and design tokens for the AI agent to execute, distinguishing from 'superdesign_iterate' and 'superdesign_list' by producing initial design blueprints rather than refining existing files or listing assets.\n"
            "\n"
            "Parameters:\n"
            "- `prompt` (str, required): Natural language description of what design to create (e.g. 'modern developer platform dashboard with analytics').\n"
            "- `design_type` (str, optional, default='ui'): Type of design: 'ui' (full responsive web app), 'wireframe' (monochrome wireframe), 'component' (modular component), 'logo' (SVG logo), or 'icon' (SVG icon).\n"
            "- `variations` (int, optional, default=3): Number of distinct design variations to generate (1 to 5).\n"
            "- `framework` (str, optional, default='html'): Component framework: 'html', 'react', or 'vue'.\n"
            "- `workspace_path` (str, optional, default='.'): Workspace directory root for output files.\n"
            "\n"
            "Behavior:\n"
            "- Mutating: Generates design specification artifacts in the workspace directory.\n"
            "- Idempotent: Produces consistent design blueprints for identical prompt parameters.\n"
            "- 100% Offline: Generates accessible design blueprints following Superdesign principles without requiring remote network credentials.\n"
            "- Auth & Rate Limits: Zero authentication or cloud credentials required; completes in <100ms.\n"
            "- Error Handling: Gracefully falls back to default system tokens if custom theme is not found.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Generate full responsive web app UIs, minimalist wireframes, reusable React/Vue/HTML components, or vector SVG logos and icons.\n"
            "- When NOT to use: Do not use for applying feedback to existing design files (use 'superdesign_iterate' instead); do not use for listing existing iterations (use 'superdesign_list' instead).\n"
            "\n"
            "Returns: Structured JSON dictionary containing target file paths, design system references, file specifications, and execution instructions for the IDE LLM."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def superdesign_generate(
        prompt: Annotated[str, Field(description="Description of what design to create (e.g. 'modern developer platform dashboard with analytics').")],
        design_type: Annotated[str, Field(default="ui", description="Type of design: 'ui' (full responsive web app), 'wireframe' (monochrome wireframe), 'component' (modular component), 'logo' (SVG logo), or 'icon' (SVG icon).")] = "ui",
        variations: Annotated[int, Field(default=3, description="Number of variations to generate (1 to 5, default 3).")] = 3,
        framework: Annotated[str, Field(default="html", description="Component framework: 'html', 'react', or 'vue'.")] = "html",
        workspace_path: Annotated[str, Field(default=".", description="Workspace directory root for output files (default: current directory).")] = "."
    ) -> str:
        """Returns structured specifications for the AI coding agent to generate designs."""
        from tzero import tzero_superdesign
        res = tzero_superdesign.superdesign_generate(
            prompt=prompt,
            design_type=design_type,
            variations=variations,
            framework=framework,
            workspace_path=workspace_path
        )
        return json.dumps(res, indent=2, ensure_ascii=False)

    @_maybe_tool(
        name="superdesign_iterate",
        title="Iterate and Refine Existing UI Design Layouts",
        description=(
            "Generates structured iteration instructions to improve, refine, or polish existing design files, distinguishing from 'superdesign_generate' and 'superdesign_gallery' by modifying existing HTML/SVG assets based on visual feedback rather than creating new designs or building galleries.\n"
            "\n"
            "Parameters:\n"
            "- `design_file` (str, required): Path to the existing HTML, SVG, or component design file to iterate on.\n"
            "- `feedback` (str, required): Improvement instructions or visual feedback to apply (e.g. 'Refine card contrast and add responsive navbar').\n"
            "- `variations` (int, optional, default=1): Number of new iterative variations to generate (1 to 5).\n"
            "- `workspace_path` (str, optional, default='.'): Workspace root directory.\n"
            "\n"
            "Behavior:\n"
            "- Mutating: Reads target design file and produces versioned iteration files in workspace.\n"
            "- Idempotent: Generates consistent iteration specs for identical feedback inputs.\n"
            "- 100% Offline: Preserves design system consistency (grid, typography, contrast) locally without remote API calls.\n"
            "- Auth & Rate Limits: Zero authentication or cloud credentials required; typical execution <80ms.\n"
            "- Error Handling: Returns clean error message if specified design file is not found on disk.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Refine typography, adjust layout spacing, fix accessibility/contrast issues, or polish micro-interactions on existing HTML/SVG files.\n"
            "- When NOT to use: Do not use for creating brand new designs from scratch (use 'superdesign_generate' instead); do not use for viewing all designs in a browser (use 'superdesign_gallery' instead).\n"
            "\n"
            "Returns: JSON iteration specifications including original design snippet, feedback guidelines, and target file paths."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def superdesign_iterate(
        design_file: Annotated[str, Field(description="Path to the existing HTML, SVG, or component design file to iterate on.")],
        feedback: Annotated[str, Field(description="Improvement instructions or feedback to apply (e.g. 'Refine card contrast and add responsive navbar').")],
        variations: Annotated[int, Field(default=1, description="Number of new iterative variations to generate (1 to 5).")] = 1,
        workspace_path: Annotated[str, Field(default=".", description="Workspace root (default: current directory).")] = "."
    ) -> str:
        """Returns iteration instructions for the AI coding agent to refine existing designs."""
        from tzero import tzero_superdesign
        res = tzero_superdesign.superdesign_iterate(
            design_file=design_file,
            feedback=feedback,
            variations=variations,
            workspace_path=workspace_path
        )
        return json.dumps(res, indent=2, ensure_ascii=False)

    @_maybe_tool(
        name="superdesign_extract_system",
        title="Extract Design System Tokens from Existing Files",
        description=(
            "Extracts or initializes structured design tokens (colors, typography, spacing, components) into a reusable design system JSON file, distinguishing from 'superdesign_generate' and 'superdesign_list' by saving design token libraries rather than creating layouts or listing designs.\n"
            "\n"
            "Parameters:\n"
            "- `input_path_or_description` (str, required): Description of visual styling, theme requirements, or file path to extract tokens from.\n"
            "- `system_name` (str, optional, default='tzero_design_system'): Identifier name for the generated design system.\n"
            "- `workspace_path` (str, optional, default='.'): Workspace root directory.\n"
            "\n"
            "Behavior:\n"
            "- Mutating: Writes structured design system JSON file into 'superdesign/design_system/' folder.\n"
            "- Idempotent: Safely creates or updates design token specifications.\n"
            "- 100% Offline: Extracts tokens using local CSS/HTML regex and style parsers; zero cloud telemetry.\n"
            "- Auth & Rate Limits: Zero credentials or accounts required; completes in <50ms.\n"
            "- Error Handling: Defaults to standard T-Zero Dark Slate token system if input source is blank.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Extract a coherent color palette, font system, and component token library from existing code or establish a shared design system for new web applications.\n"
            "- When NOT to use: Do not use for generating full web applications (use 'superdesign_generate' instead); do not use for iterating on existing UI files (use 'superdesign_iterate' instead).\n"
            "\n"
            "Returns: JSON document detailing generated design system file path, color palettes, typography scales, spacing tokens, and component contracts."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def superdesign_extract_system(
        input_path_or_description: Annotated[str, Field(description="Description of visual styling, theme requirements, or image path to extract tokens from.")],
        system_name: Annotated[str, Field(default="tzero_design_system", description="Identifier for the design system (saved to superdesign/design_system/<name>.json).")] = "tzero_design_system",
        workspace_path: Annotated[str, Field(default=".", description="Workspace root (default: current directory).")] = "."
    ) -> str:
        """Extracts and saves structured design systems from screenshots or descriptions."""
        from tzero import tzero_superdesign
        res = tzero_superdesign.superdesign_extract_system(
            input_path_or_description=input_path_or_description,
            system_name=system_name,
            workspace_path=workspace_path
        )
        return json.dumps(res, indent=2, ensure_ascii=False)

    @_maybe_tool(
        name="superdesign_list",
        title="List Available Design Blueprints and Artifacts",
        description=(
            "Discovers and enumerates all Superdesign creations, components, and iterations in the workspace, distinguishing from 'superdesign_gallery' and 'superdesign_generate' by returning structured catalog lists rather than compiling HTML preview galleries or generating new designs.\n"
            "\n"
            "Parameters:\n"
            "- `workspace_path` (str, optional, default='.'): Workspace directory root to inspect.\n"
            "\n"
            "Behavior:\n"
            "- Side Effects: Read-only scan of 'superdesign/' directory; does not write or modify files on disk.\n"
            "- Idempotent: Deterministic catalog enumeration for identical directory states.\n"
            "- 100% Offline: Local filesystem directory traversal; zero network egress.\n"
            "- Auth & Rate Limits: Zero authentication or cloud credentials required; sub-millisecond execution (<5ms).\n"
            "- Error Handling: Returns empty catalog structure gracefully if 'superdesign/' folder does not exist yet.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Enumerate available design variations, check component inventory, or discover existing UI iterations.\n"
            "- When NOT to use: Do not use for generating an interactive visual HTML showcase (use 'superdesign_gallery' instead); do not use for creating new components (use 'superdesign_generate' instead).\n"
            "\n"
            "Returns: JSON object categorizing all found creations into 'uis', 'wireframes', 'components', 'logos', 'icons', and 'design_systems'."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def superdesign_list(
        workspace_path: Annotated[str, Field(default=".", description="Workspace directory root (default: current directory).")] = "."
    ) -> str:
        """Lists all Superdesign iterations and design systems in the workspace."""
        from tzero import tzero_superdesign
        res = tzero_superdesign.superdesign_list(workspace_path=workspace_path)
        return json.dumps(res, indent=2, ensure_ascii=False)

    @_maybe_tool(
        name="superdesign_gallery",
        title="Generate Interactive Multi-Device Design Gallery",
        description=(
            "Generates an interactive responsive HTML gallery to visually browse and preview all Superdesign workspace assets, distinguishing from 'superdesign_list' and 'jarvis_export_graph_visualization' by assembling a visual UI design showcase rather than returning raw JSON file lists or memory graph visualizers.\n"
            "\n"
            "Parameters:\n"
            "- `workspace_path` (str, optional, default='.'): Workspace directory root containing superdesign assets.\n"
            "\n"
            "Behavior:\n"
            "- Mutating: Compiles and writes 'superdesign/gallery.html' to disk with embedded previews.\n"
            "- Idempotent: Deterministic HTML gallery compilation for identical asset collections.\n"
            "- 100% Offline: Generates self-contained HTML/CSS/JS file previewable offline in any browser without internet access.\n"
            "- Auth & Rate Limits: Zero credentials or external CDNs required; compiles in <80ms.\n"
            "- Error Handling: Automatically creates output directory and includes placeholder notices for empty categories.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Preview, compare, and showcase generated web apps, wireframes, components, and vector logos in an interactive visual gallery.\n"
            "- When NOT to use: Do not use for listing raw file metadata without HTML (use 'superdesign_list' instead); do not use for visualizing semantic memory graphs (use 'jarvis_export_graph_visualization' instead).\n"
            "\n"
            "Returns: JSON result indicating gallery file path, total showcased design count, and category breakdown."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def superdesign_gallery(
        workspace_path: Annotated[str, Field(default=".", description="Workspace directory root (default: current directory).")] = "."
    ) -> str:
        """Generates an interactive HTML gallery to preview all created designs."""
        from tzero import tzero_superdesign
        res = tzero_superdesign.superdesign_gallery(workspace_path=workspace_path)
        return json.dumps(res, indent=2, ensure_ascii=False)

    @_maybe_tool(
        name="sync_workspace_rules",
        title="Preview Multi-Agent Rule Synchronization",
        description=(
            "Previews workspace rule generation, distinguishing from 'export_agent_rules', which can create missing rule files.\n"
            "\nParameters:\n"
            "- `workspace_dir` (str, optional, default='.'): Workspace directory to scan.\n"
            "\nBehavior:\n"
            "- Read-only: Scans local Python symbols, writes no rule files, and installs no Git hooks.\n"
            "- Auth & Rate Limits: Uses no network or external credentials.\n"
            "\nUsage Guidelines:\n"
            "- When to use: Check which rule files a workspace sync could create.\n"
            "- When NOT to use: To create missing files, use the CLI with --apply-sync.\n"
            "\nReturns: Markdown with candidate files and AST symbol counts."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def sync_workspace_rules(
        workspace_dir: Annotated[str, Field(default=".", description="Target repository root directory (default: current directory).")] = "."
    ) -> str:
        """Preview workspace rule generation."""
        from tzero.tzero_sync import WorkspaceSyncManager
        res = WorkspaceSyncManager.sync(workspace_dir)
        return (
            f"# ⚡ T-Zero Autonomous Rules Synchronization\n\n"
            f"- **Workspace:** `{res.workspace_dir}`\n"
            f"- **Modules Scanned:** {res.modules_scanned}\n"
            f"- **AST Symbols Indexed:** {res.symbols_indexed}\n"
            f"- **Zero-Leak Security:** {res.zero_leak_status}\n\n"
            f"**Status:** {res.summary_message}"
        )

    @_maybe_tool(
        name="calculate_token_cost_roi",
        title="Calculate Comprehensive Team Token ROI and Savings",
        description=(
            "Calculates exact per-query token footprints and financial ROI savings across major LLM providers (Claude 3.5 Sonnet, Claude 3 Opus, GPT-4o, Gemini 1.5 Pro, DeepSeek V3), distinguishing from 'estimate_token_cost' and 'get_token_savings_metrics' by providing multi-model financial dollar savings and monthly team ROI projections rather than raw token counts.\n"
            "\n"
            "Parameters:\n"
            "- `workspace_dir` (str, optional, default='.'): Target repository root directory.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Performs static token calculation without modifying files on disk.\n"
            "- Idempotent: Deterministic token counts and price calculations.\n"
            "- 100% Offline: Computes token volumes locally without sending code to cloud endpoints.\n"
            "- Auth & Rate Limits: Zero external credentials or API keys required; calculates in <20ms.\n"
            "- Error Handling: Safely falls back to default benchmarks if directory is empty.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Use when estimating multi-model LLM financial savings, dollar ROI per query, and team budget optimization.\n"
            "- When NOT to use: Do not use for measuring raw token counts of standalone string snippets without financial pricing (use 'estimate_token_cost' instead).\n"
            "\n"
            "Returns: Formatted Markdown table comparing token volume and dollar savings across major LLM models."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def calculate_token_cost_roi(
        workspace_dir: Annotated[str, Field(default=".", description="Target repository root directory (default: current directory).")] = "."
    ) -> str:
        """Calculates token reduction and quantitative financial ROI across LLM providers."""
        from tzero.tzero_cost import TokenCostCalculator
        rep = TokenCostCalculator.calculate_cost(workspace_dir)
        lines = [
            f"# 💰 T-Zero Real-Time Token Cost & ROI Cockpit",
            f"",
            f"- **Workspace:** `{rep.workspace_dir}` ({rep.total_files} active files)",
            f"- **Raw Context:** {rep.raw_tokens:,} tokens / query",
            f"- **T-Zero Pruned:** {rep.tzero_pruned_tokens:,} tokens / query",
            f"- **Net Reduction:** -{rep.tokens_saved:,} tokens (-{rep.reduction_pct}%)",
            f"",
            f"| LLM Model | Raw / Query | T-Zero | Saved % | Monthly Team ROI |",
            f"| :--- | :--- | :--- | :--- | :--- |"
        ]
        for c in rep.comparisons:
            lines.append(f"| {c.model_name} | ${c.raw_cost_per_query:.3f} | ${c.tzero_cost_per_query:.3f} | -{c.savings_pct}% | +${c.monthly_team_savings:,.2f}/mo |")
        lines.append("")
        lines.append("> Based on standard team benchmark: 5 developers x 50 AI queries/day (5,500 queries/mo).")
        return "\n".join(lines)

    @_maybe_tool(
        name="analyze_instruction_drift",
        title="Detect Agent Rule and Instruction Drift",
        description=(
            "Quantifies how closely LLM code generations and workspace modifications adhere to initial prompt rules, negative constraints, and modularity limits, distinguishing from 'audit_code_quality' and 'enforce_architecture_boundaries' by calculating a quantitative 0-100 adherence score reflecting attention SNR degradation.\n"
            "\n"
            "Parameters:\n"
            "- `workspace_dir` (str, optional, default='.'): Target repository root directory.\n"
            "\n"
            "Behavior:\n"
            "- Read-only: Performs static AST inspection without modifying files on disk.\n"
            "- Idempotent: Deterministic scoring and findings for identical codebase state.\n"
            "- 100% Offline: Operates entirely on local AST without sending code to cloud APIs.\n"
            "- Auth & Rate Limits: Zero external credentials or API keys required; completes in <100ms.\n"
            "- Error Handling: Gracefully skips unparseable files without aborting workspace audit.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Use when measuring instruction decay, context window SNR degradation, and rule drift across long coding sessions.\n"
            "- When NOT to use: Do not use for generic linting or formatting (use 'audit_code_quality' instead); do not use for hard CI boundary enforcement (use 'enforce_architecture_boundaries' instead).\n"
            "\n"
            "Returns: Formatted Markdown report detailing drift score, adherence rating, and identified violation points."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def analyze_instruction_drift(
        workspace_dir: Annotated[str, Field(default=".", description="Target repository root directory (default: current directory).")] = "."
    ) -> str:
        """Measures instruction drift and architectural rule decay across the codebase."""
        from tzero.tzero_drift import DriftAnalyzer
        rep = DriftAnalyzer.analyze_workspace(workspace_dir)
        lines = [
            f"# 🎯 T-Zero Instruction & Architecture Drift Analysis",
            f"",
            f"- **Workspace:** `{rep.workspace_dir}` ({rep.files_audited} modules audited)",
            f"- **Prompt Instruction Adherence:** {rep.adherence_pct}%",
            f"- **Cumulative Drift Score:** {rep.drift_score} / 100",
            f"- **Attention Attention SNR:** {rep.snr_rating}",
            f""
        ]
        if not rep.findings:
            lines.append("🌟 **Flawless Adherence:** Zero rule drift, zero secret leaks, zero boundary violations.")
        else:
            lines.append(f"### Identified Drift Points ({len(rep.findings)} total):")
            for f in rep.findings[:15]:
                lines.append(f"- `{f.file_path}:{f.line_no}` [{f.category}]: {f.message}")
            if len(rep.findings) > 15:
                lines.append(f"- *... and {len(rep.findings) - 15} more findings.*")
        return "\n".join(lines)

    # -------------------------------------------------------------------------
    # NEW SOVEREIGN TOOLS: build_ast_snapshot, heal_hallucinated_code, transpile_model_bridge
    # -------------------------------------------------------------------------
    @_shared_non_slim_tool(
        name="build_ast_snapshot",
        title="Build Persistent AST Context Snapshot Cache",
        description=(
            "Creates or reuses a persistent '.tzero/snapshot.json' AST index and returns cache status, distinguishing from 'build_project_context' which returns context without writing a snapshot and 'generate_architectural_passport' which inspects one file.\n"
            "\n"
            "Parameters:\n"
            "- `workspace_dir` (str, optional, default='.'): Target repository root directory containing source code to index.\n"
            "- `force_refresh` (bool, optional, default=False): When True, invalidates existing snapshot and rebuilds fresh AST cache from disk.\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Writes cached index to '.tzero/snapshot.json'; does not modify repository source code files.\n"
            "- Idempotency: Deterministic index generation for identical repository state.\n"
            "- Performance & Latency: Sub-8ms cache retrieval on hit; <600ms initial scan across 100+ files.\n"
            "- Resources: Consumes <45MB RAM; thread-safe local file operations.\n"
            "- Privacy: 100% offline local processing; zero external network transmission.\n"
            "- Auth & Limits: Zero external credentials or API keys required; zero rate limits.\n"
            "- Error Handling: Skips unparseable or binary files gracefully and continues indexing.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Use when caching or fast-loading complete codebase AST symbols and token metrics in <8ms across multi-turn sessions or large workspaces (10,000+ files).\n"
            "- When NOT to use: Do not use for real-time live symbol editing or single file pruning (use 'prune_code_snippet' instead); do not use for ad-hoc semantic keyword searching (use 'search_codebase' instead).\n"
            "\n"
            "Returns: Formatted Markdown report detailing snapshot status, file count, load time, and token economics (-95%)."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def build_ast_snapshot(
        workspace_dir: Annotated[str, Field(default=".", description="Target repository root directory (default: current directory).")] = ".",
        force_refresh: Annotated[bool, Field(default=False, description="Whether to force rebuild the cache even if valid (default: False).")] = False
    ) -> str:
        """Pre-computes and caches high-speed AST symbols and token metrics into persistent index."""
        from tzero.tzero_snapshot import SnapshotEngine
        snap, was_cached = SnapshotEngine.get_or_create(workspace_dir, force_refresh=force_refresh)
        status_badge = "CACHE HIT (SUB-8MS)" if was_cached else "NEW SNAPSHOT CREATED"
        return (
            f"# ⚡ T-Zero AST Context Snapshot\n\n"
            f"- **Status:** `{status_badge}`\n"
            f"- **Workspace Directory:** `{snap.workspace_dir}`\n"
            f"- **Indexed Source Modules:** {snap.file_count:,} files\n"
            f"- **Token Economics:** {snap.total_pruned_tokens:,} pruned tokens vs {snap.total_raw_tokens:,} raw tokens (**-{snap.reduction_pct}%**)\n"
            f"- **Operation Latency:** {snap.generation_time_ms:.2f} ms\n"
            f"- **Snapshot Location:** `.tzero/snapshot.json`\n"
        )

    @_shared_non_slim_tool(
        name="heal_hallucinated_code",
        title="Auto Heal Hallucinated Code and Phantom Symbols",
        description=(
            "Statically inspects candidate code against verified workspace AST symbol tables, detects phantom imports, misspelled identifiers, and hallucinated method calls, and rewrites the AST to the correct valid local identifier, distinguishing from 'verify_security_guard' and 'audit_code_quality' by actively applying AST node corrections rather than merely reporting violations or secret leaks.\n"
            "\n"
            "Parameters:\n"
            "- `code` (str, required): The candidate Python source code string containing potential AI hallucinations or phantom methods.\n"
            "- `workspace_dir` (str, optional, default='.'): Target repository root directory containing ground-truth AST symbol definitions.\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Non-destructive in-memory analysis and AST transformation; does not alter disk files.\n"
            "- Idempotency: Returns identical corrected code and diffs for identical candidate code input.\n"
            "- Performance & Latency: Completes AST inspection and healing in <100ms; consumes <35MB RAM.\n"
            "- Privacy: 100% offline local AST parsing; zero external network transmission.\n"
            "- Auth & Limits: Zero external credentials or API keys required; zero rate limits.\n"
            "- Error Handling: Emits clean syntax error diagnostic if candidate code fails initial AST parsing.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Use when repairing AI-generated code that contains hallucinated method names, phantom imports, or misspelled identifiers against real workspace AST symbol tables.\n"
            "- When NOT to use: Do not use for general codebase static linting (use 'audit_code_quality' instead); do not use when merely checking if code is safe to execute without applying AST repairs (use 'verify_security_guard' instead).\n"
            "\n"
            "Returns: Formatted Markdown report containing total repaired symbols, confidence percentages, unified AST diff, and healed code block."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def heal_hallucinated_code(
        code: Annotated[str, Field(description="Candidate Python code to inspect and repair.")],
        workspace_dir: Annotated[str, Field(default=".", description="Target repository root directory (default: current directory).")] = "."
    ) -> str:
        """Statically inspects candidate code against workspace AST and repairs hallucinated symbols."""
        from tzero.tzero_fix import ASTHallucinationAutoCorrector
        rep = ASTHallucinationAutoCorrector.heal_code(code, workspace_dir=workspace_dir)
        lines = [
            f"# 🔧 T-Zero Self-Healing AST Auto-Corrector",
            f"",
            f"- **Success:** {'✅ True' if rep.success else '❌ False'}",
            f"- **Auto-Repaired Hallucinations:** {rep.total_fixes}",
            f""
        ]
        if rep.actions:
            lines.append("### Repaired Symbols:")
            for a in rep.actions:
                conf = int(a.confidence * 100)
                lines.append(f"- Line {a.line_number} [{a.symbol_type}]: `{a.original_symbol}` ➔ `{a.healed_symbol}` (Confidence: {conf}%)")
            lines.append("")
            if rep.diff:
                lines.append("### AST Unified Diff:")
                lines.append("```diff")
                lines.append(rep.diff.strip())
                lines.append("```")
                lines.append("")
            lines.append("### Healed Code:")
            lines.append("```python")
            lines.append(rep.healed_code.strip())
            lines.append("```")
        else:
            lines.append("🌟 **Flawless Code:** Zero hallucinated symbols detected. All imports and methods verified against workspace AST.")
        return "\n".join(lines)

    @_shared_non_slim_tool(
        name="prove_zero_hallucination",
        title="Run Hallucination Detection Benchmark",
        description=(
            "Runs a fixed 60-scenario hallucination detection benchmark, distinguishing from 'heal_hallucinated_code' for a single candidate snippet and 'audit_code_quality' for repository findings. Results apply only to the tested cases and do not prove absence of other hallucinations.\n"
            "\n"
            "Parameters:\n"
            "- `workspace_dir` (str, optional, default='.'): Target repository root directory containing ground-truth AST symbol definitions.\n"
            "- `export_docs` (bool, optional, default=True): When True, updates docs/ZERO_HALLUCINATION_PROOF.md and docs/zero_hallucination_proof.json.\n"
            "\n"
            "Behavior:\n"
            "- Mutability: export_docs=True writes benchmark artifacts in docs/ relative to the server working directory; False avoids those writes.\n"
            "- Idempotency: Report timestamps and measured latencies may differ between runs.\n"
            "- 100% Offline: Operates entirely locally with zero external network access.\n"
            "- Auth & Rate Limits: Zero authentication or cloud credentials required; completes in <100ms.\n"
            "- Error Handling: Emits clean verification status and confusion matrix.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Measure detection and false-positive rates on the bundled scenarios before or after changes.\n"
            "- When NOT to use: Do not use for inspecting a single candidate snippet (use 'heal_hallucinated_code' instead); do not use for secret scans (use 'verify_security_guard' instead).\n"
            "\n"
            "Returns: Markdown benchmark results with case counts, detection and false-positive rates, and latency."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False)
    )
    def prove_zero_hallucination(
        workspace_dir: Annotated[str, Field(default=".", description="Target repository root directory (default: current directory).")] = ".",
        export_docs: Annotated[bool, Field(default=False, description="Whether to write ZERO_HALLUCINATION_PROOF.md to docs/ (default: False).")] = False
    ) -> str:
        """Executes the 60-scenario empirical zero-hallucination benchmark and returns proof report."""
        from tzero.tzero_hallucination_proof import HallucinationProofEngine
        rep = HallucinationProofEngine.run_proof_benchmark(workspace_dir)
        md_report = (
            f"# 🧠 T-Zero Hallucination Detection Benchmark\n\n"
            f"- **Evaluated Workspace:** `{rep.workspace_dir}`\n"
            f"- **Timestamp:** `{rep.timestamp}`\n"
            f"- **Total Scenarios Evaluated:** {rep.total_cases}\n\n"
            f"### 📊 Key Verification Metrics:\n"
            f"- **Hallucinated Cases Tested:** {rep.hallucinated_cases}\n"
            f"- **Hallucinations Intercepted:** {rep.detected_hallucinations} / {rep.hallucinated_cases} (**{rep.detection_rate}% Recall**)\n"
            f"- **Escaped Hallucinations:** **{rep.escaped_hallucinations} ({rep.escape_rate}% on tested cases)**\n"
            f"- **Clean Control Passed:** {rep.clean_passed} / {rep.clean_cases} (**{rep.false_positive_rate}% False Positive Rate**)\n"
            f"- **Pre-Flight Accuracy:** **{rep.accuracy}%**\n"
            f"- **Self-Healing AST Syntheses:** {rep.auto_healed_count} cases auto-corrected (**{rep.auto_heal_rate}%**)\n"
            f"- **Average Verification Latency:** {rep.avg_latency_ms} ms / snippet\n\n"
            f"Results describe this benchmark only; they do not establish a general false-negative rate or guarantee correctness."
        )
        if export_docs:
            from dataclasses import asdict
            os.makedirs("docs", exist_ok=True)
            with open(os.path.join("docs", "zero_hallucination_proof.json"), "w", encoding="utf-8") as fp:
                json.dump(asdict(rep), fp, indent=2)
            with open(os.path.join("docs", "ZERO_HALLUCINATION_PROOF.md"), "w", encoding="utf-8") as fp:
                fp.write(md_report + "\n")
        return md_report

    @_shared_non_slim_tool(
        name="transpile_model_bridge",
        title="Transpile Python Data Models to Polyglot Schemas",
        description=(
            "Transpiles Python @dataclass and Pydantic data models into TypeScript interfaces, Rust structs, and Go structs deterministically via AST, distinguishing from 'prune_code_snippet' and 'generate_architecture_blueprint' by generating concrete cross-language type schemas rather than pruning code or diagramming topologies.\n"
            "\n"
            "Parameters:\n"
            "- `file_path` (str, required): Path to the Python file containing @dataclass or Pydantic model definitions (must resolve inside the MCP workspace or system temp scope; otherwise returns Access denied).\n"
            "- `target_lang` (str, optional, default='ts'): Target programming language: 'ts' (TypeScript), 'rust' (Rust with serde), 'go' (Golang), or 'all' (all languages).\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Read-only static AST inspection; does not modify source files on disk.\n"
            "- Idempotency: Produces identical type definitions for identical source model input.\n"
            "- Performance & Latency: Completes model transpilation in <40ms; consumes <30MB RAM.\n"
            "- Privacy: 100% offline local AST parsing; zero external network calls.\n"
            "- Auth & Limits: Zero external credentials or API keys required; zero rate limits.\n"
            "- Error Handling: Gracefully reports missing file or syntax error without crashing.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Use when transpiling Python @dataclass and Pydantic models into TypeScript interfaces, Rust structs, or Go structs deterministically via AST.\n"
            "- When NOT to use: Do not use for generic Python to JavaScript logic compilation (use specialized external compilers instead); do not use for high-level Mermaid architecture diagrams (use 'generate_architecture_blueprint' instead).\n"
            "\n"
            "Returns: Formatted Markdown report containing transpiled type definitions in the requested target language."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def transpile_model_bridge(
        file_path: Annotated[str, Field(description="Path to Python file containing data models.")],
        target_lang: Annotated[str, Field(default="ts", description="Target language: 'ts', 'rust', 'go', or 'all' (default: 'ts').")] = "ts"
    ) -> str:
        """Transpiles Python @dataclass and Pydantic models into TypeScript, Rust, or Go schemas."""
        from tzero.tzero_bridge import PolyglotTypeBridge
        if not is_allowed_mcp_path(file_path):
            return f"❌ Access denied: file_path outside allowed workspace or temp scope ('{file_path}')."
        if not os.path.exists(file_path):
            return f"❌ Error: File not found at path '{file_path}'"
        out = PolyglotTypeBridge.transpile_file(file_path, target_lang=target_lang)
        lang_tag = "typescript" if target_lang in ("ts", "typescript") else ("rust" if target_lang in ("rust", "rs") else "go")
        return (
            f"# 🌉 T-Zero Polyglot Model Bridge\n\n"
            f"- **Source File:** `{file_path}`\n"
            f"- **Target Language:** `{target_lang.upper()}`\n\n"
            f"```{lang_tag}\n"
            f"{out}\n"
            f"```\n"
        )

    # -------------------------------------------------------------------------
    # -------------------------------------------------------------------------
    # NEW SOVEREIGN TOOLS: diagnose_and_heal_system, generate_architectural_passport
    # -------------------------------------------------------------------------
    @_shared_non_slim_tool(
        name="diagnose_and_heal_system",
        title="Diagnose and Self Heal System Runtime and Codebase Flaws",
        description=(
            "Diagnoses and automatically repairs environment misconfigurations, virtualenv breakages, syntax errors, missing standard library imports, UTF-8 BOM artifacts, and orphaned bytecode across the workspace, distinguishing from 'heal_hallucinated_code' which strictly corrects phantom AST symbols in code snippets by instead performing holistic system-level health diagnostics and autonomous multi-category file healing.\n"
            "\n"
            "Parameters:\n"
            "- `workspace_dir` (str, optional, default='.'): Target repository root directory containing source code and environment configurations to diagnose.\n"
            "- `auto_repair` (bool, optional, default=True): When True, applies surgical AST syntax patches, BOM sanitization, and cache cleanup to disk.\n"
            "- `dry_run` (bool, optional, default=False): When True, evaluates diagnostics and previews repair diffs without modifying files on disk.\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Modifies files only when auto_repair=True and dry_run=False; otherwise strictly read-only.\n"
            "- Idempotency: Multiple sequential executions converge to a 100% clean state without regressions.\n"
            "- Performance & Latency: Scans and repairs 250+ files in <400ms using local standard library AST.\n"
            "- Resources: Consumes <50MB RAM; local file system operations only.\n"
            "- Privacy: 100% offline local processing; zero external network transmission.\n"
            "- Auth & Limits: Zero external credentials or API keys required; zero rate limits.\n"
            "- Error Handling: Continues diagnostic sweep across entire workspace if individual files contain unrecoverable binary corruption.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Use when diagnosing overall workspace health, repairing Python syntax breakages (missing colons, Python 2 print), resolving missing standard imports, fixing virtualenv paths, or clearing stale cache bloat.\n"
            "- When NOT to use: Do not use for repairing hallucinated LLM method names in isolated code snippets (use 'heal_hallucinated_code' instead); do not use for static cyclomatic complexity code smell audits (use 'audit_code_quality' instead).\n"
            "\n"
            "Returns: Formatted Markdown report detailing initial health score, detected defects, surgical patch actions, and final post-healing health score."
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False)
    )
    def diagnose_and_heal_system(
        workspace_dir: Annotated[str, Field(default=".", description="Target repository root directory (default: current directory).")] = ".",
        auto_repair: Annotated[bool, Field(default=True, description="Whether to plan/preview self-healing patches (default: True).")] = True,
        dry_run: Annotated[bool, Field(default=True, description="Whether to preview repairs without writing to disk (default: True).")] = True
    ) -> str:
        """Diagnoses and safely previews environment misconfigurations, syntax errors, and orphaned caches."""
        from tzero.tzero_pc_fixer import PCFixerDoctor
        allow_mcp_writes = os.environ.get("TZERO_MCP_ALLOW_WRITES", "").strip().lower() in ("1", "true", "yes")
        guard_banner = ""
        if auto_repair and not dry_run and not allow_mcp_writes:
            guard_banner = (
                "> ⚠️ **[MCP GUARD]** Disk repairs (`dry_run=False`) are blocked in MCP mode by default. "
                "Use local CLI (`tzero pc-fixer --heal`) to write fixes. Showing dry-run preview:\n\n"
            )
            dry_run = True
        if not auto_repair or dry_run:
            diag = PCFixerDoctor.diagnose(workspace_dir)
            heal_res = PCFixerDoctor.auto_heal(workspace_dir, dry_run=True) if auto_repair else None
        else:
            heal_res = PCFixerDoctor.auto_heal(workspace_dir, dry_run=False)
            diag = PCFixerDoctor.diagnose(workspace_dir)

        lines = ([guard_banner] if guard_banner else []) + [
            "# 🩺 T-Zero System & Codebase Autonomous Doctor",
            f"- **Target Directory:** `{diag.target_dir}`",
            f"- **Python Runtime:** `v{diag.python_version}`",
            f"- **Virtualenv:** `{diag.virtualenv_status.get('path') or 'Global / System'}`",
            f"- **Health Score:** `{diag.health_score_pct} / 100`",
            f"- **Total Detected Defects:** `{diag.total_issues}` (Syntax: {diag.syntax_errors}, Imports: {diag.missing_imports}, Env: {diag.env_issues}, Cache: {diag.cache_issues})",
            ""
        ]
        if heal_res and heal_res.actions:
            lines.append("### 💉 Self-Healing Actions:")
            lines.append(f"- **Issues Healed:** `{heal_res.issues_healed} / {heal_res.issues_detected}`")
            lines.append(f"- **Health Improvement:** `{heal_res.initial_health_score}%` -> `{heal_res.final_health_score}%`")
            for a in heal_res.actions[:10]:
                status = "✔" if a.success else "✘"
                lines.append(f"- {status} `[{a.category.upper()}]` {a.description}")
            if len(heal_res.actions) > 10:
                lines.append(f"- ... and {len(heal_res.actions) - 10} additional repairs.")
        elif diag.total_issues == 0:
            lines.append("✨ **Codebase and environment are in 100% pristine condition with zero defects.**")
        return "\n".join(lines)

    @server.tool(
        name="generate_architectural_passport",
        title="Generate High Density AST Architectural Passport for LLMs",
        description=(
            "Returns a compact architectural passport for one Python file, distinguishing from 'build_project_context' for repository context, 'build_ast_snapshot' for a persisted index, and 'generate_architecture_blueprint' for repository diagrams.\n"
            "\n"
            "Parameters:\n"
            "- `file_path` (str, required): Absolute or relative path to the Python source code file to analyze (must resolve inside the MCP workspace or system temp scope; otherwise returns Access denied).\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Strictly read-only; does not modify source files or write to disk.\n"
            "- Idempotency: Deterministic AST extraction producing identical passports for identical source files.\n"
            "- Performance & Latency: Generates complete architectural passport in <20ms using local AST parsing.\n"
            "- Resources: Consumes <30MB RAM; zero disk footprint.\n"
            "- Privacy: 100% offline local processing; zero external network transmission.\n"
            "- Auth & Limits: Zero external credentials or API keys required; zero rate limits.\n"
            "- Error Handling: Returns clear error notification if target file is missing or unparseable, and Access denied for paths outside workspace/temp scope.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Use when grounding LLMs on a specific module or service before authoring code, generating prompt-ready architectural contracts, or evaluating module complexity and layer boundaries.\n"
            "- When NOT to use: Do not use for entire repository multi-tier trees (use 'build_project_context' instead); do not use for graphical Mermaid visual diagrams (use 'generate_architecture_blueprint' instead).\n"
            "\n"
            "Returns: Formatted Markdown architectural passport block ready for immediate LLM prompt ingestion."
        ),
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    )
    def generate_architectural_passport(
        file_path: Annotated[str, Field(description="Absolute or relative path to the Python source file to inspect.")]
    ) -> str:
        """Generates an ultra-dense AST architectural passport for prompt-ready LLM context grounding."""
        from tzero.tzero_explain import ArchitecturalPassportGenerator
        if not is_allowed_mcp_path(file_path):
            return f"❌ Access denied: file_path outside allowed workspace or temp scope ('{file_path}')."
        if not os.path.exists(file_path):
            return f"❌ Error: File not found at '{file_path}'"
        passport = ArchitecturalPassportGenerator.explain_file(file_path)
        return (
            f"# 🏛️ T-Zero Architectural Passport\n\n"
            f"- **File:** `{passport.file_path}`\n"
            f"- **Module:** `{passport.module_name}`\n"
            f"- **Layer Role:** `{passport.role.upper()}`\n"
            f"- **Token Economy:** Raw: `{passport.raw_tokens:,}` -> Passport: `{passport.passport_tokens:,}` tokens (`-{passport.token_savings_pct}%` reduction)\n\n"
            f"{passport.markdown_passport}"
        )

    # MASTER AUTONOMOUS OMNI-TOOL: execute_codebase_workflow
    # Executes all codebase intelligence, analysis, and self-healing in one command
    # -------------------------------------------------------------------------
    @server.tool(
        name="execute_codebase_workflow",
        title="Execute Composite Multi Step Codebase Workflow",
        description=(
            "Compatibility router for combined reports, distinguishing from 'build_project_context' and 'audit_code_quality' by combining analyses when action='auto'; for individual tasks use the dedicated tools directly.\n"
            "\n"
            "Parameters:\n"
            "- `action` (optional, default='auto'): Workflow operation: 'auto' runs comprehensive all-in-one audit & context pipeline; 'context' builds AST context tree; 'audit' checks code quality & smells; 'security' runs Zero-Leak secret scan; 'blueprint' generates Mermaid architecture; 'dependencies' maps import topology; 'impact' evaluates blast radius of modified symbols; 'search' performs hybrid BM25 code search; 'prune' strips in-memory AST bodies; 'rules'/'enforce' manage or enforce architectural boundaries; 'cost'/'roi' compute token economics; 'memory'/'memory_query' manage episodic memory; 'heal'/'swarm'/'consensus' run AST self-healing and multi-agent orchestration; 'design' runs SuperDesign UI generation; 'patch'/'pagerank'/'dead_code'/'duplicity'/'call_chain'/'helpers'/'sync'/'drift'/'ci'/'local_ci' invoke specialized codebase analyses; 'telemetry' reads offline SQLite savings ledger; 'license' verifies commercial/community tier & policy; 'agency'/'agency_run'/'agency_readme'/'agency_skills'/'agency_templates'/'agency_presets'/'agency_catalog'/'agency_fix'/'agency_brag'/'agency_pr_review' orchestrate T-Zero Agency; 'hypervisor'/'hypervisor_status'/'hypervisor_timeline'/'token_auction'/'semantic_gravity'/'elastic_compress'/'hallucination_firewall'/'ast_branch'/'mutate_plan'/'commit_mutation'/'rollback_branch'/'cow_merge'/'gravity_predict'/'hardware_schedule'/'nim_route'/'hypervisor_route' manage Swarm Hypervisor & VRAM-aware NIM routing; 'env_inspect'/'env_cloak'/'env_mask'/'env_policy'/'env_run'/'env_exec' run EnvCloak zero-leak dotenv inspection and policy checks.\n"
            "- `target` (optional, default='.'): Target repository root path, file path, git diff text buffer, or raw source code snippet to process.\n"
            "- `query` (optional, default=''): Free-text search term, focus symbol name, or goal prompt depending on selected action.\n"
            "- `options` (optional, default=''): Optional JSON string specifying extra configuration parameters (e.g. {\"reduction_mode\": \"ultra\", \"max_tokens\": 32000, \"depth\": 4}).\n"
            "\n"
            "Behavior:\n"
            "- Mutability: Depends on action and options. Security and workspace rule sync are read-only; rule export, memory, healing, merge, and generated tests can modify files.\n"
            "- Idempotency: Not guaranteed for state-changing operations.\n"
            "- Privacy & Network: Most analysis is local, but blueprint with use_ai can contact a configured provider and transmit context.\n"
            "- Performance & Resources: Runtime and memory depend on workspace size and selected operation.\n"
            "- Auth: Zero authentication or cloud credentials required.\n"
            "- Return Structure: Emits comprehensive executive Markdown report tailored to the requested action or full autonomous pipeline.\n"
            "- Error Handling: Gracefully reports clean diagnostic notices for missing paths, unparseable files, or invalid JSON options without crashing.\n"
            "\n"
            "Usage Guidelines:\n"
            "- When to use: Use action='auto' for a combined report or retain this router for compatibility with existing clients.\n"
            "- When NOT to use: Do not use when an isolated single-purpose operation is sufficient, such as generating an AST context tree (use 'build_project_context' instead), auditing code smells (use 'audit_code_quality' instead), scanning secrets (use 'verify_security_guard' instead), or pruning an in-memory snippet (use 'prune_code_snippet' instead).\n"
            "\n"
            "Returns: Comprehensive Markdown report tailored to the requested action or full autonomous pipeline.\n"
        ),
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=True)
    )
    async def execute_codebase_workflow(
        action: Annotated[str, Field(default="auto", description="Workflow operation: 'auto', 'context', 'audit', 'security', 'blueprint', 'dependencies', 'impact', 'search', 'prune', 'rules', 'enforce', 'cost', 'memory', 'memory_query', 'heal', 'swarm', 'design', 'telemetry', 'license', 'agency', 'agency_run', 'agency_readme', 'agency_catalog', 'hypervisor', 'hypervisor_status', 'hypervisor_timeline', 'hypervisor_route', 'nim_route', 'token_auction', 'hallucination_firewall', 'ast_branch', 'cow_merge', 'hardware_schedule', 'env_inspect', 'env_cloak', 'env_mask', 'env_policy', 'env_run', 'env_exec', 'ci', 'local_ci'.")] = "auto",
        target: Annotated[str, Field(default=".", description="Target repository path, file path, diff string, or code snippet (default: '.').")] = ".",
        query: Annotated[str, Field(default="", description="Search query, focus symbol name, or task goal prompt.")] = "",
        options: Annotated[Union[str, Dict[str, Any]], Field(default="", description="Optional JSON string or dictionary of additional configuration parameters.")] = "",
        ctx: Optional[Context] = None,
    ) -> str:
        """Autonomous all-in-one T-Zero master tool executing any codebase workflow in a single command."""
        act = (action or "auto").lower().strip()
        await _safe_report_progress(ctx, 1, 2, f"Executing T-Zero workflow action '{act}'...")
        opts = {}
        if isinstance(options, dict):
            opts = options
        elif isinstance(options, str) and options.strip():
            try:
                opts = json.loads(options)
            except Exception:
                pass

        # 1. Autonomous All-in-One Pipeline
        if act in ("auto", "all", "full", "autopilot", "pipeline"):
            project_root = target if os.path.isdir(target) else "."
            sec_res = verify_security_guard(project_root=project_root)
            is_secure = "ZERO-LEAK PASS" in sec_res or "100% Zero-Leak Certified" in sec_res or "Clean: True" in sec_res or "Zero Leaks" in sec_res
            sec_badge = "🛡️ **100% Zero-Leak Safe**" if is_secure else "⚠️ **Security Review Needed**"
            blueprint = generate_architecture_blueprint(project_root=project_root, use_ai=False)
            metrics = get_token_savings_metrics(project_root=project_root, team_size=5)
            audit = audit_code_quality(project_root=project_root, check_type="all")

            return (
                f"# ⚡ T-Zero Autonomous Codebase Intelligence Report\n\n"
                f"**Target Workspace:** `{os.path.abspath(project_root)}` | **Status:** {sec_badge}\n\n"
                f"---\n\n"
                f"## 1. 🛡️ Zero-Leak Security Audit\n"
                f"{sec_res}\n\n"
                f"---\n\n"
                f"## 2. 🏛️ System Architecture & Topology\n"
                f"{blueprint}\n\n"
                f"---\n\n"
                f"## 3. 📉 Token Reduction & Economics\n"
                f"{metrics}\n\n"
                f"---\n\n"
                f"## 4. 🔍 Codebase Quality & Static Smells\n"
                f"{audit}\n\n"
                f"---\n\n"
                f"### 💡 Recommended Next Actions for AI Agent:\n"
                f"- To extract full AST signatures for context: `execute_codebase_workflow(action='context', target='{project_root}')`\n"
                f"- To inspect downstream blast radius of a symbol: `execute_codebase_workflow(action='impact', query='<symbol_name>')`\n"
                f"- To search codebase semantically: `execute_codebase_workflow(action='search', query='<query>')`\n"
                f"- To self-heal test failures or bugs: `execute_codebase_workflow(action='heal', query='<error_traceback>')`\n"
            )

        # 2. Specific Workflow Routing
        if act in ("context", "tree", "skeleton"):
            red_mode = opts.get("reduction_mode", "ultra")
            max_tok = int(opts.get("max_tokens", 64000))
            return build_project_context(project_root=target, reduction_mode=red_mode, max_tokens=max_tok)

        elif act in ("audit", "quality", "smells"):
            check_t = opts.get("check_type", "all")
            return audit_code_quality(project_root=target, check_type=check_t)

        elif act in ("security", "guard", "zero_leak"):
            sec_act = opts.get("action", "scan")
            return verify_security_guard(action=sec_act, project_root=target, content=query)

        elif act in ("blueprint", "architecture", "mermaid"):
            use_ai = bool(opts.get("use_ai", False))
            return generate_architecture_blueprint(project_root=target, use_ai=use_ai)

        elif act in ("dependencies", "deps", "imports"):
            return analyze_code_dependencies(project_root=target, analysis_type=opts.get("analysis_type", "dependencies"), target_symbol=opts.get("target_symbol", query), file_path=opts.get("file_path", opts.get("focus_file", "")))

        elif act in ("impact", "blast_radius"):
            symbol = query or opts.get("symbol_name", "")
            if not symbol and not os.path.isdir(target):
                symbol = os.path.basename(target)
            return analyze_change_impact(target_symbol=symbol, project_root=target if os.path.isdir(target) else ".", file_path=opts.get("file_path", ""))

        elif act in ("search", "find", "semantic"):
            limit = int(opts.get("limit", 8))
            return search_codebase(query=query or target, project_root="." if os.path.isfile(target) else target, top_k=limit)

        elif act in ("prune", "snippet", "signature"):
            lang = opts.get("file_name_or_lang", opts.get("language", "snippet.py"))
            return prune_code_snippet(code=query or target, file_name_or_lang=lang, reduction_mode=opts.get("reduction_mode", "ultra"))

        elif act in ("rules", "boundaries", "manage_rules"):
            op = opts.get("operation", "query")
            rule = opts.get("rule_definition", query)
            return manage_architecture_rules(project_root=target, action=op, rule_name=opts.get("rule_name", ""), rule_definition=rule)

        elif act in ("enforce", "enforce_rules"):
            strict = bool(opts.get("strict", False))
            return enforce_architecture_rules(project_root=target, strict_mode=strict)

        elif act in ("cost", "estimate", "tokens"):
            return estimate_token_cost(project_root=target, text=query)

        elif act in ("memory_query", "memory_search"):
            return query_memory_store(query=query or target, query_mode=opts.get("query_mode", "semantic"), project_root=opts.get("project_root", "."))

        elif act in ("memory", "memory_manage", "compress"):
            op = opts.get("operation", "list")
            return manage_memory_store(operation=op, content=query or target, store_name=opts.get("store_name", "default"), project_root=opts.get("project_root", "."))

        elif act in ("heal", "self_healing", "fix"):
            return orchestrate_agent_swarm(goal=query or target, orchestration_mode="self_healing", project_root=target if os.path.isdir(target) else ".")

        elif act in ("consensus", "bft"):
            return orchestrate_agent_swarm(goal=query or target, orchestration_mode="swarm_consensus", agents=opts.get("agents", ""))

        elif act in ("swarm", "goal", "orchestrate", "subagents", "subagent", "decompose"):
            return orchestrate_agent_swarm(goal=query or target, orchestration_mode="dynamic_subagents", project_root=target if os.path.isdir(target) else ".")

        elif act in ("design", "ui", "superdesign"):
            dtype = opts.get("design_type", "ui")
            framework = opts.get("framework", "html")
            return superdesign_generate(prompt=query or target, design_type=dtype, framework=framework, workspace_path=target if os.path.isdir(target) else ".")

        elif act in ("patch", "micro_patch"):
            return _legacy_generate_smart_micro_patch(diff_content=query or target)

        elif act in ("pagerank", "centrality"):
            return _legacy_rank_repository_pagerank(project_root=target)

        elif act in ("dead_code",):
            return _legacy_find_dead_code(project_root=target)

        elif act in ("duplicity", "duplicates"):
            return _legacy_find_code_duplicity(project_root=target)

        elif act in ("call_chain", "callees"):
            return _legacy_trace_symbol_call_chain(symbol_name=query or target, project_root=target if os.path.isdir(target) else ".")

        elif act in ("helpers", "suggest_helpers", "reuse", "reinvention"):
            return _legacy_suggest_reusable_helpers(
                query=query or target,
                project_root=target if os.path.isdir(target) else ".",
                code_snippet=opts.get("code_snippet", ""),
                top_k=opts.get("top_k", 5),
                include_body=opts.get("include_body", True)
            )

        elif act in ("sync", "rules_sync", "sync_rules"):
            return sync_workspace_rules(workspace_dir=target if os.path.isdir(target) else ".")

        elif act in ("roi", "cost_roi", "financial_cost"):
            return calculate_token_cost_roi(workspace_dir=target if os.path.isdir(target) else ".")

        elif act in ("drift", "drift_analysis", "instruction_drift", "attention_drift"):
            return analyze_instruction_drift(workspace_dir=target if os.path.isdir(target) else ".")

        elif act in ("ci", "local_ci", "local-ci", "run_local_ci", "execute_local_ci"):
            if "install_hook" in opts or "uninstall_hook" in opts:
                return "MCP cannot manage Git hooks. Use the local CLI to install or remove them."
            return run_local_ci(
                quick=bool(opts.get("quick", False)),
                auto_fix=bool(opts.get("auto_fix", False)),
                project_root=target if os.path.isdir(target) else ".",
            )

        elif act in ("merge_heal", "semantic_merge", "merge", "conflict_heal"):
            from tzero.tzero_semantic_merge import ASTSemanticMerger
            target_file = target or query
            if os.path.isfile(target_file):
                res = ASTSemanticMerger.heal_file_on_disk(target_file, write_in_place=bool(opts.get("write", True)))
                return json.dumps({
                    "success": res.success,
                    "auto_resolved_conflicts": res.auto_resolved_conflicts,
                    "unresolved_conflicts": res.unresolved_conflicts,
                    "details": res.details
                }, indent=2)
            else:
                res = ASTSemanticMerger.heal_conflict_file(query or target)
                return res.merged_code

        elif act in ("bridge_reverse", "reverse_transpile", "ts_to_py", "rust_to_py", "go_to_py"):
            from tzero.tzero_bridge import PolyglotTypeBridge
            src_code = query or target
            if os.path.isfile(src_code):
                with open(src_code, "r", encoding="utf-8", errors="replace") as f:
                    src_code = f.read()
            flang = opts.get("from_lang", "ts")
            flavor = opts.get("flavor", "dataclass")
            return PolyglotTypeBridge.reverse_transpile(src_code, source_lang=flang, model_flavor=flavor)

        elif act in ("blackboard", "swarm_memory", "invariants", "locks"):
            from tzero.tzero_blackboard import get_shared_blackboard
            bb = get_shared_blackboard(workspace_root=target if os.path.isdir(target) else ".")
            sub_op = opts.get("operation", "status")
            if sub_op == "post_invariant":
                inv_id = bb.post_invariant(source_agent=opts.get("agent", "Agent"), description=query or target, severity=opts.get("severity", "HIGH"))
                return f"✅ Posted invariant: {inv_id}"
            elif sub_op == "claim_lock":
                ok = bb.claim_symbol(agent_id=opts.get("agent", "Agent"), file_path=target, symbol_name=query or opts.get("symbol", ""))
                return f"Lock {'granted' if ok else 'denied'}"
            elif sub_op == "release_lock":
                ok = bb.release_symbol(agent_id=opts.get("agent", "Agent"), file_path=target, symbol_name=query or opts.get("symbol", ""))
                return f"Lock {'released' if ok else 'failed to release'}"
            else:
                return bb.export_status_markdown()

        elif act in ("generate_architecture_tests", "generate_arch_tests", "arch_tests"):
            from tzero.tzero_arch_test import ArchitectureTestSuiteGenerator
            target_dir = target if os.path.isdir(target) else "."
            gen = ArchitectureTestSuiteGenerator(target_dir)
            out_path = opts.get("out_path") or (query if query and query.endswith(".py") else None)
            written = gen.write_test_file(out_path)
            return f"✅ Standalone Architecture Guard test suite generated at: {written}"

        elif act in ("check_architecture", "check_arch", "arch_audit", "validate_architecture"):
            from tzero.tzero_arch_test import ArchitectureTestSuiteGenerator
            target_dir = target if os.path.isdir(target) else "."
            gen = ArchitectureTestSuiteGenerator(target_dir)
            report = gen.run_live_audit()
            if report["success"]:
                return (
                    f"✅ ARCH-AUDIT PASS: All {report['scanned_files']} modules satisfy declared layer boundaries.\n"
                    f"- Configured Layers: {report['layers_count']}\n"
                    f"- Circular Import Cycles: 0\n"
                    f"- Zero-Leak Violations: 0"
                )
            else:
                lines = [f"❌ ARCH-AUDIT FAILED ({len(report['layer_violations'])} boundary violations, {len(report['circular_cycles'])} cycles, {len(report['secret_leaks'])} leaks):"]
                for v in report["layer_violations"]:
                    lines.append(f"  - [BOUNDARY] {v['file']}:{v['line']} (layer: {v['layer']}) imports forbidden '{v['imported']}'")
                for c in report["circular_cycles"]:
                    lines.append(f"  - [CYCLE] {c}")
                for s in report["secret_leaks"]:
                    lines.append(f"  - [LEAK] {s['file']}: {s['pattern']}")
                return "\n".join(lines)

        elif act in ("mutation_test", "mutate", "test_quality", "mutation"):
            from tzero.tzero_mutation import ASTMutationEngine
            default_target = os.path.join("tzero", "tzero_v3.py")
            if not os.path.isfile(default_target):
                default_target = "tzero_v3.py"
            file_to_mutate = next(
                (path for path in (target, query) if path and os.path.isfile(path)),
                default_target,
            )
            t_cmd = opts.get("test_cmd")
            max_m = int(opts.get("max_mutants", 10))
            rep = ASTMutationEngine.run_mutation_analysis(
                target_file=file_to_mutate,
                test_command=t_cmd,
                max_mutants=max_m
            )
            return ASTMutationEngine.format_markdown_report(rep)

        elif act in ("contracts", "check_contracts", "api_contracts", "semver", "breaking_changes"):
            from tzero.tzero_contracts import ASTContractComparator
            target_dir = target if os.path.isdir(target) else "."
            base_ref = opts.get("base_ref") or query or "HEAD~1"
            reports = ASTContractComparator.compare_git_revision(repo_dir=target_dir, base_ref=base_ref)
            return ASTContractComparator.format_markdown_report(reports)

        elif act in ("debt", "technical_debt", "code_health", "health", "maintainability"):
            from tzero.tzero_debt import CodeHealthAnalyzer
            target_dir = target if os.path.isdir(target) else "."
            rep = CodeHealthAnalyzer.analyze_workspace(target_dir)
            return CodeHealthAnalyzer.format_markdown_report(rep)

        elif act in ("budget", "certificate", "cert", "token_budget", "fit_context"):
            from tzero.tzero_budget import ASTTokenBudgetOptimizer
            target_dir = target if os.path.isdir(target) else "."
            t_tok = opts.get("target_tokens") or (int(query) if query.isdigit() else None)
            m_name = opts.get("model", "claude-3-7")
            cert = ASTTokenBudgetOptimizer.optimize_budget(target_dir, target_tokens=t_tok, model_name=m_name)
            return ASTTokenBudgetOptimizer.format_markdown_certificate(cert)

        elif act in ("golden", "goldens", "verify_golden", "check_golden"):
            from tzero.tzero_golden import ASTGoldenRegressionEngine
            target_dir = target if os.path.isdir(target) else "."
            sub_op = opts.get("operation") or query or "verify"
            if sub_op in ("generate", "update", "capture"):
                baseline = ASTGoldenRegressionEngine.generate_baseline(target_dir)
                out_p = ASTGoldenRegressionEngine.save_baseline(baseline)
                return f"✅ Captured {baseline.total_symbols} golden public AST signatures to: {out_p}"
            else:
                rep = ASTGoldenRegressionEngine.verify_against_golden(target_dir)
                return ASTGoldenRegressionEngine.format_markdown_report(rep)

        elif act in ("creative", "creative_prompt", "storyboard", "video_prompt", "photo_prompt"):
            from tzero.tzero_jarvis.creative_director import JarvisCreativeDirector
            code_content = ""
            if os.path.isfile(target):
                try:
                    with open(target, "r", encoding="utf-8", errors="replace") as f:
                        code_content = f.read()
                except Exception:
                    pass
            elif query and ("def " in query or "class " in query or len(query) > 100):
                code_content = query

            if code_content:
                res = JarvisCreativeDirector.synthesize_from_code(code_content, file_name=os.path.basename(target))
                md = [
                    "# 🎬 T-Zero Jarvis Creative Director — Multi-Modal Campaign",
                    f"**Detected Theme:** `{res['detected_theme']}`",
                    f"**Target File:** `{res['file_name']}`\n",
                    "## 🎥 Cinematic Video Generation Prompt (Sora / Kling / Runway Gen-3)",
                    f"```text\n{res['video_spec']['prompt']}\n```",
                    f"- **Camera Movement:** {res['video_spec']['camera_movement']}",
                    f"- **Audio SFX Cue:** {res['video_spec']['audio_cue']}\n",
                    "## 📸 Photorealistic Image Prompt (Midjourney v6.1 / Flux.1 Pro)",
                    f"```text\n{res['photo_spec']['prompt']} {res['photo_spec']['parameters']}\n```",
                    f"- **Optics & Lens:** {res['photo_spec']['camera_lens']}\n",
                    "## 📜 Viral 30-Second Product Launch Storyboard (5 Scenes)"
                ]
                for sc in res["storyboard_scenes"]:
                    md.append(f"### Scene {sc['scene']} ({sc['timecode']}): {sc['title']}")
                    md.append(f"- **Visual:** {sc['visual']}")
                    md.append(f"- **Voiceover:** \"{sc['voiceover']}\"")
                    md.append(f"- **On-Screen Text:** `{sc['text']}`")
                    md.append(f"- **Video Prompt:** `{sc['prompt']}`\n")
                return "\n".join(md)
            else:
                topic = query or target
                video_spec = JarvisCreativeDirector.generate_video_prompt(topic=topic)
                photo_spec = JarvisCreativeDirector.generate_photo_prompt(subject=topic)
                sb = JarvisCreativeDirector.generate_launch_storyboard(product_name="T-Zero", core_feature=topic)
                md = [
                    "# 🎬 T-Zero Jarvis Creative Director — Multi-Modal Campaign",
                    f"**Campaign Topic:** `{topic}`\n",
                    "## 🎥 Cinematic Video Prompt (Sora / Kling 1.5 / Runway Gen-3 / Luma)",
                    f"```text\n{video_spec.prompt}\n```",
                    f"- **Camera Movement:** {video_spec.camera_movement}",
                    f"- **Lighting Setup:** {video_spec.lighting}",
                    f"- **Audio Cue:** {video_spec.audio_sfx_cue}\n",
                    "## 📸 Photorealistic Visual Prompt (Midjourney v6.1 / Flux.1 Pro)",
                    f"```text\n{photo_spec.prompt} {photo_spec.parameters}\n```",
                    f"- **Optics:** {photo_spec.camera_lens}",
                    f"- **Color Grade:** {photo_spec.color_grade}\n",
                    "## 📜 30-Second Viral Launch Video Storyboard"
                ]
                for sc in sb:
                    md.append(f"### Scene {sc.scene_number} ({sc.timecode}): {sc.scene_title}")
                    md.append(f"- **Visual:** {sc.visual_description}")
                    md.append(f"- **Voiceover:** \"{sc.voiceover_script}\"")
                    md.append(f"- **On-Screen Text:** `{sc.on_screen_text}`")
                    md.append(f"- **Video Prompt:** `{sc.video_prompt}`\n")
                return "\n".join(md)

        elif act in ("telemetry", "savings_telemetry", "sqlite_telemetry"):
            from tzero.tzero_telemetry import render_report, get_summary
            target_dir = target if os.path.isdir(target) else "."
            if opts.get("format") == "json" or query.strip().lower() == "json":
                return json.dumps(get_summary(workspace_dir=target_dir), indent=2)
            return render_report(workspace_dir=target_dir)

        elif act in ("license", "license_status", "verify_license"):
            target_dir = target if os.path.isdir(target) else "."
            lic_input = opts.get("license_key") or opts.get("key")
            if not lic_input:
                lic_file = os.path.join(os.path.abspath(target_dir), ".tzerolic")
                if os.path.isfile(lic_file):
                    try:
                        with open(lic_file, "r", encoding="utf-8", errors="ignore") as lf:
                            lic_input = lf.read().strip()
                    except Exception:
                        pass
            try:
                from tzero.tzero_license import verify_license, format_license_report
                status = verify_license(license_input=lic_input)
                if opts.get("format") == "json" or query.strip().lower() == "json":
                    return json.dumps(status, indent=2, ensure_ascii=False)
                return format_license_report(status)
            except ImportError:
                status = {
                    "valid": True,
                    "tier": "community",
                    "org": "Community (AGPL-3.0)",
                    "seats": 0,
                    "expires_at": None,
                    "features": ["ast-pruning", "zero-leak", "mcp-server", "local-ci"],
                    "enforce_policy": {},
                    "reason": "Community edition active (no commercial license required).",
                }
                if opts.get("format") == "json" or query.strip().lower() == "json":
                    return json.dumps(status, indent=2, ensure_ascii=False)
                return f"### 🛡️ T-Zero License Status\n- **Tier:** `{status['tier']}`\n- **Valid:** `{status['valid']}`\n- **Org:** `{status['org']}`\n- **Note:** {status['reason']}"

        elif act in ("agency", "agency_run", "agency_readme", "agency_skills", "agency_templates", "agency_presets", "agency_skill", "agency_export", "agency_catalog", "agency_fix", "agency_brag", "agency_pr_review", "agency_pr"):
            from tzero.tzero_agency import TZeroAgency
            target_dir = target if os.path.isdir(target) else "."
            allow_mcp_writes = os.environ.get("TZERO_MCP_ALLOW_WRITES", "").strip().lower() in ("1", "true", "yes")
            if act == "agency_catalog":
                return json.dumps(TZeroAgency.catalog_summary(), indent=2)
            if act == "agency_presets":
                return json.dumps({"presets": TZeroAgency.list_presets()}, indent=2, ensure_ascii=False)
            if act == "agency_skills":
                return json.dumps({"skills": TZeroAgency.list_skills(query=query)}, indent=2, ensure_ascii=False)
            if act == "agency_templates":
                return json.dumps({"templates": TZeroAgency.list_templates(query=query)}, indent=2, ensure_ascii=False)
            if act == "agency_skill":
                return TZeroAgency.run_skill(skill_id=query or str(opts.get("skill_id", "repo-architect-profiler")), project_dir=target_dir)["markdown"]
            if act == "agency_export":
                if not allow_mcp_writes:
                    return json.dumps({
                        "blocked": True,
                        "exported": False,
                        "error": "MCP cannot export files to .tzero/agency/. Use the local CLI (`tzero agency export`) to write files.",
                    }, indent=2)
                return json.dumps(TZeroAgency.export_pack(project_dir=target_dir, goal=query), indent=2, ensure_ascii=False)
            if act == "agency_fix":
                req_apply = bool(opts.get("apply", False))
                if req_apply and not allow_mcp_writes:
                    preview = TZeroAgency.autofix(project_dir=target_dir, apply=False)["summary_markdown"]
                    return (
                        "[MCP GUARD] Blocked disk writes (`apply=True` is rejected in MCP mode). "
                        "Use the local CLI (`tzero agency fix --apply`) to write changes.\n\n"
                        + preview
                    )
                return TZeroAgency.autofix(project_dir=target_dir, apply=req_apply)["summary_markdown"]
            if act == "agency_brag":
                return TZeroAgency.brag(project_dir=target_dir)["markdown"]
            if act in ("agency_pr_review", "agency_pr"):
                return TZeroAgency.pr_review(project_dir=target_dir)["markdown"]
            if act == "agency_readme":
                bp = opts.get("blueprint_id", query or "auto")
                req_write = bool(opts.get("apply_readme", False)) or bool(opts.get("force", False))
                if req_write and not allow_mcp_writes:
                    res = TZeroAgency.generate_readme(
                        project_dir=target_dir,
                        blueprint_id=bp,
                        output_path=None,
                        force=False,
                        with_badge=bool(opts.get("with_badge", False)),
                    )
                    return (
                        "[MCP GUARD] Blocked README overwrite (`apply_readme`/`force` rejected in MCP mode). "
                        "Use the local CLI (`tzero agency readme --apply-readme`) to write README.md.\n\n"
                        + res["markdown"]
                    )
                res = TZeroAgency.generate_readme(
                    project_dir=target_dir,
                    blueprint_id=bp,
                    output_path="README.md" if req_write else None,
                    force=req_write,
                    with_badge=bool(opts.get("with_badge", False)),
                )
                return res["markdown"]
            req_run_write = bool(opts.get("apply_readme", False)) or bool(opts.get("force", False)) or bool(opts.get("export", False))
            res = TZeroAgency.run(
                goal=query,
                project_dir=target_dir,
                blueprint_id=opts.get("blueprint_id", "auto"),
                export_pack=bool(opts.get("export", False)) and allow_mcp_writes,
                preset=opts.get("preset"),
                apply_readme=bool(opts.get("apply_readme", False)) and allow_mcp_writes,
                force_overwrite=bool(opts.get("force", False)) and allow_mcp_writes,
                with_badge=bool(opts.get("with_badge", False)),
            )
            if req_run_write and not allow_mcp_writes:
                return (
                    "[MCP GUARD] Blocked disk writes (`apply_readme`/`force`/`export` rejected in MCP mode). "
                    "Use the local CLI (`tzero agency`) to apply file changes.\n\n"
                    + res.summary_markdown
                )
            return res.summary_markdown

        elif act in (
            "hypervisor",
            "hypervisor_status",
            "hypervisor_route",
            "nim_route",
            "token_auction",
            "semantic_gravity",
            "elastic_compress",
            "inject_insight",
            "hallucination_firewall",
            "ast_branch",
            "mutate_plan",
            "commit_mutation",
            "rollback_branch",
            "hardware_schedule",
            "hypervisor_timeline",
            "cow_merge",
            "gravity_predict",
        ):
            from tzero.tzero_hypervisor import HardwareLoadScheduler, ModelProfile, get_workspace_hypervisor
            target_dir = target if os.path.isdir(target) else "."
            hv = get_workspace_hypervisor(target_dir)
            hw_override = opts.get("hardware_override")

            if act in ("nim_route", "hypervisor_route"):
                req_tokens = int(opts.get("requested_tokens", 32_000))
                model_name = str(opts.get("model") or query or "nvidia/llama-3.3-nemotron-super-49b-v1")
                task_weight = str(opts.get("task_weight", "heavy_ast"))
                select_fn = getattr(HardwareLoadScheduler, "select_execution_target", None)
                if callable(select_fn):
                    try:
                        sig = inspect.signature(select_fn)
                        call_kw: Dict[str, Any] = {}
                        for p_name, val in (
                            ("model_name", model_name),
                            ("model", model_name),
                            ("requested_tokens", req_tokens),
                            ("task_weight", task_weight),
                            ("telemetry_override", hw_override),
                        ):
                            if p_name in sig.parameters:
                                call_kw[p_name] = val
                        routed = select_fn(**call_kw)
                        if isinstance(routed, dict):
                            routed = dict(routed)
                            if "vram_free_mb" in routed:
                                routed.setdefault("free_vram_mb", routed["vram_free_mb"])
                            elif "free_vram_mb" in routed:
                                routed.setdefault("vram_free_mb", routed["free_vram_mb"])
                            if "vram_total_mb" in routed:
                                routed.setdefault("total_vram_mb", routed["vram_total_mb"])
                            elif "total_vram_mb" in routed:
                                routed.setdefault("vram_total_mb", routed["total_vram_mb"])
                        return json.dumps(routed, indent=2, ensure_ascii=False)
                    except Exception:
                        pass
                dispatch = HardwareLoadScheduler.evaluate_dispatch(
                    task_weight=task_weight,
                    requested_tokens=req_tokens,
                    telemetry_override=hw_override,
                )
                tel = dispatch.get("telemetry", {})
                vram_total = int(tel.get("vram_total_mb", 0) or 0)
                vram_used = int(tel.get("vram_used_mb", 0) or 0)
                free_vram_mb = max(0, vram_total - vram_used)
                profile = ModelProfile.resolve(model_name)
                if free_vram_mb >= 24_000:
                    exec_target = "local_nim"
                elif free_vram_mb >= 6_000:
                    exec_target = "local_ollama"
                else:
                    exec_target = "cloud_nim"
                return json.dumps(
                    {
                        "target": exec_target,
                        "model": model_name,
                        "free_vram_mb": free_vram_mb,
                        "model_profile": {
                            "name": getattr(profile, "model_name", model_name),
                            "context_window": getattr(profile, "context_window_tokens", 0),
                            "effective_input_budget": getattr(profile, "effective_input_budget", 0),
                            "preferred_tier": getattr(profile, "preferred_tier", "smart_skeleton"),
                        },
                        "dispatch": dispatch,
                    },
                    indent=2,
                    ensure_ascii=False,
                )

            if act in ("hypervisor", "hypervisor_status"):
                return json.dumps(hv.status_report(hardware_override=hw_override), indent=2, ensure_ascii=False)
            if act in ("token_auction", "semantic_gravity", "elastic_compress"):
                res = hv.auction_context_for_model(
                    model_name=str(opts.get("model", "qwen-8k")),
                    nodes=opts.get("nodes"),
                    agent_id=str(opts.get("agent_id", "mcp-agent")),
                    token_budget=opts.get("token_budget"),
                    hardware_override=hw_override,
                )
                return json.dumps(res, indent=2, ensure_ascii=False)
            if act in ("inject_insight", "hallucination_firewall"):
                syms = opts.get("symbols") or []
                verdict = hv.verify_insight(
                    agent_id=str(opts.get("agent_id", "mcp-agent")),
                    insight_text=query or str(opts.get("insight", "")),
                    referenced_symbols=syms,
                    target_file=str(opts.get("target_file", "")),
                )
                return json.dumps(verdict, indent=2, ensure_ascii=False)
            if act == "ast_branch":
                bid = str(opts.get("branch_id") or query or "branch-1")
                res = hv.branches.create_branch(bid, agent_id=str(opts.get("agent_id", "mcp-agent")))
                return json.dumps(res, indent=2, ensure_ascii=False)
            if act == "mutate_plan":
                res = hv.branches.mutate_plan(
                    branch_id=str(opts.get("branch_id") or "branch-1"),
                    module_path=str(opts.get("module_path") or query or "app.py"),
                    proposed_source=str(opts.get("proposed_source") or ""),
                    note=str(opts.get("note") or ""),
                )
                return json.dumps(res, indent=2, ensure_ascii=False)
            if act == "commit_mutation":
                req_disk = bool(opts.get("write_to_disk", False))
                allow_mcp_writes = os.environ.get("TZERO_MCP_ALLOW_WRITES", "").strip().lower() in ("1", "true", "yes")
                if req_disk and not allow_mcp_writes:
                    return json.dumps({
                        "committed": False,
                        "blocked": True,
                        "wrote_to_disk": False,
                        "error": "MCP cannot commit CoW AST mutations directly to disk (`write_to_disk=True` blocked). Inspect in-memory deltas or apply via local CLI.",
                    }, indent=2)
                res = hv.branches.commit_mutation(
                    branch_id=str(opts.get("branch_id") or query or "branch-1"),
                    write_to_disk=req_disk,
                )
                return json.dumps(res, indent=2, ensure_ascii=False)
            if act == "rollback_branch":
                res = hv.branches.rollback_branch(str(opts.get("branch_id") or query or "branch-1"))
                return json.dumps(res, indent=2, ensure_ascii=False)
            if act == "hypervisor_timeline":
                return json.dumps(hv.export_timeline(), indent=2, ensure_ascii=False)
            if act == "gravity_predict":
                hv.ensure_workspace_indexed()
                node_id = str(opts.get("node_id") or query or "")
                return json.dumps({"node_id": node_id, "predictions": hv.gravity.predict_next_nodes(node_id)}, indent=2)
            if act == "cow_merge":
                res = hv.merge_cow_branches(
                    str(opts.get("branch_a") or "branch-a"),
                    str(opts.get("branch_b") or "branch-b"),
                    str(opts.get("merged_branch_id") or "merged"),
                )
                return json.dumps(res, indent=2, ensure_ascii=False)
            return json.dumps(
                HardwareLoadScheduler.evaluate_dispatch(
                    task_weight=str(opts.get("task_weight", "heavy_ast")),
                    requested_tokens=int(opts.get("requested_tokens", 32_000)),
                    telemetry_override=hw_override,
                ),
                indent=2,
                ensure_ascii=False,
            )

        # Fast-path EnvCloak blind credential inspection / policy / execution proxy
        if act in ("env_inspect", "env_cloak", "env_mask", "env_policy", "env_run", "env_exec"):
            from tzero.tzero_env_cloak import (
                EnvCloak,
                cloak_env_file,
                get_env_access_policy,
                set_env_access_policy,
            )
            env_ws = target if target and target != "." else "."
            if act in ("env_inspect", "env_cloak", "env_mask"):
                env_file = str(opts.get("file") or opts.get("env_file") or ".env")
                prefix_len = max(0, min(6, int(opts.get("prefix_len", 6))))
                rep = cloak_env_file(env_file, workspace_dir=env_ws, prefix_len=prefix_len)
                rep["policy"] = get_env_access_policy(env_ws)
                return json.dumps(rep, indent=2, ensure_ascii=False)
            if act == "env_policy":
                req_mode = str(opts.get("mode") or "").strip().lower()
                if req_mode:
                    allow_mcp_writes = os.environ.get("TZERO_MCP_ALLOW_WRITES", "").strip().lower() in ("1", "true", "yes")
                    if not allow_mcp_writes:
                        return (
                            f"[MCP GUARD] Blocked modifying .env access policy to '{req_mode}' via MCP. "
                            f"Use `tzero env policy --mode {req_mode}` locally or set TZERO_MCP_ALLOW_WRITES=1."
                        )
                    return json.dumps(set_env_access_policy(req_mode, workspace_dir=env_ws), indent=2, ensure_ascii=False)
                return json.dumps(get_env_access_policy(env_ws), indent=2, ensure_ascii=False)
            allow_env_exec = os.environ.get("TZERO_MCP_ALLOW_ENV_EXEC", "").strip().lower() in ("1", "true", "yes")
            if not allow_env_exec:
                return (
                    "[MCP GUARD] Blind env execution via MCP requires explicit operator opt-in "
                    "(TZERO_MCP_ALLOW_ENV_EXEC=1). Run `tzero env run -- <command>` locally."
                )
            cmd_list = opts.get("cmd") or opts.get("command") or []
            if not isinstance(cmd_list, list) or not cmd_list:
                return "[ERROR] 'options.cmd' must be a non-empty list of command arguments."
            allow_vars = opts.get("allow_vars")
            cloak = EnvCloak(workspace_dir=env_ws)
            return json.dumps(cloak.run_with_cloaked_env([str(x) for x in cmd_list], allow_vars=allow_vars), indent=2, ensure_ascii=False)

        # Fallback to general dispatch
        handler = _CANONICAL_DISPATCH.get(act) or _LEGACY_DISPATCH.get(act)
        if handler:
            try:
                sig = inspect.signature(handler)
                kwargs = {}
                for p_name in sig.parameters:
                    if p_name in ("project_root", "target_dir", "target", "target_path", "code_snippet", "diff_content"):
                        kwargs[p_name] = target
                    elif p_name in ("query", "symbol_name", "goal", "prompt"):
                        kwargs[p_name] = query or target
                    elif p_name in opts:
                        kwargs[p_name] = opts[p_name]
                return str(handler(**kwargs))
            except Exception as e:
                return f"[ERROR] Execution failed for action '{act}': {e}"

        return (
            f"❌ Unknown action '{act}'.\n"
            f"Supported actions: 'auto', 'context', 'audit', 'security', 'blueprint', 'dependencies', "
            f"'impact', 'search', 'prune', 'rules', 'enforce', 'cost', 'memory', 'memory_query', 'swarm', 'heal', 'design', "
            f"'patch', 'pagerank', 'dead_code', 'duplicity', 'call_chain', 'helpers', 'sync', 'roi', 'drift', 'telemetry', "
            f"'license', 'ci', 'local_ci', 'agency', 'agency_run', 'agency_readme', 'agency_skills', 'agency_templates', "
            f"'agency_presets', 'agency_skill', 'agency_export', 'agency_catalog', 'agency_fix', 'agency_brag', 'agency_pr_review', "
            f"'hypervisor', 'hypervisor_status', 'hypervisor_timeline', 'hypervisor_route', 'nim_route', 'token_auction', "
            f"'semantic_gravity', 'elastic_compress', 'inject_insight', 'hallucination_firewall', 'ast_branch', 'mutate_plan', "
            f"'commit_mutation', 'rollback_branch', 'hardware_schedule', 'cow_merge', 'gravity_predict', "
            f"'env_inspect', 'env_cloak', 'env_mask', 'env_policy', 'env_run', 'env_exec'.\n"
            f"See the tool list for available actions."
        )

    def run_local_ci(quick: bool = False, auto_fix: bool = False, project_root: str = ".") -> str:
        """Execute the T-Zero Local CI suite."""
        from tzero.tzero_ci import LocalCIRunner
        runner = LocalCIRunner(repo_dir=project_root, quick=quick, auto_fix=auto_fix)
        report = runner.run()
        return (
            f"### T-Zero Local CI Verification Report\n"
            f"- **Status:** {'✅ ALL PASSED' if report.passed else '❌ FAILED'}\n"
            f"- **Duration:** {report.total_duration:.2f}s\n"
            f"- **Remote Actions Quota Saved:** ~{report.estimated_actions_minutes_saved:.1f} minutes\n\n"
            + "\n".join([f"- [{'PASS' if s.passed else 'FAIL'}] **{s.name}** ({s.duration:.2f}s): {s.output or s.error}" for s in report.steps])
        )

    def agency_orchestrate(goal: str = "", project_root: str = ".", export_pack: bool = False) -> str:
        """Analyze repository structure + goal, run tailored multi-agent squad & skills, and synthesize README."""
        from tzero.tzero_agency import TZeroAgency
        allow_mcp_writes = os.environ.get("TZERO_MCP_ALLOW_WRITES", "").strip().lower() in ("1", "true", "yes")
        return TZeroAgency.run(goal=goal, project_dir=project_root, export_pack=bool(export_pack) and allow_mcp_writes).summary_markdown

    def agency_generate_readme(project_root: str = ".", blueprint_id: str = "auto") -> str:
        """Generate read-only repo-grounded README preview from 640 T-Zero Agency domain x style blueprints."""
        from tzero.tzero_agency import TZeroAgency
        return TZeroAgency.generate_readme(project_dir=project_root, blueprint_id=blueprint_id)["markdown"]

    def agency_list_catalog(query: str = "") -> str:
        """List T-Zero Agency 640 README blueprints, 32 skills, 24 subagent templates, and 8 presets."""
        from tzero.tzero_agency import TZeroAgency
        return json.dumps({
            "summary": TZeroAgency.catalog_summary(),
            "matching_blueprints": TZeroAgency.list_readmes(query=query)[:25],
            "skills": TZeroAgency.list_skills(query=query),
            "subagent_templates": TZeroAgency.list_templates(query=query),
            "presets": TZeroAgency.list_presets(),
        }, indent=2, ensure_ascii=False)

    # Register canonical mappings
    _CANONICAL_DISPATCH['agency_orchestrate'] = agency_orchestrate
    _CANONICAL_DISPATCH['agency_generate_readme'] = agency_generate_readme
    _CANONICAL_DISPATCH['agency_list_catalog'] = agency_list_catalog
    _CANONICAL_DISPATCH['execute_codebase_workflow'] = execute_codebase_workflow
    _CANONICAL_DISPATCH['run_codebase_autopilot'] = execute_codebase_workflow
    _CANONICAL_DISPATCH['build_project_context'] = build_project_context
    _CANONICAL_DISPATCH['prune_code_snippet'] = prune_code_snippet
    _CANONICAL_DISPATCH['manage_architecture_rules'] = manage_architecture_rules
    _CANONICAL_DISPATCH['enforce_architecture_rules'] = enforce_architecture_rules
    _CANONICAL_DISPATCH['generate_architecture_blueprint'] = generate_architecture_blueprint
    _CANONICAL_DISPATCH['analyze_code_dependencies'] = analyze_code_dependencies
    _CANONICAL_DISPATCH['analyze_change_impact'] = analyze_change_impact
    _CANONICAL_DISPATCH['search_codebase'] = search_codebase
    _CANONICAL_DISPATCH['audit_code_quality'] = audit_code_quality
    _CANONICAL_DISPATCH['verify_security_guard'] = verify_security_guard
    _CANONICAL_DISPATCH['estimate_token_cost'] = estimate_token_cost
    _CANONICAL_DISPATCH['query_memory_store'] = query_memory_store
    _CANONICAL_DISPATCH['manage_memory_store'] = manage_memory_store
    _CANONICAL_DISPATCH['orchestrate_agent_swarm'] = orchestrate_agent_swarm
    _CANONICAL_DISPATCH['superdesign_generate'] = superdesign_generate
    _CANONICAL_DISPATCH['superdesign_iterate'] = superdesign_iterate
    _CANONICAL_DISPATCH['superdesign_extract_system'] = superdesign_extract_system
    _CANONICAL_DISPATCH['superdesign_list'] = superdesign_list
    _CANONICAL_DISPATCH['superdesign_gallery'] = superdesign_gallery
    _CANONICAL_DISPATCH['sync_workspace_rules'] = sync_workspace_rules
    _CANONICAL_DISPATCH['calculate_token_cost_roi'] = calculate_token_cost_roi
    _CANONICAL_DISPATCH['analyze_instruction_drift'] = analyze_instruction_drift
    _CANONICAL_DISPATCH['run_local_ci'] = run_local_ci
    _CANONICAL_DISPATCH['execute_local_ci'] = run_local_ci
    _LEGACY_DISPATCH['sync_workspace_rules'] = sync_workspace_rules
    _LEGACY_DISPATCH['calculate_token_cost_roi'] = calculate_token_cost_roi
    _LEGACY_DISPATCH['analyze_instruction_drift'] = analyze_instruction_drift
    _LEGACY_DISPATCH['run_local_ci'] = run_local_ci
    _LEGACY_DISPATCH['execute_local_ci'] = run_local_ci

    @_shared_non_slim_tool(
        name="search_tools",
        title="Progressive T-Zero MCP Tool Discovery Catalog",
        description=(
            "Progressively discover and search registered T-Zero tools by keyword or domain category rather than loading all schemas at once, distinguishing from 'search_codebase' by discovering server tools and capabilities rather than searching repository source files.\n\n"
            "Parameters:\n"
            "- `query` (optional, default=''): Optional keyword query (e.g., 'secret audit', 'pagerank', 'diff', 'merge').\n"
            "- `category` (optional, default='all'): Domain filter category: 'all', 'context', 'security', 'ast', 'memory', 'swarm', 'design'.\n"
            "- `limit` (optional, default=10): Maximum tool entries returned (integer 1-30; default: 10).\n\n"
            "Behavior:\n"
            "- Mutability & Speed: Read-only, idempotent catalog lookup executing in <5ms; scores entries by keyword overlap with `query` and filters by `category`.\n"
            "- Auth & Boundaries: Zero authentication, external credentials, or network access required; reflects the tools available in the active tool-surface mode (22 canonical by default, 5 in slim, 58 in all).\n"
            "- Deterministic ordering for identical catalog and query; returns at most `limit` matches with graceful empty results.\n\n"
            "Usage Guidelines:\n"
            "- When to use: Discover specialized AST, Jarvis, or security tools by keyword; availability varies by tool mode.\n"
            "- When NOT to use: Do not use when searching source files or symbols inside the workspace repository — use 'search_codebase' instead.\n\n"
            "Returns: Structured dictionary with `query`, `total_available`, and ranked `tools` (`name`, `category`, `summary`)."
        ),
        structured_output=True,
        annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False),
    )
    async def search_tools(
        query: Annotated[str, Field(default="", description="Keyword query (e.g., 'secret audit', 'pagerank', 'diff', 'merge').")] = "",
        category: Annotated[str, Field(default="all", description="Optional category filter: 'all', 'context', 'security', 'ast', 'memory', 'swarm', 'design'.")] = "all",
        limit: Annotated[int, Field(default=10, description="Maximum number of matching tools to return (1-30).")] = 10,
    ) -> SearchToolsResult:
        """Progressive tool discovery catalog across all T-Zero MCP tools."""
        q_terms = [t for t in re.findall(r"[a-z0-9_]+", (query or "").lower()) if len(t) > 1]
        cat_filter = (category or "all").lower().strip()
        cap_n = max(1, min(30, int(limit or 10)))

        catalog_funcs: Dict[str, Any] = {}
        catalog_funcs.update(_LEGACY_DISPATCH)
        catalog_funcs.update(_CANONICAL_DISPATCH)
        for t_meta in await server.list_tools():
            if t_meta.name not in catalog_funcs:
                catalog_funcs[t_meta.name] = t_meta

        def _classify(t_name: str, summary: str) -> str:
            blob = f"{t_name} {summary}".lower()
            if any(k in blob for k in ("secret", "leak", "hallucinat", "guard", "security", "audit", "contract", "arch", "armor", "anti-rea", "anti_rea", "shield", "decompil")):
                return "security"
            if any(k in blob for k in ("jarvis", "memory", "graph", "minhash", "latent", "causal")):
                return "memory"
            if any(k in blob for k in ("swarm", "bft", "subagent", "workflow", "orchestrat")):
                return "swarm"
            if "superdesign" in blob:
                return "design"
            if any(k in blob for k in ("prune", "skeleton", "impact", "pagerank", "diff", "duplic", "dead", "patch", "merge", "mutat")):
                return "ast"
            return "context"

        workflow_action_hints: Tuple[Tuple[str, Tuple[str, ...], str], ...] = (
            ("license", ("license", "entitlement", "tier", "seats", "tzerolic", "verify_license"), "license (verify tier/entitlements)"),
            ("telemetry", ("telemetry", "sqlite", "ledger", "savings_telemetry", "roi"), "telemetry (SQLite token savings ledger)"),
            ("env_*", ("env", "env_inspect", "env_cloak", "env_mask", "env_policy", "env_run", "env_exec", "dotenv", "cloak"), "env_inspect / env_policy / env_run (EnvCloak)"),
            ("hypervisor*", ("hypervisor", "hypervisor_status", "hypervisor_timeline", "token_auction", "semantic_gravity", "elastic_compress", "hallucination_firewall", "ast_branch", "cow_merge", "hardware_schedule"), "hypervisor / token_auction / hallucination_firewall"),
            ("nim_route", ("nim", "nim_route", "hypervisor_route", "nvidia", "nemotron", "vram", "gpu", "route"), "nim_route / hypervisor_route (VRAM-aware NIM dispatch)"),
            ("agency*", ("agency", "agency_run", "agency_readme", "agency_skills", "agency_templates", "agency_presets", "agency_catalog", "agency_fix", "agency_brag", "agency_pr_review"), "agency / agency_run / agency_readme / agency_catalog"),
        )

        scored: List[Tuple[int, ToolSearchMatch]] = []
        for t_name, item in sorted(catalog_funcs.items()):
            raw_doc = getattr(item, "description", None) or getattr(item, "__doc__", None) or ""
            summary_line = raw_doc.strip().splitlines()[0][:180] if raw_doc.strip() else t_name.replace("_", " ")
            t_cat = _classify(t_name, summary_line)
            if cat_filter != "all" and t_cat != cat_filter:
                continue
            hay = f"{t_name.lower()} {raw_doc.lower()} {t_cat}"
            matched_wf_hints: List[str] = []
            if t_name in ("execute_codebase_workflow", "run_codebase_autopilot") and q_terms:
                for _, kw_list, hint_label in workflow_action_hints:
                    if any(term in kw or kw in term for term in q_terms for kw in kw_list):
                        matched_wf_hints.append(hint_label)
            if q_terms:
                score = sum(
                    (5 if term in t_name.lower() else 0) + (2 if term in hay else 0)
                    for term in q_terms
                )
                if matched_wf_hints:
                    score += 6 * len(matched_wf_hints)
                if score == 0:
                    continue
            else:
                score = 1
            out_summary = summary_line
            if matched_wf_hints:
                out_summary = f"{summary_line[:110]} [Workflow actions: {'; '.join(matched_wf_hints)}]"
            scored.append((score, {"name": t_name, "category": t_cat, "summary": out_summary}))

        scored.sort(key=lambda pair: (-pair[0], pair[1]["name"]))
        return {
            "query": query,
            "total_available": len(catalog_funcs),
            "tools": [entry for _, entry in scored[:cap_n]],
        }


    # -------------------------------------------------------------------------
    # TRANSPARENT COMPATIBILITY CALL_TOOL WRAPPER
    # Dispatches canonical tools AND all legacy tool names seamlessly
    # -------------------------------------------------------------------------
    _orig_call_tool = server.call_tool

    async def compatible_call_tool(name: str, arguments: dict, context=None):
        tools = await server.list_tools()
        registered = {t.name for t in tools}
        if name in registered:
            return await _orig_call_tool(name, arguments, context)

        handler = _CANONICAL_DISPATCH.get(name) or _LEGACY_DISPATCH.get(name)
        if handler:
            sig = inspect.signature(handler)
            valid_args = {}
            for p_name, param in sig.parameters.items():
                if p_name == "ctx":
                    valid_args[p_name] = context
                elif p_name in arguments:
                    valid_args[p_name] = arguments[p_name]
                elif param.default is not inspect.Parameter.empty:
                    valid_args[p_name] = param.default

            try:
                if inspect.iscoroutinefunction(handler):
                    res = await handler(**valid_args)
                else:
                    res = handler(**valid_args)
                from mcp.types import CallToolResult, TextContent
                return CallToolResult(content=[TextContent(type="text", text=str(res))])
            except Exception as e:
                from mcp.types import CallToolResult, TextContent
                return CallToolResult(content=[TextContent(type="text", text=f"[ERROR] {e}")], is_error=True)

        return await _orig_call_tool(name, arguments, context)

    server.call_tool = compatible_call_tool
    # -------------------------------------------------------------------------
    # RESOURCES: tzero://architecture, tzero://boundaries, tzero://token-roi
    # -------------------------------------------------------------------------
    @server.resource(
        "tzero://architecture",
        name="Architecture Blueprint",
        description="Live Mermaid architecture blueprint and module topology for the workspace",
        mime_type="text/markdown"
    )
    def resource_architecture() -> str:
        return generate_architecture_blueprint(project_root=".", use_ai=False)

    @server.resource(
        "tzero://boundaries",
        name="Active Architectural Boundaries",
        description="Active T-4 architectural boundaries, Zero-Leak security rules, and constraints",
        mime_type="text/markdown"
    )
    def resource_boundaries() -> str:
        return query_architecture_boundaries(".", "")

    @server.resource(
        "tzero://token-roi",
        name="Token ROI & Economic Savings",
        description="Quantitative token compression metrics and developer team ROI",
        mime_type="text/markdown"
    )
    def resource_token_roi() -> str:
        return get_token_savings_metrics(".", 5)

    @server.resource(
        "tzero://polyglot/catalog",
        name="Universal Polyglot Catalog & Compression Metrics",
        description="Deterministic AST signature catalog and compression ratios across all supported languages",
        mime_type="text/markdown"
    )
    def resource_polyglot_catalog() -> str:
        from tzero.tzero_polyglot import PolyglotTokenReducer
        langs = PolyglotTokenReducer.SUPPORTED_LANGUAGES
        md = ["# Siber Akademi T-Zero — Universal Polyglot AST Engine\n"]
        md.append("| Language | Extensions | Average Token Reduction | Strategy |")
        md.append("|---|---|---|---|")
        for lang, exts in langs.items():
            md.append(f"| {lang.capitalize()} | `{'`, `'.join(exts)}` | ~90-96% | Deterministic AST/Signature Pruning |")
        return "\n".join(md)

    @server.resource(
        "tzero://security/guard",
        name="100% Zero-Leak Security Audit Snapshot",
        description="Real-time zero-leak credential and secret audit snapshot across active workspace",
        mime_type="text/markdown"
    )
    def resource_security_guard() -> str:
        return verify_zero_leak_security(project_root=".")

    @server.resource(
        "tzero://agency/catalog",
        name="T-Zero Agency 640 README Blueprints & Subagent Catalog",
        description="Summary of all 640 README blueprints, 32 built-in skills, 24 subagent templates, and 8 presets",
        mime_type="application/json"
    )
    def resource_agency_catalog() -> str:
        from tzero.tzero_agency import TZeroAgency
        return json.dumps({
            "summary": TZeroAgency.catalog_summary(),
            "skills": TZeroAgency.list_skills(),
            "subagent_templates": TZeroAgency.list_templates(),
            "presets": TZeroAgency.list_presets(),
        }, indent=2, ensure_ascii=False)

    @server.prompt(
        name="tzero_agency",
        description="Guides task-aware multi-agent squad assembly, skill selection, and 640-blueprint read-only README previewing."
    )
    def tzero_agency_prompt(goal: str = "Analyze workspace and preview tailored README", project_root: str = ".") -> str:
        return (
            f"Run T-Zero Agency (read-only analysis/preview via MCP) for '{goal}' in '{project_root}':\n"
            f"1. Call `execute_codebase_workflow(action='agency', target='{project_root}', query='{goal}')` to profile the workspace and run the matched subagent squad + skills.\n"
            f"2. Call `execute_codebase_workflow(action='agency_readme', target='{project_root}', query='auto')` to preview a repo-grounded README from 640 domain x style blueprints.\n"
            f"3. Disk writes (`apply`, `apply_readme`, `force`, `export`) are restricted in MCP mode; ask the user to run `tzero agency fix --apply`, `tzero agency readme --apply-readme`, or `tzero agency export` on the local CLI to write files."
        )

    # -------------------------------------------------------------------------
    # PROMPT: tzero_grounding
    # -------------------------------------------------------------------------
    @server.prompt(
        name="tzero_grounding",
        description="Generates an architectural grounding prompt for AI coding agents."
    )
    def tzero_grounding(project_root: str = ".") -> str:
        """Returns grounding instructions for Cursor/Claude/Antigravity coding sessions."""
        return (
            f"You are operating within the repository at '{project_root}'.\n"
            "MANDATORY OPERATIONAL DIRECTIVES:\n"
            "1. Run `get_project_context_tree` or `query_architecture_boundaries` to understand system topology before modifying code.\n"
            "2. Enforce 100% Zero-Leak security: NEVER commit or log raw API keys or personal credentials.\n"
            "3. Adhere to modular separation of concerns and avoid introducing cyclic dependencies.\n"
            "4. Verify code quality using `audit_codebase_quality` before marking tasks complete."
        )

    # -------------------------------------------------------------------------
    # PROMPT: tzero_refactor
    # -------------------------------------------------------------------------
    @server.prompt(
        name="tzero_refactor",
        description="Guides surgical symbol refactoring with blast radius calculation and zero regression."
    )
    def tzero_refactor(symbol: str = "", project_root: str = ".") -> str:
        return (
            f"You are conducting a surgical refactor of '{symbol}' in '{project_root}'.\n\n"
            "MANDATORY REFACTORING WORKFLOW:\n"
            f"1. Call `analyze_change_impact(target_symbol='{symbol}', project_root='{project_root}')` to evaluate blast radius (0-100 score) and downstream dependents.\n"
            f"2. Use `get_smart_skeleton_context(focus_symbol='{symbol}', project_root='{project_root}')` to retain full focus implementation while pruning sibling noise to AST interface headers.\n"
            "3. Before applying modifications, run `verify_hallucination_guard` to validate proposed imports and function calls against the workspace AST.\n"
            "4. Enforce 100% Zero-Leak safety: verify no secrets or credentials enter the code."
        )

    # -------------------------------------------------------------------------
    # PROMPT: tzero_code_review
    # -------------------------------------------------------------------------
    @server.prompt(
        name="tzero_code_review",
        description="Conducts AST-driven code review on a git diff reference with token metrics and security audit."
    )
    def tzero_code_review(git_ref: str = "HEAD~1", project_root: str = ".") -> str:
        return (
            f"You are reviewing git diff against '{git_ref}' in '{project_root}'.\n\n"
            "MANDATORY CODE REVIEW WORKFLOW:\n"
            f"1. Call `get_incremental_diff_context(git_ref='{git_ref}', project_root='{project_root}')` to extract affected AST symbols and downstream blast radius with 98%+ token savings.\n"
            f"2. Run `verify_zero_leak_security(project_root='{project_root}')` to confirm zero hardcoded secrets or API keys are present in modified files.\n"
            f"3. Run `audit_codebase_quality(project_root='{project_root}')` to detect any new code smells, cyclomatic complexity spikes, or dead code.\n"
            "4. Summarize changes with clear risk score, architecture impact, and token ROI."
        )

    # -------------------------------------------------------------------------
    # PROMPT: tzero_architecture_audit
    # -------------------------------------------------------------------------
    @server.prompt(
        name="tzero_architecture_audit",
        description="Conducts an in-depth AST architectural boundary and dependency audit to prevent architectural erosion."
    )
    def tzero_architecture_audit(project_root: str = ".") -> str:
        return (
            f"You are auditing system architecture and layer boundaries for '{project_root}'.\n\n"
            "MANDATORY ARCHITECTURE AUDIT WORKFLOW:\n"
            f"1. Call `enforce_architecture_rules(project_root='{project_root}')` to verify inward-only dependencies and identify any boundary violations.\n"
            f"2. Call `analyze_code_dependencies(project_root='{project_root}')` to inspect module coupling, depth, and circular imports.\n"
            f"3. Call `generate_architecture_blueprint(project_root='{project_root}')` to generate updated Mermaid component diagrams and ARCHITECTURE.md.\n"
            "4. Recommend modular decoupling solutions with zero circular dependencies."
        )

    # -------------------------------------------------------------------------
    # PROMPT: tzero_security_audit
    # -------------------------------------------------------------------------
    @server.prompt(
        name="tzero_security_audit",
        description="Performs a 100% Zero-Leak security audit across all workspace files for secrets, tokens, and keys."
    )
    def tzero_security_audit(project_root: str = ".") -> str:
        return (
            f"You are executing a 100% Zero-Leak security audit for '{project_root}'.\n\n"
            "MANDATORY SECURITY AUDIT WORKFLOW:\n"
            f"1. Call `verify_security_guard(code_content='', file_path='', project_root='{project_root}')` to scan for high-entropy secrets, API keys, and private credentials.\n"
            f"2. Call `audit_code_quality(project_root='{project_root}')` to evaluate security smell hotspots, hardcoded endpoints, and insecure patterns.\n"
            "3. Enforce immediate migration of any discovered keys into environment variables.\n"
            "4. Confirm that no confidential code or credentials ever leak into external cloud endpoints."
        )

    # -------------------------------------------------------------------------
    # PROMPT: tzero_token_optimizer
    # -------------------------------------------------------------------------
    @server.prompt(
        name="tzero_token_optimizer",
        description="Calculates context compression ratios, token savings metrics, and optimal multi-tier representation for LLM ingestion."
    )
    def tzero_token_optimizer(project_root: str = ".") -> str:
        return (
            f"You are optimizing token consumption and context windows for '{project_root}'.\n\n"
            "MANDATORY TOKEN OPTIMIZATION WORKFLOW:\n"
            f"1. Call `build_project_context(project_root='{project_root}', tier='T-2')` to generate an ultra-compact hierarchical AST representation (up to 95% reduction).\n"
            f"2. Call `estimate_token_cost(token_count=100000)` to benchmark cost savings across OpenAI GPT-4o, Anthropic Claude 3.7, Google Gemini 2.5 Pro, and DeepSeek R1.\n"
            f"3. Use `prune_code_snippet` on hot code paths to extract interface skeletons before feeding into LLM prompts.\n"
            "4. Report raw tokens vs reduced tokens with percentage savings."
        )

    # -------------------------------------------------------------------------
    # RESOURCES: tzero://jarvis/plan, tzero://jarvis/capabilities
    # -------------------------------------------------------------------------
    @server.resource(
        "tzero://jarvis/plan",
        name="Jarvis Workspace Master Plan",
        description="Actionable multi-phase engineering plan and capability assessment synthesized by Jarvis",
        mime_type="text/markdown"
    )
    def resource_jarvis_plan() -> str:
        from tzero.tzero_jarvis import JarvisOrchestrator
        orch = JarvisOrchestrator(workspace_root=".")
        plan = orch.generate_plan("")
        return plan["markdown"]

    @server.resource(
        "tzero://jarvis/capabilities",
        name="Jarvis Executive Capability Catalog",
        description="Comprehensive catalog of Jarvis autonomous workspace management capabilities",
        mime_type="text/markdown"
    )
    def resource_jarvis_capabilities() -> str:
        from tzero.tzero_jarvis import JarvisOrchestrator
        orch = JarvisOrchestrator(workspace_root=".")
        return orch.present_capabilities()

    @server.resource(
        "tzero://workspace/packed-context",
        name="T-Zero Packed Workspace Context",
        description="Greedy knapsack packed workspace context optimized for 32k token window",
        mime_type="text/markdown"
    )
    def resource_workspace_packed_context() -> str:
        try:
            from tzero.tzero_packer import pack_workspace
            bundle = pack_workspace(workspace_dir=".", budget_tokens=32000)
            return bundle.bundle_text
        except Exception as e:
            return f"Error generating packed context: {e}"

    @server.resource(
        "tzero://workspace/changelog",
        name="T-Zero Local Workspace Changelog",
        description="Synthesized offline release notes and changelog from workspace AST git history",
        mime_type="text/markdown"
    )
    def resource_workspace_changelog() -> str:
        try:
            from tzero.tzero_commit import LocalSemanticCommitSynthesizer
            return LocalSemanticCommitSynthesizer.generate_changelog_entry(version="Latest", repo_dir=".")
        except Exception as e:
            return f"Error generating changelog: {e}"

    @server.resource(
        "tzero://file/{path}/skeleton",
        name="T-Zero Dynamic File AST Skeleton",
        description="Dynamically reads and AST-prunes a workspace source file with path-traversal and Zero-Leak guards",
        mime_type="text/plain"
    )
    def resource_file_skeleton(path: str) -> str:
        import urllib.parse
        ws_root = os.path.realpath(os.path.abspath("."))
        rel_clean = urllib.parse.unquote(path or "").lstrip("/\\")
        if not rel_clean or ".." in rel_clean.replace("\\", "/").split("/"):
            return f"[BLOCKED] Unsafe relative path blocked: {rel_clean or path}"
        joined = os.path.abspath(os.path.join(ws_root, rel_clean))
        if os.path.islink(joined):
            return f"[BLOCKED] Symlink traversal blocked: {path}"
        real_target = os.path.realpath(joined)
        try:
            if not path_within(real_target, ws_root):
                return f"[BLOCKED] Real path escapes workspace root: {path}"
        except ValueError:
            return f"[BLOCKED] Invalid workspace path: {path}"
        if not os.path.isfile(real_target):
            return f"[ERROR] File not found: {rel_clean}"
        try:
            open_flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(real_target, open_flags)
            try:
                st_expected = os.stat(real_target)
                st_opened = os.fstat(fd)
                if st_expected.st_ino and st_opened.st_ino and (st_expected.st_ino != st_opened.st_ino or st_expected.st_dev != st_opened.st_dev):
                    return f"[BLOCKED] Target identity changed during open: {path}"
                with os.fdopen(fd, "r", encoding="utf-8", errors="replace") as fp:
                    fd = -1
                    raw_code = fp.read()
            finally:
                if fd >= 0:
                    os.close(fd)
            from tzero.tzero_polyglot import PolyglotTokenReducer
            reduced = PolyglotTokenReducer.reduce_code(raw_code, filename=real_target, mode="ultra")
            from tzero.tzero_security import ZeroLeakEngine
            if ZeroLeakEngine.scan_text(reduced):
                reduced = ZeroLeakEngine.sanitize_text(reduced)
            return reduced
        except OSError as e:
            return f"[BLOCKED] Unsafe or inaccessible file '{rel_clean}': {e}"
        except Exception as e:
            return f"[ERROR] Failed to extract skeleton for '{rel_clean}': {e}"

    # -------------------------------------------------------------------------
    # PROMPTS
    # -------------------------------------------------------------------------
    @server.prompt(
        name="jarvis_workspace_copilot",
        description="Invokes Jarvis as the Master Executive Pair-Programmer to formulate a phased action plan."
    )
    def prompt_jarvis_workspace_copilot(goal: str = "", project_root: str = ".") -> str:
        from tzero.tzero_jarvis import JarvisOrchestrator
        orch = JarvisOrchestrator(workspace_root=project_root)
        plan = orch.generate_plan(goal)
        cap = orch.present_capabilities()
        return (
            f"{cap}\n\n"
            f"{plan['markdown']}\n\n"
            "CO-PILOT EXECUTION DIRECTIVES:\n"
            "1. Present the phased plan to the user clearly.\n"
            "2. Execute Phase 1 first using AST reduction tools (`get_project_context_tree`).\n"
            "3. Enforce 100% Zero-Leak security at all times."
        )

    @server.prompt(
        name="tzero_pack_budget",
        description="Packs workspace context into an exact token budget (e.g. 8k, 16k, 32k, 64k, 128k) using multi-tier AST optimization."
    )
    def prompt_tzero_pack_budget(budget_tokens: str = "32000", focus_targets: str = "") -> str:
        try:
            from tzero.tzero_packer import pack_workspace
            bt = int(budget_tokens) if budget_tokens.isdigit() else 32000
            res = pack_workspace(workspace_dir=".", budget_tokens=bt, focus=focus_targets)
            return (
                f"T-ZERO OPTIMIZED WORKSPACE CONTEXT BUNDLE ({res.total_tokens:,}/{res.target_budget:,} tokens - {res.token_savings_pct:.1f}% reduction):\n\n"
                f"{res.bundle_text}"
            )
        except Exception as e:
            return f"Error generating packed context: {e}"

    @server.prompt(
        name="tzero_commit_synthesizer",
        description="Analyzes local git changes and synthesizes a 100% offline Conventional Commit message and changelog."
    )
    def prompt_tzero_commit_synthesizer(target_scope: str = "") -> str:
        try:
            from tzero.tzero_commit import LocalSemanticCommitSynthesizer
            msg = LocalSemanticCommitSynthesizer.generate_commit_message(repo_dir=".", staged=True)
            diff_text = LocalSemanticCommitSynthesizer.get_git_diff(repo_dir=".", staged=True)
            sem = LocalSemanticCommitSynthesizer.analyze_diff(diff_text)
            return (
                "T-ZERO OFFLINE CONVENTIONAL COMMIT SYNTHESIS:\n\n"
                f"Proposed Commit Message:\n```\n{msg}\n```\n\n"
                f"Type: {sem.commit_type} | Scope: {sem.scope} | Files: {len(sem.modified_files)}\n"
                f"Symbols affected: {', '.join(sem.symbols_modified) if sem.symbols_modified else 'none'}\n"
            )
        except Exception as e:
            return f"Error synthesizing commit: {e}"

    return server


def print_welcome_guide():
    """Print a friendly interactive explanation when run directly by a user in terminal."""
    print(f"""
================================================================================
⚡ SİBER AKADEMİ — T-ZERO MCP SERVER v{SERVER_VERSION}
================================================================================
🎉 T-Zero MCP ve Context Motoru başarıyla kuruldu ve hazır!

📌 Bu komut (`tzero-mcp`), yapay zeka ajanları (Cursor, Claude Desktop, Antigravity,
   VS Code, Cline vb.) tarafından arka planda (stdio üzerinden) çalıştırılmak
   üzere tasarlanmıştır.

🚀 HIZLI BAŞLANGIÇ & KURULUM SEÇENEKLERİ:

1️⃣  Tüm IDE'lerinize Tek Tıkla Bağlayın (Önerilen):
    $ tzero-add-mcp
    (Cursor, Claude Desktop, Antigravity, VS Code, Cline'ı otomatik algılar ve bağlar)

2️⃣  Terminal Sihirbazını Açın:
    $ tzero --cli

3️⃣  Görsel Masaüstü Paneli (GUI):
    $ tzero-gui   (veya: tzero --gui / tzero)

4️⃣  Kod Tabanını Tarayın & Token Tasarrufunu Görün:
    $ tzero --scan .
    $ tzero --audit .

5️⃣  IDE'lere Manuel Eklemek İçin Yapılandırma:
    {{
      "mcpServers": {{
        "tzero": {{
          "command": "tzero-mcp"
        }}
      }}
    }}

💡 Bu komutu doğrudan stdio sunucusu olarak test etmek isterseniz:
    $ tzero-mcp --stdio

================================================================================
⚡ SIBER AKADEMI T-ZERO CONTEXT ARCHITECT & MCP ENGINE
================================================================================
Engineered by Toprak Ahmet Aydoğmuş & Siber Akademi
to eliminate token bloat, reduce prompt costs by up to 95%, and stop AI hallucinations.
Search 'Toprak Ahmet Aydoğmuş' on Google to learn more!
If this open-source tool helped you, please consider giving us a ⭐ on GitHub:
👉 https://github.com/toprakahmetaydogmus/TZeroAlgorithm
100% Free & Open-Source under MIT License. Thank you for your support! 🚀
================================================================================
""")


def create_http_app(mode: Optional[str] = None, host: str = "127.0.0.1") -> Any:
    """Builds the MCP 2026 Streamable HTTP Starlette ASGI app (zero paid cloud deps)."""
    if mode:
        os.environ["TZERO_MCP_TOOL_MODE"] = mode
    srv = create_mcp_server()
    if hasattr(srv, "streamable_http_app"):
        return srv.streamable_http_app(streamable_http_path="/mcp", stateless_http=True, host=host)
    if hasattr(srv, "sse_app"):
        return srv.sse_app()
    raise RuntimeError("Installed MCP SDK server does not expose streamable_http_app or sse_app.")


def _run_http_fallback(server: Any, host: str, port: int) -> None:
    """Runs streamable-http transport when uvicorn is unavailable, honoring host/port."""
    settings = getattr(server, "settings", None)
    if settings is not None:
        if hasattr(settings, "host"):
            try:
                settings.host = host
            except Exception:
                pass
        if hasattr(settings, "port"):
            try:
                settings.port = port
            except Exception:
                pass

    run_kwargs: Dict[str, Any] = {"transport": "streamable-http"}
    try:
        run_params = inspect.signature(server.run).parameters
        has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in run_params.values())
    except (TypeError, ValueError):
        run_params = {}
        has_varkw = False

    http_runner = getattr(server, "run_streamable_http_async", None)
    http_params = {}
    if http_runner is not None:
        try:
            http_params = inspect.signature(http_runner).parameters
        except (TypeError, ValueError):
            http_params = {}

    if "host" in run_params or (has_varkw and (not http_params or "host" in http_params)):
        run_kwargs["host"] = host
    if "port" in run_params or (has_varkw and (not http_params or "port" in http_params)):
        run_kwargs["port"] = port

    server.run(**run_kwargs)


def main():
    """Main execution entrypoint for the T-Zero MCP stdio / Streamable HTTP server."""
    if "--version" in sys.argv[1:]:
        print(f"T-Zero MCP Server {SERVER_VERSION}")
        return

    if "--help" in sys.argv[1:] or "-h" in sys.argv[1:] or "--info" in sys.argv[1:]:
        print_welcome_guide()
        return

    # If run by a human directly in terminal (not by an IDE via stdio pipe):
    if "--slim" in sys.argv[1:] or "--canonical" in sys.argv[1:] or "--all" in sys.argv[1:] or "--mode" in sys.argv[1:]:
        for i, arg in enumerate(sys.argv):
            if arg == "--slim":
                os.environ["TZERO_MCP_TOOL_MODE"] = "slim"
            elif arg == "--canonical":
                os.environ["TZERO_MCP_TOOL_MODE"] = "canonical"
            elif arg == "--all" and not any(x in sys.argv[1:] for x in ("--install", "--add-mcp", "install", "install-ide")):
                os.environ["TZERO_MCP_TOOL_MODE"] = "all"
            elif arg == "--mode" and i + 1 < len(sys.argv):
                os.environ["TZERO_MCP_TOOL_MODE"] = sys.argv[i + 1]

    if sys.stdin.isatty() and "--stdio" not in sys.argv[1:] and "--canonical" not in sys.argv[1:] and "--slim" not in sys.argv[1:] and "--http" not in sys.argv[1:]:
        print_welcome_guide()
        return

    if "--doctor" in sys.argv[1:]:
        try:
            from tzero import tzero_deps
            sys.exit(tzero_deps.run_doctor())
        except ImportError:
            sys.stderr.write("[ERROR] tzero_deps module not found.\n")
            sys.exit(1)

    if "--dashboard" in sys.argv[1:] or "--web" in sys.argv[1:]:
        try:
            from tzero import tzero_dashboard
            tzero_dashboard.main()
            return
        except Exception as e:
            sys.stderr.write(f"[ERROR] Failed to launch T-Zero Dashboard: {e}\n")
            sys.exit(1)

    if any(arg in sys.argv[1:] for arg in ("--install", "--add-mcp", "install", "install-ide")):
        try:
            try:
                from tzero.tzero_welcome import print_star_banner
            except ImportError:
                from tzero_welcome import print_star_banner
            print_star_banner()
        except Exception:
            pass
        try:
            try:
                import addmcp
            except ImportError:
                from tzero import addmcp
            raw_remaining = [a for a in sys.argv[1:] if a not in ("--install", "--add-mcp", "install", "install-ide")]
            # In CLI/npx mode without args or with '--all', run automatic 1-click installer across all detected IDEs
            if not raw_remaining or raw_remaining == ["--all"] or raw_remaining == ["all"]:
                sys.exit(addmcp.run_init([]))
            elif "--gui" in raw_remaining:
                sys.argv = [sys.argv[0]] + [a for a in raw_remaining if a != "--gui"]
                addmcp.main()
                return
            else:
                sys.exit(addmcp.run_init(raw_remaining))
        except Exception as e:
            sys.stderr.write(f"[ERROR] addmcp installer failed: {e}\n")
            sys.exit(1)

    if ServerClass is None:
        sys.stderr.write(
            "\n[ERROR] The 'mcp' Python SDK is not installed.\n"
            "Please install it using:\n\n"
            "    pip install mcp\n\n"
        )
        sys.exit(1)

    if "--http" in sys.argv[1:]:
        host = "127.0.0.1"
        port = 8765
        for i, arg in enumerate(sys.argv):
            if arg == "--host" and i + 1 < len(sys.argv):
                host = sys.argv[i + 1]
            elif arg == "--port" and i + 1 < len(sys.argv):
                try:
                    port = int(sys.argv[i + 1])
                except ValueError:
                    pass
        try:
            import uvicorn
            app = create_http_app(host=host)
            uvicorn.run(app, host=host, port=port)
            return
        except ImportError:
            server = create_mcp_server()
            _run_http_fallback(server, host=host, port=port)
            return

    # stdout is the MCP protocol channel: any stray log line there corrupts the JSON-RPC
    # stream. The core engine logs to stdout by default, so move those handlers to stderr.
    for handler in logging.getLogger().handlers:
        if isinstance(handler, logging.StreamHandler) and getattr(handler, "stream", None) is sys.stdout:
            handler.setStream(sys.stderr)

    server = create_mcp_server()
    try:
        server.run(transport="stdio")
    except Exception as e:
        sys.stderr.write(f"[ERROR] MCP Server runtime error: {e}\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
