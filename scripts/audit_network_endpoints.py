# -*- coding: utf-8 -*-
"""Static network-endpoint disclosure audit for the runtime package.

Scans ``tzero/`` (and optionally the bundled npm mirror) for hard-coded
``http(s)://`` hostnames and classifies each host as:

* ``loopback``      -- local-only endpoints (127.0.0.1, localhost, ::1)
* ``documentation`` -- links, badges, templates, CLI messages, doc URLs
* ``runtime``       -- hosts that an explicit user action can contact
* ``unknown``       -- not in the allowlist (exit non-zero with --strict)

Usage:
    python scripts/audit_network_endpoints.py
    python scripts/audit_network_endpoints.py --json
    python scripts/audit_network_endpoints.py --strict
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Dict, List, Optional

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1", "[::1]"})

# Links, badges, templates and CLI help text. Visual only, not contacted by default.
DOCUMENTATION_HOSTS = frozenset({
    "github.com", "raw.githubusercontent.com", "img.shields.io", "tzero-indol.vercel.app",
    "hopp.bio", "linkedin.com", "www.linkedin.com", "pypi.org", "reddit.com", "www.reddit.com",
    "huggingface.co", "build.nvidia.com", "twitter.com", "news.ycombinator.com", "glama.ai",
    "www.producthunt.com", "npmjs.com", "www.npmjs.com", "superdesign.dev", "m8ven.ai",
    "etherscan.io", "api.whatsapp.com", "w3.org", "www.w3.org", "no-color.org",
    "json.schemastore.org", "editorconfig.org", "fonts.googleapis.com", "fonts.gstatic.com",
    "example.com", "www.example.com", "app.example.com", "api.service.com",
    "api.gateway.internal", "discord.com", "discordapp.com", "ollama.com",
})

# Contacted only by explicit user action or on-demand lookups documented in PRIVACY.md.
RUNTIME_HOSTS = frozenset({
    "api.github.com", "pypistats.org", "api.npmjs.org", "integrate.api.nvidia.com",
    "ai.api.nvidia.com", "api.openai.com", "api.anthropic.com", "generativelanguage.googleapis.com",
    "openrouter.ai", "hooks.slack.com",
})

URL_HOST_RE = re.compile(r"https?://([A-Za-z0-9._-]+)")


def classify_host(host: str) -> str:
    """Return ``loopback``, ``documentation``, ``runtime`` or ``unknown``."""
    h = host.lower().strip(".")
    if h in LOOPBACK_HOSTS:
        return "loopback"
    if h in DOCUMENTATION_HOSTS:
        return "documentation"
    if h in RUNTIME_HOSTS:
        return "runtime"
    return "unknown"


def scan_python_sources(roots: List[pathlib.Path]) -> Dict[str, int]:
    """Return {host: occurrence count} across all .py files under the roots."""
    counts: Dict[str, int] = {}
    for root in roots:
        if not root.exists():
            continue
        for py_file in sorted(root.rglob("*.py")):
            text = py_file.read_text(encoding="utf-8", errors="ignore")
            # Undo regex-escaped dots (``hooks\.slack\.com``) before host matching.
            normalized = text.replace(r"\.", ".")
            for match in URL_HOST_RE.finditer(normalized):
                host = match.group(1).lower().rstrip(".")
                counts[host] = counts.get(host, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def build_report(roots: Optional[List[pathlib.Path]] = None) -> Dict[str, object]:
    """Build the host inventory report with per-host classification."""
    targets = roots if roots is not None else [ROOT_DIR / "tzero"]
    counts = scan_python_sources(targets)
    hosts = []
    for host, count in counts.items():
        category = classify_host(host)
        hosts.append({"host": host, "count": count, "category": category, "allowed": category != "unknown"})
    unknown = [h["host"] for h in hosts if not h["allowed"]]
    files_scanned = sum(1 for root in targets if root.exists() for _ in root.rglob("*.py"))
    return {
        "roots": [str(r) for r in targets],
        "files_scanned": files_scanned,
        "hosts": hosts,
        "unknown_hosts": unknown,
        "ok": not unknown,
    }


def format_text(report: Dict[str, object]) -> str:
    """Human-readable summary table."""
    lines = [f"Network endpoint audit: {report['files_scanned']} Python files scanned"]
    by_cat: Dict[str, List[Dict[str, object]]] = {"loopback": [], "runtime": [], "documentation": [], "unknown": []}
    for item in report["hosts"]:
        by_cat[item["category"]].append(item)
    for cat in ("loopback", "runtime", "documentation", "unknown"):
        if by_cat[cat]:
            lines.append(f"[{cat}]")
            for item in by_cat[cat]:
                lines.append(f"  {item['host']} ({item['count']})")
    if report["unknown_hosts"]:
        lines.append("UNKNOWN HOSTS: " + ", ".join(report["unknown_hosts"]))
    else:
        lines.append("OK: all hosts are allowlisted.")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Audit hard-coded network hosts in the runtime package")
    parser.add_argument("--root", action="append", default=None, help="Directory to scan (repeatable; default: tzero/)")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    parser.add_argument("--strict", action="store_true", help="Exit 1 when unknown hosts are found")
    args = parser.parse_args(argv)

    roots = [pathlib.Path(r).resolve() for r in args.root] if args.root else None
    report = build_report(roots)
    print(json.dumps(report, indent=2) if args.json else format_text(report))
    if args.strict and report["unknown_hosts"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
