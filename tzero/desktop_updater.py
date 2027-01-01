"""Compatibility entry point and offline version-gate helpers for the updater."""

from __future__ import annotations

import re
from typing import Any, Dict, Tuple


def parse_version(version: str) -> Tuple[int, ...]:
    """Parse a semantic-like version string (e.g. 'v12.4.8') into an integer tuple."""
    cleaned = str(version or "").strip().lstrip("vV")
    parts = [int(p) for p in re.findall(r"\d+", cleaned)]
    return tuple(parts) if parts else (0,)


def is_update_required(current_version: str, min_version: str) -> bool:
    """Return True when current_version is strictly older than min_version."""
    cur = parse_version(current_version)
    req = parse_version(min_version)
    max_len = max(len(cur), len(req))
    cur_padded = cur + (0,) * (max_len - len(cur))
    req_padded = req + (0,) * (max_len - len(req))
    return cur_padded < req_padded


def build_update_notice(
    current_version: str,
    min_version: str,
    download_url: str = "",
) -> Dict[str, Any]:
    """Build a structured, offline-safe update status payload for CLI/GUI callers."""
    required = is_update_required(current_version, min_version)
    return {
        "current_version": str(current_version or "").strip(),
        "min_version": str(min_version or "").strip(),
        "update_required": required,
        "download_url": str(download_url or "").strip(),
        "message": (
            f"Update required: {current_version} -> {min_version} for Pro features."
            if required
            else f"Up to date: {current_version} meets minimum {min_version}."
        ),
    }


def check_on_startup():
    """Continue startup without an update check or installation."""
    return False
