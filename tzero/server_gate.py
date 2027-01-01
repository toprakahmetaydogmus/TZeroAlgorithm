"""Fail-closed server-side Pro license verification client for TZeroAlgorithm."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

DEFAULT_VERIFY_URL = "https://tzero-indol.vercel.app/api/pro-verify"


def parse_tzero_token_structure(token: str) -> bool:
    """Validate basic TZERO1.<payload>.<sig> structure without trusting claims."""
    parts = str(token or "").strip().split(".")
    return len(parts) == 3 and parts[0] == "TZERO1" and all(bool(p) for p in parts[1:])


def verify_remote_pro_access(
    token: str,
    feature: str = "",
    device_id: str = "",
    endpoint: str = DEFAULT_VERIFY_URL,
    timeout: float = 5.0,
) -> Dict[str, Any]:
    """Verify a TZERO1 token against the remote Ed25519 + KV server (fail-closed)."""
    cleaned = str(token or "").strip()
    if not parse_tzero_token_structure(cleaned):
        return {"ok": False, "error": "Invalid or missing TZERO1 license token."}

    payload = json.dumps(
        {
            "token": cleaned,
            "feature": str(feature or "").strip(),
            "deviceId": str(device_id or "").strip(),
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
            if isinstance(data, dict) and data.get("ok") is True:
                return data
            return {"ok": False, "error": "Server rejected license token."}
    except urllib.error.HTTPError as exc:
        try:
            err_body = json.loads(exc.read().decode("utf-8", "replace"))
            msg = str(err_body.get("error") or f"HTTP {exc.code}")
        except Exception:
            msg = f"HTTP {exc.code}"
        return {"ok": False, "error": msg}
    except Exception as exc:
        return {"ok": False, "error": f"Server verification unavailable: {exc}"}


def enforce_pro_feature(
    token: str,
    feature: str,
    device_id: str = "",
    endpoint: str = DEFAULT_VERIFY_URL,
    timeout: float = 5.0,
) -> Optional[Dict[str, Any]]:
    """Raise PermissionError when remote server rejects the Pro license or feature."""
    res = verify_remote_pro_access(
        token=token,
        feature=feature,
        device_id=device_id,
        endpoint=endpoint,
        timeout=timeout,
    )
    if not res.get("ok"):
        raise PermissionError(str(res.get("error") or "Pro license verification failed."))
    return res
