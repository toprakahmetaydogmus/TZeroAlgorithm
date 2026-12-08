"""Compare complete Python body retrieval with rg and local line windows."""

from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass
import io
import json
import math
from pathlib import Path
import re
from statistics import median
import subprocess
import tempfile
from time import perf_counter
import zipfile

from tzero.tzero_task_context import build_task_context, count_task_tokens


ROOT = Path(__file__).resolve().parents[1]
SOURCE_REVISION = "b855f04899c91d39316936b521ce4fb74fc68b1d"
WINDOW_RADIUS = 20
STOP_WORDS = set(
    "and are can code does during for from how into only that the their this when where which while would".split()
)


@dataclass(frozen=True)
class Case:
    issue: str
    revision: str
    query: str
    expected: tuple[tuple[str, str], ...]


CASES = (
    Case("snapshot-collision", "25fed66 (seeded in recorded pytest experiment)",
         "SQLite starts failing with file is not a database while opening a snapshot next to its JSON file. Inspect tzero/tzero_snapshot.py:74.",
         (("tzero/tzero_snapshot.py", "SnapshotEngine.get_sqlite_path"),)),
    Case("csharp-declarations", "4eb4bbe",
         "C# pruning drops property accessors and multiline method declarations while reducing implementation bodies.",
         (("tzero/tzero_polyglot.py", "PolyglotTokenReducer.reduce_csharp"),)),
    Case("nvidia-model-catalog", "639c430",
         "NvidiaProvider.get_models returns extra models by default. Where are include_extended and the default model catalog handled?",
         (("tzero/tzero_v3.py", "NvidiaProvider.get_models"),)),
    Case("tk-multiple-roots", "639c430",
         "A second Tk root receives a PhotoImage from another Tcl interpreter. Inspect the window icon and logo cache in tzero/tzero_v3.py.",
         (("tzero/tzero_v3.py", "_get_logo_photo_for_root"), ("tzero/tzero_v3.py", "_apply_window_icon_safe"))),
    Case("single-file-audit", "639c430",
         "The CLI audit cannot inspect an individual Python file using --json. Find the file-level AST audit in run_audit_cli.",
         (("tzero/tzero_v3.py", "run_audit_cli._audit_single_py"),)),
    Case("no-proxy-in-child", "d228781",
         "Local CI subprocesses miss NO_PROXY, so localhost requests inherit the proxy. Where is the subprocess environment built?",
         (("tzero/tzero_ci.py", "LocalCIRunner._build_subprocess_env"),)),
    Case("scheduler-vram-keys", "d228781",
         "GPU scheduler response uses vram_total_mb and vram_free_mb but consumers also expect total_vram_mb and free_vram_mb.",
         (("tzero/tzero_hypervisor.py", "HardwareLoadScheduler.select_execution_target"),)),
    Case("dashboard-startup", "ea59a4f",
         "The desktop dashboard startup must keep data local and avoid collecting community metrics. Inspect the server entry point in tzero/tzero_dashboard.py.",
         (("tzero/tzero_dashboard.py", "start_dashboard_server"),)),
    Case("hidden-desktop-git", "ea59a4f",
         "On Windows a Git operation from the desktop UI flashes a console window. Find where CREATE_NO_WINDOW is applied to Git.",
         (("tzero/tzero_v3.py", "_run_desktop_git"),)),
    Case("readme-python-311", "9275f63",
         "Python 3.11 raises a SyntaxError while importing the README generator for discovered endpoint paths in Core Capabilities. The f-string reads e['path'].",
         (("tzero/tzero_agency.py", "AgencyReadmeSynthesizer._section_capabilities"),)),
    Case("impact-reparsing", "1f7e634",
         "Change impact repeatedly parses the same file when reading import, name and attribute references. Find the per-file reference cache in tzero/tzero_features.py.",
         (("tzero/tzero_features.py", "ChangeImpactAnalyzer._get_file_refs"),)),
    Case("wizard-output-guard", "2c05af9",
         "Guided wizard can overwrite an existing README.md. Where is the output path checked to respect the force flag?",
         (("tzero/tzero_v3.py", "_context_output_path"),)),
)


@dataclass(frozen=True)
class Span:
    path: str
    start: int
    end: int

    def contains(self, other: Span) -> bool:
        return self.path == other.path and self.start <= other.start and self.end >= other.end


def expected_span(root: Path, path: str, name: str) -> Span:
    """Resolve labels in the pinned source, independently of either retrieval method."""
    body = ast.parse((root / path).read_text(encoding="utf-8-sig")).body
    for part in name.split("."):
        matches = [
            node for node in body
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == part
        ]
        if len(matches) != 1:
            raise ValueError(f"Label does not resolve uniquely in source revision: {path}::{name}")
        node = matches[0]
        body = node.body
    start = min([node.lineno] + [decorator.lineno for decorator in node.decorator_list])
    return Span(path, start, node.end_lineno)


def rg_context(root: Path, query: str, budget: int) -> tuple[int, list[Span]]:
    """Rank matching grep lines by query-term rarity and read surrounding lines."""
    terms = sorted(set(re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", query.lower())) - STOP_WORDS)
    pattern = "|".join(terms)
    result = subprocess.run(
        ["rg", "--no-config", "--json", "--ignore-case", "--glob", "*.py", "-e", pattern, "tzero"],
        cwd=root, encoding="utf-8", capture_output=True, check=False,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(f"rg failed: {result.stderr.strip()}")

    hints = dict(re.findall(r"([\w./-]+\.py)(?::(\d+))?", query))
    matches = {(path, int(line)): set() for path, line in hints.items() if line and (root / path).is_file()}
    files_by_term = {term: set() for term in terms}
    for message in result.stdout.splitlines():
        record = json.loads(message)
        if record["type"] != "match":
            continue
        data = record["data"]
        path = data["path"]["text"].replace("\\", "/")
        line_terms = {match["match"]["text"].lower() for match in data["submatches"]}
        matches.setdefault((path, data["line_number"]), set()).update(line_terms)
        for term in line_terms:
            files_by_term[term].add(path)

    weights = {term: 1 / math.log2(2 + len(paths)) for term, paths in files_by_term.items()}

    def rank(hit: tuple[str, int]) -> tuple[bool, bool, float, str, int]:
        path, line = hit
        hint = hints.get(path, "")
        return (hint != str(line), path not in hints, -sum(weights[term] for term in matches[hit]), path, line)

    sources: dict[str, list[str]] = {}
    selections: list[Span] = []
    sections: list[str] = []
    for path, line in sorted(matches, key=rank):
        if path not in sources:
            sources[path] = (root / path).read_text(encoding="utf-8-sig").splitlines()
        lines = sources[path]
        span = Span(path, max(1, line - WINDOW_RADIUS), min(len(lines), line + WINDOW_RADIUS))
        if any(item.path == path and span.start <= item.end and item.start <= span.end for item in selections):
            continue
        snippet = "\n".join(lines[span.start - 1:span.end])
        section = f"## {path}:{span.start}-{span.end}\n\n    " + snippet.replace("\n", "\n    ")
        if count_task_tokens("\n\n".join([*sections, section])) <= budget:
            selections.append(span)
            sections.append(section)
    return count_task_tokens("\n\n".join(sections)), selections


def task_context(root: Path, query: str, budget: int) -> tuple[int, list[Span]]:
    result = build_task_context(str(root), query, max_tokens=budget)
    return result.token_count, [Span(item.path, item.start_line, item.end_line) for item in result.selections]


def evaluate(root: Path, budget: int, repeats: int) -> dict:
    rows: list[dict] = []
    for case in CASES:
        labels = [expected_span(root, path, name) for path, name in case.expected]
        methods = {"rg": rg_context, "tzero": task_context}
        measurements = {name: [] for name in methods}
        for repeat in range(repeats):
            order = list(methods) if repeat % 2 == 0 else list(reversed(methods))
            for name in order:
                start = perf_counter()
                size, spans = methods[name](root, case.query, budget)
                elapsed_ms = (perf_counter() - start) * 1000
                if size > budget:
                    raise ValueError(f"{name} exceeded budget for {case.issue}: {size} > {budget}")
                found = [label for label, expected in zip(case.expected, labels) if any(s.contains(expected) for s in spans)]
                measurements[name].append((elapsed_ms, size, [f"{path}::{symbol}" for path, symbol in found]))
        rows.append({
            "case": case.issue,
            "provenance": case.revision,
            "required": [f"{path}::{symbol}" for path, symbol in case.expected],
            "runs": {
                name: [{"ms": round(ms, 2), "output_bytes": size, "found": found} for ms, size, found in runs]
                for name, runs in measurements.items()
            },
        })
    summary = {}
    for name in ("rg", "tzero"):
        runs = [run for row in rows for run in row["runs"][name]]
        times = sorted(run["ms"] for run in runs)
        summary[name] = {
            "required_bodies_found": sum(len(run["found"]) for run in runs),
            "required_bodies_total": sum(len(row["required"]) for row in rows) * repeats,
            "complete_cases": sum(len(run["found"]) == len(row["required"]) for row in rows for run in row["runs"][name]),
            "case_runs": len(runs),
            "median_output_bytes": median(run["output_bytes"] for run in runs),
            "median_ms": median(times),
            "p95_ms": times[math.ceil(0.95 * len(times)) - 1],
        }
    return {"budget_bytes": budget, "summary": summary, "cases": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget", type=int, nargs="+", default=[8000], help="Shared conservative budget in UTF-8 bytes")
    parser.add_argument("--repeats", type=int, default=2)
    args = parser.parse_args()
    if args.repeats <= 0 or min(args.budget) <= 0:
        parser.error("Budgets and repeats must be positive")
    archive = subprocess.check_output(["git", "archive", "--format=zip", SOURCE_REVISION, "tzero"], cwd=ROOT)
    with tempfile.TemporaryDirectory(prefix="tzero-task-pilot-") as directory:
        with zipfile.ZipFile(io.BytesIO(archive)) as sources:
            sources.extractall(directory)
        reports = [evaluate(Path(directory), budget, args.repeats) for budget in args.budget]
    print(json.dumps({"source_revision": SOURCE_REVISION, "repeats": args.repeats, "reports": reports}, indent=2))


if __name__ == "__main__":
    main()
