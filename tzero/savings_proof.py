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
import urllib.request
from typing import Any, Dict, Optional

DEFAULT_SAVINGS_ENDPOINT = "https://tzero-indol.vercel.app/api/savings"
DEFAULT_PRICE_PER_1M_USD = 3.0  # Conservative default input-token price (USD / 1M tokens)

DISCLOSURE_NOTICE = (
    "Transparency Notice: With your opt-in (TZERO_SAVINGS_PROOF=1), T-Zero shares ONLY "
    "3 anonymous aggregate numbers (raw_tokens, pruned_tokens, saved_usd) to our public "
    "proof counter at https://tzero-indol.vercel.app/api/savings. "
    "No source code, file paths, secrets, emails, or device IDs are ever sent."
)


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
