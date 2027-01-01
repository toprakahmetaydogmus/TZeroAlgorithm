"""Transparent, opt-in aggregate savings proof reporter for TZeroAlgorithm.

Privacy Guarantee (explicitly disclosed to users upfront):
  - Shares ONLY 3 numbers: raw_tokens, pruned_tokens, and estimated saved_usd.
  - NEVER sends source code, file paths, repository names, API keys, emails,
    IP addresses, or machine identifiers.
  - Strictly opt-in (disabled unless opt_in=True or TZERO_SAVINGS_PROOF=1).
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Optional

DEFAULT_SAVINGS_ENDPOINT = "https://tzero-indol.vercel.app/api/savings"
DEFAULT_PRICE_PER_1M_USD = 3.0  # Conservative default input-token price (USD / 1M tokens)
DEFAULT_CONSENT_PATH = Path.home() / ".tzero" / "savings_proof_consent.json"

DISCLOSURE_NOTICE = (
    "Transparency Notice: With your opt-in (TZERO_SAVINGS_PROOF=1), T-Zero shares ONLY "
    "3 anonymous aggregate numbers (raw_tokens, pruned_tokens, saved_usd) to our public "
    "proof counter at https://tzero-indol.vercel.app/api/savings. "
    "No source code, file paths, secrets, emails, or device IDs are ever sent."
)

SHORT_PROMPT = (
    "Share anonymous savings totals (ONLY raw_tokens, pruned_tokens, saved_usd — "
    "zero code/PII)? [y/N]: "
)


def _read_consent(consent_path: Path) -> Optional[bool]:
    try:
        data = json.loads(consent_path.read_text(encoding="utf-8"))
        val = data.get("opt_in") if isinstance(data, dict) else None
        return bool(val) if isinstance(val, bool) else None
    except Exception:
        return None


def _write_consent(consent_path: Path, opt_in: bool) -> None:
    try:
        consent_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = consent_path.with_suffix(consent_path.suffix + ".tmp")
        tmp.write_text(json.dumps({"opt_in": bool(opt_in)}, indent=2), encoding="utf-8")
        os.replace(tmp, consent_path)
    except Exception:
        pass


def set_proof_consent(
    enabled: bool,
    consent_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Explicitly enable or disable anonymous savings proof reporting (settings toggle)."""
    path = Path(consent_path) if consent_path is not None else DEFAULT_CONSENT_PATH
    _write_consent(path, bool(enabled))
    return {"opt_in": bool(enabled), "path": str(path)}


def get_proof_consent_status(
    consent_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Return current consent state from env override or saved settings file."""
    env_val = os.environ.get("TZERO_SAVINGS_PROOF", "").strip().lower()
    if env_val in {"1", "true", "yes"}:
        return {"opt_in": True, "source": "env"}
    if env_val in {"0", "false", "no"}:
        return {"opt_in": False, "source": "env"}

    path = Path(consent_path) if consent_path is not None else DEFAULT_CONSENT_PATH
    saved = _read_consent(path)
    if saved is not None:
        return {"opt_in": saved, "source": "settings", "path": str(path)}
    return {"opt_in": None, "source": "unset", "path": str(path)}


def prompt_consent_once(
    consent_path: Optional[Path] = None,
    input_fn: Optional[Callable[[str], str]] = None,
    is_tty: Optional[bool] = None,
) -> bool:
    """Ask at most ONCE in an interactive terminal; never nags or blocks CI."""
    env_val = os.environ.get("TZERO_SAVINGS_PROOF", "").strip().lower()
    if env_val in {"1", "true", "yes"}:
        return True
    if env_val in {"0", "false", "no"}:
        return False

    path = Path(consent_path) if consent_path is not None else DEFAULT_CONSENT_PATH
    saved = _read_consent(path)
    if saved is not None:
        return saved

    tty = sys.stdin.isatty() if is_tty is None else bool(is_tty)
    if not tty and input_fn is None:
        return False

    reader = input_fn if input_fn is not None else input
    try:
        answer = str(reader(SHORT_PROMPT) or "").strip().lower()
    except (EOFError, KeyboardInterrupt):
        answer = ""

    accepted = answer in {"y", "yes", "e", "evet"}
    _write_consent(path, accepted)
    return accepted


def compute_savings_metrics(
    raw_tokens: int,
    pruned_tokens: int,
    price_per_1m_usd: float = DEFAULT_PRICE_PER_1M_USD,
) -> Dict[str, Any]:
    """Compute saved tokens, reduction %, and estimated USD saved."""
    raw = max(0, int(raw_tokens))
    pruned = min(max(0, int(pruned_tokens)), raw)
    saved = raw - pruned
    reduction_pct = round((saved / raw) * 100.0, 2) if raw > 0 else 0.0
    saved_usd = round((saved / 1_000_000.0) * max(0.0, float(price_per_1m_usd)), 4)
    return {
        "raw_tokens": raw,
        "pruned_tokens": pruned,
        "saved_tokens": saved,
        "reduction_pct": reduction_pct,
        "saved_usd": saved_usd,
    }


def is_proof_reporting_enabled(opt_in: Optional[bool] = None) -> bool:
    """Return True only when the user explicitly opts in."""
    if opt_in is not None:
        return bool(opt_in)
    return os.environ.get("TZERO_SAVINGS_PROOF", "").strip().lower() in {"1", "true", "yes"}


def report_savings_proof(
    raw_tokens: int,
    pruned_tokens: int,
    price_per_1m_usd: float = DEFAULT_PRICE_PER_1M_USD,
    opt_in: Optional[bool] = None,
    endpoint: str = DEFAULT_SAVINGS_ENDPOINT,
    timeout: float = 3.0,
) -> Dict[str, Any]:
    """Send ONLY numeric aggregate savings metrics when explicitly opted in."""
    metrics = compute_savings_metrics(raw_tokens, pruned_tokens, price_per_1m_usd)
    if not is_proof_reporting_enabled(opt_in):
        return {"ok": False, "skipped": True, "reason": "opt-in disabled", "metrics": metrics}
    if metrics["raw_tokens"] <= 0:
        return {"ok": False, "skipped": True, "reason": "zero raw_tokens", "metrics": metrics}

    # Strict allowlist: ONLY 3 numeric fields leave the machine.
    payload = json.dumps(
        {
            "raw_tokens": metrics["raw_tokens"],
            "pruned_tokens": metrics["pruned_tokens"],
            "saved_usd": metrics["saved_usd"],
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
            return {"ok": bool(isinstance(data, dict) and data.get("ok")), "data": data, "metrics": metrics}
    except Exception as exc:
        return {"ok": False, "skipped": False, "error": str(exc), "metrics": metrics}


def fetch_public_proof(
    endpoint: str = DEFAULT_SAVINGS_ENDPOINT,
    timeout: float = 4.0,
) -> Dict[str, Any]:
    """Fetch public aggregate proof totals (GET /api/savings)."""
    req = urllib.request.Request(endpoint, headers={"Accept": "application/json"}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
            return data if isinstance(data, dict) else {"ok": False, "error": "Invalid response."}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
