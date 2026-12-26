# -*- coding: utf-8 -*-
"""Zero-dependency parallel unittest runner with longest-job-first scheduling."""

import concurrent.futures
import os
import pathlib
import subprocess
import sys
import time
import unittest
from typing import List, Optional, Tuple

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

HEAVY_FILES = {
    "test_e2e_full.py",
}

TARGET_PRIORITY = {
    "test_tool_01_to_10": 0,
    "test_cli_comprehensive.py": 1,
    "test_mcp.py": 2,
    "test_local_ci.py": 3,
    "test_tool_11_to_20": 4,
    "test_tool_21_to_37": 5,
    "test_cli.py": 6,
    "test_fixer_deep.py": 7,
    "test_tier1_feature_coverage.py": 8,
}


def _collect_suite_targets(suite: unittest.TestSuite, keep_class_whole: set) -> List[str]:
    targets: List[str] = []
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            targets.extend(_collect_suite_targets(item, keep_class_whole))
        else:
            test_id = item.id()
            parts = test_id.rsplit(".", 1)
            if len(parts) == 2 and parts[0].rsplit(".", 1)[-1] in keep_class_whole:
                if parts[0] not in targets:
                    targets.append(parts[0])
            else:
                targets.append(test_id)
    return targets


def _expand_heavy_file(path: pathlib.Path) -> List[str]:
    module_name = ".".join(path.with_suffix("").parts)
    suite = unittest.defaultTestLoader.loadTestsFromName(module_name)
    return _collect_suite_targets(suite, {"TestDashboardServerLive"})


def discover_test_targets(targets: List[str]) -> List[Tuple[str, int]]:
    """Expand file/directory targets into runnable unittest target strings with priorities."""
    seen_files = set()
    files: List[pathlib.Path] = []
    for raw in targets:
        p = pathlib.Path(raw)
        if p.is_file():
            resolved = p.resolve()
            if resolved not in seen_files:
                seen_files.add(resolved)
                files.append(p)
        elif p.is_dir():
            for child in sorted(p.rglob("test_*.py")):
                resolved = child.resolve()
                if resolved not in seen_files:
                    seen_files.add(resolved)
                    files.append(child)
        else:
            raise FileNotFoundError(f"Test target not found: {raw}")

    run_items: List[Tuple[str, int, int]] = []
    for path in files:
        if path.name in HEAVY_FILES:
            for dotted in _expand_heavy_file(path):
                leaf = dotted.rsplit(".", 1)[-1]
                prio = TARGET_PRIORITY.get(leaf, 15)
                run_items.append((dotted, prio, 0))
        else:
            prio = TARGET_PRIORITY.get(path.name, 50)
            run_items.append((str(path), prio, -path.stat().st_size))

    run_items.sort(key=lambda item: (item[1], item[2], item[0]))
    return [(target, prio) for target, prio, _ in run_items]


def run_target(target: str) -> Tuple[str, int, float, str]:
    """Execute one unittest module, class, or method in an isolated subprocess."""
    start = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", target],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    elapsed = time.perf_counter() - start
    output = (proc.stdout + "\n" + proc.stderr).strip()
    return target, proc.returncode, elapsed, output


def parse_shard(value: str) -> Tuple[int, int]:
    """Parse an `I/N` shard spec into a zero-based (index, total) pair."""
    import re

    match = re.fullmatch(r"\s*(\d+)\s*/\s*(\d+)\s*", value or "")
    if not match:
        raise ValueError(f"Invalid --shard value {value!r}; expected I/N such as 1/2")
    index, total = int(match.group(1)), int(match.group(2))
    if total < 1 or not 1 <= index <= total:
        raise ValueError(f"--shard index out of range: {value!r} (need 1 <= I <= N)")
    return index - 1, total


def parse_workers(value: str) -> int:
    """Parse a positive --workers count."""
    try:
        count = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"Invalid --workers value {value!r}; expected a positive integer")
    if count < 1:
        raise ValueError("--workers must be >= 1")
    return count


def main(argv: Optional[List[str]] = None) -> int:
    """Run discovered unittest targets in parallel and exit non-zero on failure."""
    raw = list(argv) if argv is not None else sys.argv[1:]
    shard_idx, shard_total = 0, 1
    requested_workers: Optional[int] = None
    try:
        while raw and raw[0] in ("--shard", "--workers"):
            if len(raw) < 2:
                raise ValueError(f"{raw[0]} requires a value")
            if raw[0] == "--shard":
                shard_idx, shard_total = parse_shard(raw[1])
            else:
                requested_workers = parse_workers(raw[1])
            raw = raw[2:]
    except ValueError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2

    raw_targets = raw if len(raw) > 0 else ["tests"]
    try:
        items = discover_test_targets(raw_targets)
    except FileNotFoundError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    if not items:
        print("No test targets discovered.", file=sys.stderr)
        return 1

    targets = [target for pos, (target, _) in enumerate(items) if pos % shard_total == shard_idx]
    if not targets:
        print(f"Shard {shard_idx + 1}/{shard_total} has no test targets.", file=sys.stderr)
        return 1
    workers = min(len(targets), requested_workers or max(2, os.cpu_count() or 4))
    t0 = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(run_target, targets))

    total_elapsed = time.perf_counter() - t0
    failures = [row for row in results if row[1] != 0]

    print(f"Ran {len(targets)} test targets across {workers} workers in {total_elapsed:.2f}s "
          f"(passed={len(targets) - len(failures)}, failed={len(failures)})")
    for target, _, dt, _ in sorted(results, key=lambda row: -row[2])[:8]:
        print(f"  {dt:6.2f}s  {target}")

    for target, code, _, out in failures:
        print(f"\n=== FAIL ({code}): {target} ===")
        print(out)

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
