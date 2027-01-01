"""Privacy-first (Zero-PII) daily active usage counter."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


def _today_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def hash_machine_id(raw_id: str) -> str:
    """Return a short non-reversible SHA-256 digest so raw IDs are never stored."""
    cleaned = str(raw_id or "anonymous").strip().encode("utf-8")
    return hashlib.sha256(cleaned).hexdigest()[:16]


def _load_store(store_path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(store_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_store(store_path: Path, data: Dict[str, Any]) -> None:
    store_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = store_path.with_suffix(store_path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, store_path)


def record_daily_visit(
    store_path: Path,
    raw_id: str,
    date_str: Optional[str] = None,
) -> Dict[str, Any]:
    """Record a single anonymized visit for the given day and return that day's summary."""
    day = str(date_str or _today_utc()).strip()
    hashed = hash_machine_id(raw_id)
    store = _load_store(store_path)

    entry = store.get(day)
    if not isinstance(entry, dict):
        entry = {"users": [], "total_sessions": 0}

    users = list(entry.get("users") or [])
    if hashed not in users:
        users.append(hashed)

    entry["users"] = users
    entry["total_sessions"] = int(entry.get("total_sessions") or 0) + 1
    store[day] = entry
    _save_store(store_path, store)

    return {
        "date": day,
        "unique_users": len(users),
        "total_sessions": entry["total_sessions"],
    }


def get_daily_summary(
    store_path: Path,
    date_str: Optional[str] = None,
) -> Dict[str, Any]:
    """Return anonymized daily active user and session counts without mutating the store."""
    day = str(date_str or _today_utc()).strip()
    store = _load_store(store_path)
    entry = store.get(day)
    if not isinstance(entry, dict):
        return {"date": day, "unique_users": 0, "total_sessions": 0}
    users = entry.get("users") or []
    return {
        "date": day,
        "unique_users": len(users),
        "total_sessions": int(entry.get("total_sessions") or 0),
    }
