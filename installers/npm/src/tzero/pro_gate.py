"""Unified Pro release gate combining version checks, Zero-PII usage, and feedback."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from tzero.daily_usage import record_daily_visit
from tzero.desktop_updater import build_update_notice
from tzero.feedback import build_feedback_banner


def evaluate_release_gate(
    current_version: str,
    min_version: str,
    machine_id: str,
    usage_store: Optional[Path] = None,
    download_url: str = "https://github.com/toprakahmet/TZeroAlgorithm/releases/latest",
    date_str: Optional[str] = None,
) -> Dict[str, Any]:
    """Evaluate version compliance, optionally record anonymized daily usage, and return notice."""
    update = build_update_notice(
        current_version=current_version,
        min_version=min_version,
        download_url=download_url,
    )
    usage: Optional[Dict[str, Any]] = None
    if usage_store is not None:
        usage = record_daily_visit(
            store_path=Path(usage_store),
            raw_id=machine_id,
            date_str=date_str,
        )

    return {
        "allowed": not update["update_required"],
        "update": update,
        "usage": usage,
        "feedback_banner": build_feedback_banner(version=current_version),
    }
