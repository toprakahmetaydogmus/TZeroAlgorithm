# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toprak Ahmet Aydoğmuş

"""Select complete Python definitions from a workspace for a specific task."""

from __future__ import annotations

import ast
import fnmatch
import os
import posixpath
import re
import stat
import tokenize
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Iterator

from tzero.tzero_security import ZeroLeakEngine


_COUNT_METHOD = "utf8_bytes"
_HEADER = "# Task context\n\nBudget measured in UTF-8 bytes (conservative token bound).\n"
_DEFINITION = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
_REFERENCE = re.compile(r"(?<![\w.])(?:[^\W\d]\w*)(?:\.(?:[^\W\d]\w*))*")
_FILE_REFERENCE = re.compile(
    r"""(?<![\w./\\-])(?:"(?P<quoted>[^"\r\n]+?\.py)"|'(?P<single>[^'\r\n]+?\.py)'|"""
    r"""(?P<bare>(?:[A-Za-z]:)?[\w.@/\\+-]+?\.py))(?!\w|\.\w)"""
    r"""(?:(?::|,\s*line\s+)(?P<line>[1-9][0-9]*))?""", re.IGNORECASE
)
_WORD = re.compile(r"[^\W\d_]+")
_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_TASK_WORDS = frozenset(
    "a an and are as at be bug can change code does error file find fix for from had has have "
    "how i if in is it line me my of on or path please show should that the this to traceback "
    "use using was were what when where which who why will with would you your bir bu hangi "
    "hata ile için mı mi nasıl neden ne ve veya".split()
)
_SKIP_DIRECTORY = frozenset(
    {"__pycache__", "build", "dist", "env", "node_modules", "target", "venv"}
)
_MESSAGE = {
    "ambiguous_path": "A file name matched more than one path. Use its repository-relative path.",
    "ambiguous_symbol": "A symbol matched multiple definitions. Specify its path and scope.",
    "unresolved_location": "An in-scope file or line reference could not be resolved.",
    "unreadable_source": "Some Python files could not be read or parsed.",
    "sensitive_source": "A definition was omitted because it may contain a secret.",
    "budget": "Some complete definitions did not fit the budget.",
    "no_match": "No relevant Python definition was found.",
}


@dataclass(frozen=True)
class TaskContextSelection:
    path: str
    start_line: int
    end_line: int
    qualified_name: str
    reason: str


@dataclass(frozen=True)
class TaskContextResult:
    text: str
    token_count: int
    token_count_method: str
    max_tokens: int
    selections: tuple[TaskContextSelection, ...]
    omitted_count: int
    issues: tuple[str, ...]


@dataclass(frozen=True)
class _Definition:
    path: str
    name: str
    start: int
    end: int
    node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef


@dataclass
class _Source:
    text: str
    lines: list[str]
    tree: ast.Module
    definitions: list[_Definition]


def count_task_tokens(text: str) -> int:
    """Return a conservative token bound for byte-level tokenizers."""
    return len(text.encode("utf-8"))


def _local_file(path: Path, root: Path) -> bool:
    try:
        return (
            stat.S_ISREG(path.stat(follow_symlinks=False).st_mode)
            and path.resolve(strict=True).is_relative_to(root)
        )
    except (OSError, RuntimeError):
        return False


def _ignore_patterns(directory: Path, root: Path) -> list[tuple[str, str]] | None:
    """Read local ignore rules fresh and conservatively honor exclusion patterns."""
    prefix = directory.relative_to(root).as_posix()
    patterns = []
    for name in (".gitignore", ".tzeroignore"):
        path = directory / name
        if not _local_file(path, root):
            continue
        try:
            lines = path.read_text(encoding="utf-8", errors="surrogateescape").splitlines()
        except OSError:
            return None
        for line in lines:
            pattern = re.sub(r"(?<!\\) +$", "", line).rstrip("/")
            if pattern and not pattern.startswith(("#", "!")):
                # Git uses backslash to quote leading comment markers, spaces, and glob syntax.
                pattern = re.sub(r"\\([*?\[\]])", r"[\1]", pattern)
                pattern = re.sub(r"\\(.)", r"\1", pattern)
                patterns.append((prefix, pattern))
    return patterns


def _match_ignore_path(scoped: str, pattern: str) -> bool:
    parts = scoped.split("/")
    positions = {0}
    for component in pattern.lstrip("/").split("/"):
        if component == "**":
            positions = set(range(min(positions), len(parts) + 1))
        else:
            positions = {
                index + 1 for index in positions
                if index < len(parts) and fnmatch.fnmatchcase(parts[index], component)
            }
        if not positions:
            return False
    return len(parts) in positions


def _ignored(path: Path, root: Path, patterns: list[tuple[str, str]]) -> bool:
    relative = PurePosixPath(path.relative_to(root).as_posix())
    for prefix, pattern in patterns:
        scoped = relative.relative_to(prefix).as_posix()
        basename = path.name
        if os.name == "nt":
            scoped, pattern, basename = scoped.casefold(), pattern.casefold(), basename.casefold()
        anchored = pattern.startswith("/") or "/" in pattern
        matches = _match_ignore_path(scoped, pattern) if anchored else fnmatch.fnmatchcase(basename, pattern)
        if matches:
            return True
    return False


def _discover(root: Path) -> Iterator[Path]:
    inherited: dict[Path, list[tuple[str, str]]] = {}
    for directory, children, files in os.walk(root, followlinks=False):
        current = Path(directory)
        local = _ignore_patterns(current, root)
        if local is None:
            children.clear()
            continue
        rules = inherited.pop(current, []) + local
        allowed = []
        for name in sorted(children):
            child = current / name
            if name.startswith(".") or name in _SKIP_DIRECTORY or child.is_symlink():
                continue
            try:
                if child.resolve(strict=True) != child or _ignored(child, root, rules):
                    continue
            except (OSError, RuntimeError):
                continue
            inherited[child] = rules
            allowed.append(name)
        children[:] = allowed
        for name in sorted(files):
            if name.startswith(".") or not name.endswith(".py"):
                continue
            path = current / name
            if _local_file(path, root) and not _ignored(path, root, rules):
                yield path


def _definitions(path: str, tree: ast.Module) -> list[_Definition]:
    definitions = []

    def collect(node: ast.AST, scope: str = "") -> None:
        if isinstance(node, _DEFINITION):
            scope = f"{scope}.{node.name}" if scope else node.name
            start = min([node.lineno] + [decorator.lineno for decorator in node.decorator_list])
            definitions.append(_Definition(path, scope, start, node.end_lineno, node))
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.stmt, ast.ExceptHandler, ast.match_case)):
                collect(child, scope)

    collect(tree)
    return definitions


def _load_sources(root: Path, issues: set[str]) -> dict[str, _Source]:
    sources = {}
    for filename in _discover(root):
        path = filename.relative_to(root).as_posix()
        try:
            with tokenize.open(filename) as source_file:
                source = source_file.read()
            tree = ast.parse(source)
            sources[path] = _Source(source, source.split("\n"), tree, _definitions(path, tree))
        except (OSError, UnicodeError, SyntaxError, ValueError, RecursionError):
            issues.add("unreadable_source")
    return sources


def _words(text: str) -> set[str]:
    return {
        word.casefold()
        for word in _WORD.findall(_CAMEL_BOUNDARY.sub(" ", text))
        if len(word) > 1 and word.casefold() not in _TASK_WORDS
    }


def _module_names(path: str) -> tuple[str, ...]:
    parts = PurePosixPath(path).with_suffix("").parts
    if parts[-1] == "__init__":
        parts = parts[:-1]
    if not parts or not all(part.isidentifier() for part in parts):
        return ()
    names = [".".join(parts)]
    if parts[0] == "src" and len(parts) > 1:
        names.append(".".join(parts[1:]))
    return tuple(names)


def _match_paths(
    root: Path, query: str, sources: dict[str, _Source], issues: set[str],
) -> tuple[set[str], set[_Definition]]:
    paths, locations = set(), set()
    root_key = root.as_posix()
    if os.name == "nt":
        root_key = root_key.casefold()
    for match in _FILE_REFERENCE.finditer(query):
        raw_path = match["quoted"] or match["single"] or match["bare"]
        normalized = raw_path.replace("\\", "/")
        requested = posixpath.normpath(normalized)
        if os.name == "nt":
            requested = requested.casefold()
        absolute = requested.startswith("/") or re.match(r"^[a-zA-Z]:/", requested)
        if absolute:
            if not requested.startswith(root_key.rstrip("/") + "/"):
                continue
            requested = requested[len(root_key.rstrip("/")) + 1:]
        if requested == ".." or requested.startswith("../"):
            continue
        allow_basename = not absolute and "/" not in normalized
        candidates = []
        for path in sources:
            key = path.casefold() if os.name == "nt" else path
            if key == requested or (allow_basename and key.rsplit("/", 1)[-1] == requested):
                candidates.append(path)
        if len(candidates) != 1:
            issues.add("ambiguous_path" if candidates else "unresolved_location")
            continue
        path = candidates[0]
        paths.add(path)
        if match["line"]:
            try:
                line = int(match["line"])
            except ValueError:
                issues.add("unresolved_location")
                continue
            containing = [
                definition for definition in sources[path].definitions
                if definition.start <= line <= definition.end
            ]
            if containing:
                locations.add(min(containing, key=lambda item: (item.end - item.start, -item.start)))
            else:
                issues.add("unresolved_location")
    return paths, locations


def _rank(
    root: Path, query: str, sources: dict[str, _Source], issues: set[str],
) -> tuple[list[tuple[_Definition, str]], set[_Definition], set[_Definition]]:
    files, location_matches = _match_paths(root, query, sources, issues)
    definitions = [definition for source in sources.values() for definition in source.definitions]
    aliases: dict[str, set[_Definition]] = defaultdict(set)
    for definition in definitions:
        aliases[definition.name].add(definition)
        aliases[definition.node.name].add(definition)
        for module in _module_names(definition.path):
            aliases[f"{module}.{definition.name}"].add(definition)
    exact, ambiguous, conflicting = set(), set(), set()
    for name in set(_REFERENCE.findall(query)):
        candidates = aliases.get(name, set())
        in_files = {definition for definition in candidates if definition.path in files}
        narrowed = (candidates & location_matches) or in_files or candidates
        if len(narrowed) == 1:
            chosen = next(iter(narrowed))
            exact.add(chosen)
            conflicting.update(aliases[chosen.node.name] - narrowed)
        elif narrowed:
            ambiguous.update(narrowed)
    anchors = exact | location_matches
    if ambiguous - anchors:
        issues.add("ambiguous_symbol")
    excluded = (ambiguous | conflicting) - anchors

    terms = _words(_FILE_REFERENCE.sub("", query))
    ranked = []
    for definition in definitions:
        if definition in excluded:
            continue
        in_file = definition.path in files
        name_hits = len(terms & _words(definition.name))
        doc_hits = len(terms & _words(ast.get_docstring(definition.node) or ""))
        if definition in location_matches:
            priority, reason = 5, "File and line match"
        elif definition in exact:
            priority, reason = 4, "Exact symbol match"
        elif in_file and (name_hits or doc_hits):
            priority, reason = 3, "Named file and task terms"
        elif name_hits or doc_hits:
            priority, reason = 1, "Task terms in the definition or docstring"
        elif in_file and not anchors and "." not in definition.name:
            priority, reason = 0, "Definition in the named file"
        else:
            continue
        score = (-priority, -name_hits, -doc_hits, definition.path, definition.start, definition.name)
        ranked.append((score, definition, reason))
    ranked.sort(key=lambda item: item[0])
    return [(definition, reason) for _, definition, reason in ranked], anchors, excluded


def _reference_name(node: ast.AST) -> str:
    attributes = []
    while isinstance(node, ast.Attribute):
        attributes.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        return ".".join([node.id, *reversed(attributes)])
    return ""


def _scope_nodes(statements: list[ast.stmt]) -> Iterator[ast.AST]:
    stack: list[ast.AST] = list(reversed(statements))
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, (*_DEFINITION, ast.Lambda)):
            stack.extend(reversed(list(ast.iter_child_nodes(node))))


def _bound_names(nodes: list[ast.AST]) -> set[str]:
    bound = set()
    for node in nodes:
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            bound.add(node.id)
        elif isinstance(node, ast.Attribute) and isinstance(node.ctx, (ast.Store, ast.Del)):
            reference = _reference_name(node)
            if reference:
                bound.add(reference.split(".")[0])
        elif isinstance(node, ast.alias):
            bound.add(node.asname or node.name.split(".")[0])
        elif isinstance(node, (*_DEFINITION, ast.ExceptHandler, ast.MatchAs, ast.MatchStar)):
            if node.name:
                bound.add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            bound.add(node.rest)
    return bound


def _import_bindings(path: str, tree: ast.Module) -> dict[str, str]:
    names = _module_names(path)
    module = names[-1] if names else ""
    package = module.split(".") if path.endswith("/__init__.py") else module.split(".")[:-1]
    bindings: dict[str, list[str]] = defaultdict(list)
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                bindings[alias.asname or alias.name].append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            parts = node.module.split(".") if node.module else []
            if node.level:
                if not package or node.level > len(package):
                    continue
                parts = package[:len(package) - node.level + 1] + parts
            for alias in node.names:
                if alias.name != "*":
                    bindings[alias.asname or alias.name].append(".".join([*parts, alias.name]))
    return {name: targets[0] for name, targets in bindings.items() if len(targets) == 1}


def _related(
    sources: dict[str, _Source], anchors: set[_Definition], excluded: set[_Definition],
) -> dict[_Definition, str]:
    if not anchors:
        return {}
    anchor_paths = {definition.path for definition in anchors}
    anchor_names = {definition.node.name for definition in anchors}
    mentions_anchor = re.compile("|".join(re.escape(name) for name in sorted(anchor_names)))
    qualified: dict[str, set[_Definition]] = defaultdict(set)
    module_paths: dict[str, set[str]] = defaultdict(set)
    local_definitions: dict[str, dict[str, list[_Definition]]] = {}
    wildcard_imports = set()
    for path, source in sources.items():
        nodes = list(_scope_nodes(source.tree.body))
        if any(isinstance(node, ast.alias) and node.name == "*" for node in nodes):
            wildcard_imports.add(path)
        top_level = {node for node in source.tree.body if isinstance(node, _DEFINITION)}
        shadowed = _bound_names([node for node in nodes if node not in top_level])
        local: dict[str, list[_Definition]] = defaultdict(list)
        for definition in source.definitions:
            if path not in wildcard_imports and definition.node in top_level and definition.name not in shadowed:
                local[definition.name].append(definition)
        local_definitions[path] = local
        for module in _module_names(path):
            module_paths[module].add(path)
            for name, definitions in local.items():
                qualified[f"{module}.{name}"].update(definitions)

    related = {}
    for path, source in sources.items():
        if path in wildcard_imports:
            continue
        # Resolving an inbound alias requires spelling the original name in an import.
        # Normalize identifiers as Python does before using this source-text prefilter.
        if path not in anchor_paths and not mentions_anchor.search(unicodedata.normalize("NFKC", source.text)):
            continue
        # A conditional import or module-wide rebinding can hide an apparent import target.
        top_imports = {node for node in source.tree.body if isinstance(node, (ast.Import, ast.ImportFrom))}
        other_nodes = list(_scope_nodes([node for node in source.tree.body if node not in top_imports]))
        module_bound = _bound_names(other_nodes)
        imports = _import_bindings(path, source.tree)
        bindings = {
            name: dest for name, dest in imports.items() if name.split(".")[0] not in module_bound
        }
        local = local_definitions[path]

        for caller in source.definitions:
            if isinstance(caller.node, ast.ClassDef):
                continue
            body = list(_scope_nodes(caller.node.body))
            shadowed = _bound_names(body)
            args = caller.node.args
            shadowed.update(arg.arg for arg in (*args.posonlyargs, *args.args, *args.kwonlyargs))
            shadowed.update(arg.arg for arg in (args.vararg, args.kwarg) if arg is not None)
            for node in body:
                if not isinstance(node, ast.Call):
                    continue
                ref = _reference_name(node.func)
                root_name = ref.split(".")[0]
                if not ref or root_name in shadowed:
                    continue
                targets = local.get(ref, []) if root_name not in bindings else []
                imported = set()
                for prefix, dest in bindings.items():
                    if ref == prefix or ref.startswith(prefix + "."):
                        qualified_name = dest + ref[len(prefix):]
                        for candidate in qualified.get(qualified_name, ()):
                            module = qualified_name[:-(len(candidate.name) + 1)]
                            if module_paths[module] == {candidate.path}:
                                imported.add(candidate)
                targets = set(targets) | imported
                if len(targets) != 1:
                    continue
                callee = targets.pop()
                if caller in anchors and callee not in anchors and callee not in excluded:
                    related.setdefault(callee, "Direct call from the matched definition")
                if callee in anchors and caller not in anchors and caller not in excluded:
                    related.setdefault(caller, "Direct caller of the matched definition")
    return related


def _render(definition: _Definition, source: _Source, reason: str) -> str:
    code = "\n".join(source.lines[definition.start - 1:definition.end])
    fence_size = max((len(match.group()) + 1 for match in re.finditer(r"\x60{3,}", code)), default=3)
    fence = chr(96) * fence_size
    location = f"{definition.path}:{definition.start}-{definition.end}"
    location = location.translate({ord("\n"): r"\n", ord("\r"): r"\r", ord("\t"): r"\t", 96: r"\x60"})
    tick = chr(96)
    return (
        f"\n## {tick}{definition.name}{tick} in {tick}{location}{tick}\n"
        f"\n{reason}\n\n{fence}python\n{code}\n{fence}\n"
    )


def build_task_context(
    project_root: str | Path, query: str, max_tokens: int = 4000,
) -> TaskContextResult:
    """Select task-related Python bodies using a strict offline output budget."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Task query must be non-empty.")
    if type(max_tokens) is not int or max_tokens <= 0:
        raise ValueError("Task context budget must be a positive integer.")
    try:
        root = Path(project_root).resolve(strict=True)
    except (OSError, RuntimeError, TypeError, ValueError):
        raise ValueError("Task context root must be an existing directory.") from None
    if not root.is_dir():
        raise ValueError("Task context root must be an existing directory.")

    issues: set[str] = set()
    sources = _load_sources(root, issues)
    ranked, anchors, excluded = _rank(root, query, sources, issues)
    related = _related(sources, anchors, excluded)
    candidates = [(definition, reason) for definition, reason in ranked if definition in anchors]
    candidates.extend(sorted(related.items(), key=lambda item: (item[0].path, item[0].start)))
    candidates.extend(
        (definition, reason) for definition, reason in ranked
        if definition not in anchors and definition not in related
    )

    text = _HEADER if count_task_tokens(_HEADER) <= max_tokens else ""
    used = count_task_tokens(text)
    selections: list[TaskContextSelection] = []
    selected_ranges: dict[str, list[tuple[int, int]]] = defaultdict(list)
    omitted = 0
    for definition, reason in candidates:
        if any(
            start <= definition.end and definition.start <= end
            for start, end in selected_ranges[definition.path]
        ):
            continue
        section = _render(definition, sources[definition.path], reason)
        cost = count_task_tokens(section)
        if used + cost > max_tokens:
            issues.add("budget")
            omitted += 1
            continue
        if ZeroLeakEngine.scan_text(section):
            issues.add("sensitive_source")
            omitted += 1
            continue
        text += section
        used += cost
        selected_ranges[definition.path].append((definition.start, definition.end))
        selections.append(
            TaskContextSelection(definition.path, definition.start, definition.end, definition.name, reason)
        )
    if not candidates and not issues.intersection({"ambiguous_path", "ambiguous_symbol", "unresolved_location"}):
        issues.add("no_match")
    for issue in _MESSAGE:
        if issue in issues:
            note = "\n" + _MESSAGE[issue] + "\n"
            if used + count_task_tokens(note) <= max_tokens:
                text += note
                used += count_task_tokens(note)
    return TaskContextResult(
        text, used, _COUNT_METHOD, max_tokens, tuple(selections), omitted, tuple(sorted(issues)),
    )
