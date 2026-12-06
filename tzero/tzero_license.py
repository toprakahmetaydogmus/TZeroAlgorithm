# -*- coding: utf-8 -*-
"""Offline RFC 8032 Ed25519 Commercial Licensing & Policy Entitlement Engine for T-Zero.

100% Python stdlib (zero external cryptography dependencies required).
Supports:
  - Pure-Python RFC 8032 Ed25519 keypair generation, signing, and verification
  - Compact signed tokens: ``TZERO1.<b64url_payload>.<b64url_signature>``
  - File loading (``.tzerolic`` / ``TZERO_LICENSE_FILE``) and env var (``TZERO_LICENSE_KEY``)
  - Zero friction for Community users: when no license is configured, returns a
    valid free ``community`` (AGPL-3.0) tier without restricting any free features.
"""

from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any, Dict, List, Optional, Tuple


# ============================================================================
# 1. PURE-PYTHON RFC 8032 ED25519 PRIMITIVES
# ============================================================================

_P = (1 << 255) - 19
_L = (1 << 252) + 27742317777372353535851937790883648493
_D = (-121665 * pow(121666, _P - 2, _P)) % _P
_I = pow(2, (_P - 1) // 4, _P)

_BY = (4 * pow(5, _P - 2, _P)) % _P
_BX = None  # initialized below


def _recover_x(y: int, sign: int) -> int:
    if y >= _P:
        raise ValueError("Invalid Ed25519 y-coordinate")
    u = (y * y - 1) % _P
    v = (_D * y * y + 1) % _P
    # x = u * v^3 * (u * v^7)^((p - 5) / 8) mod p
    v3 = (v * v * v) % _P
    v7 = (v3 * v3 * v) % _P
    x = (u * v3 * pow((u * v7) % _P, (_P - 5) // 8, _P)) % _P
    if (v * x * x) % _P != u:
        x = (x * _I) % _P
    if (v * x * x) % _P != u:
        raise ValueError("Point does not lie on Ed25519 curve")
    if x == 0 and sign == 1:
        raise ValueError("Invalid Ed25519 sign bit for x == 0")
    if (x & 1) != sign:
        x = _P - x
    return x


_BX = _recover_x(_BY, 0)
_B = (_BX, _BY, 1, (_BX * _BY) % _P)
_IDENTITY = (0, 1, 1, 0)


def _point_add(
    p1: Tuple[int, int, int, int], p2: Tuple[int, int, int, int]
) -> Tuple[int, int, int, int]:
    x1, y1, z1, t1 = p1
    x2, y2, z2, t2 = p2
    a = ((y1 - x1) * (y2 - x2)) % _P
    b = ((y1 + x1) * (y2 + x2)) % _P
    c = (2 * t1 * t2 * _D) % _P
    d = (2 * z1 * z2) % _P
    e = (b - a) % _P
    f = (d - c) % _P
    g = (d + c) % _P
    h = (b + a) % _P
    return (e * f) % _P, (g * h) % _P, (f * g) % _P, (e * h) % _P


def _point_mul(
    p: Tuple[int, int, int, int], s: int
) -> Tuple[int, int, int, int]:
    res = _IDENTITY
    addend = p
    k = s
    while k > 0:
        if k & 1:
            res = _point_add(res, addend)
        addend = _point_add(addend, addend)
        k >>= 1
    return res


def _point_equal(
    p1: Tuple[int, int, int, int], p2: Tuple[int, int, int, int]
) -> bool:
    return (
        (p1[0] * p2[2] - p2[0] * p1[2]) % _P == 0
        and (p1[1] * p2[2] - p2[1] * p1[2]) % _P == 0
    )


def _point_encode(p: Tuple[int, int, int, int]) -> bytes:
    z_inv = pow(p[2], _P - 2, _P)
    x = (p[0] * z_inv) % _P
    y = (p[1] * z_inv) % _P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def _point_decode(data: bytes) -> Tuple[int, int, int, int]:
    if len(data) != 32:
        raise ValueError("Ed25519 point must be 32 bytes")
    raw = int.from_bytes(data, "little")
    sign = (raw >> 255) & 1
    y = raw & ((1 << 255) - 1)
    x = _recover_x(y, sign)
    return (x, y, 1, (x * y) % _P)


def _expand_seed(seed: bytes) -> Tuple[int, bytes]:
    if len(seed) != 32:
        raise ValueError("Ed25519 private seed must be 32 bytes")
    digest = hashlib.sha512(seed).digest()
    scalar = int.from_bytes(digest[:32], "little")
    scalar &= (1 << 254) - 8
    scalar |= 1 << 254
    return scalar, digest[32:64]


def _ed25519_public_from_seed(seed: bytes) -> bytes:
    scalar, _ = _expand_seed(seed)
    return _point_encode(_point_mul(_B, scalar))


def ed25519_sign(message: bytes, seed: bytes) -> bytes:
    """Sign ``message`` using a 32-byte Ed25519 private seed (RFC 8032)."""
    scalar, prefix = _expand_seed(seed)
    pk = _point_encode(_point_mul(_B, scalar))
    r = int.from_bytes(hashlib.sha512(prefix + message).digest(), "little") % _L
    r_bytes = _point_encode(_point_mul(_B, r))
    k = int.from_bytes(hashlib.sha512(r_bytes + pk + message).digest(), "little") % _L
    s = (r + k * scalar) % _L
    return r_bytes + s.to_bytes(32, "little")


def ed25519_verify(message: bytes, signature: bytes, public_key: bytes) -> bool:
    """Verify an RFC 8032 Ed25519 signature."""
    if len(public_key) != 32 or len(signature) != 64:
        return False
    try:
        a_pt = _point_decode(public_key)
        r_bytes = signature[:32]
        r_pt = _point_decode(r_bytes)
        s = int.from_bytes(signature[32:], "little")
        if s >= _L:
            return False
    except ValueError:
        return False

    k = int.from_bytes(hashlib.sha512(r_bytes + public_key + message).digest(), "little") % _L
    lhs = _point_mul(_B, s)
    rhs = _point_add(r_pt, _point_mul(a_pt, k))
    return _point_equal(lhs, rhs)


# ============================================================================
# 2. LICENSE SCHEMA, DEFAULTS & HELPERS
# ============================================================================

TOKEN_PREFIX = "TZERO1"
VALID_TIERS = ("community", "team", "enterprise")

COMMUNITY_FEATURES: List[str] = [
    "ast_pruning",
    "zero_leak_security",
    "mcp_server",
    "local_ci",
    "env_cloak",
    "semantic_search",
]

TIER_DEFAULT_FEATURES: Dict[str, List[str]] = {
    "community": list(COMMUNITY_FEATURES),
    "team": list(COMMUNITY_FEATURES) + [
        "agpl_commercial_exemption",
        "env_policy_templates",
        "intune_gpo_rollout",
        "priority_support",
    ],
    "enterprise": list(COMMUNITY_FEATURES) + [
        "agpl_commercial_exemption",
        "env_policy_templates",
        "intune_gpo_rollout",
        "oem_sdk_embedding",
        "custom_installers",
        "dedicated_onboarding",
    ],
}

# Official Siber Akademi T-Zero Commercial License Verification Public Key (Ed25519)
DEFAULT_PUBLIC_KEY_HEX = (
    "64858fd8272de4c8e20134bd329176350255998f06aa6187a95228433e993225"
)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    if not isinstance(text, str) or not text:
        raise ValueError("Empty base64url segment")
    padded = text + ("=" * ((4 - len(text) % 4) % 4))
    return base64.urlsafe_b64decode(padded.encode("ascii"))


def _parse_hex_key(key_hex: str, expected_bytes: int, label: str) -> bytes:
    if not isinstance(key_hex, str):
        raise ValueError(f"{label} must be a hex string")
    cleaned = key_hex.strip()
    try:
        raw = bytes.fromhex(cleaned)
    except ValueError as exc:
        raise ValueError(f"Invalid hex encoding for {label}") from exc
    if label == "private_key_hex" and len(raw) == 64:
        # Accept NaCl/libsodium 64-byte (seed || pubkey) format transparently
        raw = raw[:32]
    if len(raw) != expected_bytes:
        raise ValueError(f"{label} must decode to {expected_bytes} bytes")
    return raw


def _parse_iso8601_utc(value: str) -> float:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("expires_at must be a non-empty ISO-8601 string")
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    else:
        dt = dt.astimezone(datetime.timezone.utc)
    return dt.timestamp()


def _community_status(reason: str = "No commercial license configured; running free Community (AGPL-3.0) tier.") -> Dict[str, Any]:
    return {
        "valid": True,
        "tier": "community",
        "org": "Community (AGPL-3.0)",
        "seats": 1,
        "expires_at": None,
        "features": list(COMMUNITY_FEATURES),
        "enforce_policy": {},
        "reason": reason,
    }


def _invalid_status(
    reason: str,
    tier: str = "community",
    org: str = "Unlicensed",
    seats: int = 1,
    expires_at: Optional[str] = None,
    features: Optional[List[str]] = None,
    enforce_policy: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    return {
        "valid": False,
        "tier": tier if tier in VALID_TIERS else "community",
        "org": org,
        "seats": seats,
        "expires_at": expires_at,
        "features": list(features) if isinstance(features, list) else list(COMMUNITY_FEATURES),
        "enforce_policy": dict(enforce_policy) if isinstance(enforce_policy, dict) else {},
        "reason": reason,
    }


def _resolve_license_input(license_input: Optional[str]) -> Optional[str]:
    if license_input is not None:
        candidate = license_input.strip()
        if not candidate:
            return None
        if not candidate.startswith(f"{TOKEN_PREFIX}.") and os.path.isfile(candidate):
            try:
                with open(candidate, "r", encoding="utf-8") as fh:
                    return _extract_token_from_file_text(fh.read())
            except OSError:
                return candidate
        return candidate

    env_key = os.environ.get("TZERO_LICENSE_KEY", "").strip()
    if env_key:
        return env_key

    candidate_paths: List[str] = []
    env_file = os.environ.get("TZERO_LICENSE_FILE", "").strip()
    if env_file:
        candidate_paths.append(env_file)
    candidate_paths.append(os.path.join(os.getcwd(), ".tzerolic"))
    home_dir = os.path.expanduser("~")
    if home_dir:
        candidate_paths.append(os.path.join(home_dir, ".tzerolic"))

    for path in candidate_paths:
        if path and os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    tok = _extract_token_from_file_text(fh.read())
                if tok:
                    return tok
            except OSError:
                continue
    return None


def _extract_token_from_file_text(content: str) -> str:
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if line and not line.startswith("#"):
            return line
    return ""


# ============================================================================
# 3. PUBLIC LICENSING API
# ============================================================================

def generate_ed25519_keypair(seed_bytes: Optional[bytes] = None) -> Tuple[str, str]:
    """Generate an Ed25519 keypair as ``(private_key_hex, public_key_hex)``."""
    seed = secrets.token_bytes(32) if seed_bytes is None else bytes(seed_bytes)
    if len(seed) != 32:
        raise ValueError("seed_bytes must be exactly 32 bytes")
    pub = _ed25519_public_from_seed(seed)
    return seed.hex(), pub.hex()


def issue_signed_license(payload: Dict[str, Any], private_key_hex: str) -> str:
    """Validate license schema, serialize payload canonically, and sign with Ed25519."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    tier = str(payload.get("tier", "team")).strip().lower()
    if tier not in VALID_TIERS:
        raise ValueError(f"Unsupported license tier: {tier!r}")

    org = str(payload.get("org", "")).strip()
    if not org:
        raise ValueError("payload['org'] must be a non-empty organization name")

    seats_raw = payload.get("seats", 1)
    if isinstance(seats_raw, bool) or not isinstance(seats_raw, int) or seats_raw < 1:
        raise ValueError("payload['seats'] must be a positive integer")

    expires_at = payload.get("expires_at")
    if expires_at is not None:
        _parse_iso8601_utc(str(expires_at))
        expires_at = str(expires_at).strip()

    features_raw = payload.get("features")
    if features_raw is None:
        features = list(TIER_DEFAULT_FEATURES[tier])
    elif isinstance(features_raw, list) and all(isinstance(f, str) for f in features_raw):
        features = list(features_raw)
    else:
        raise ValueError("payload['features'] must be a list of feature strings")

    policy_raw = payload.get("enforce_policy", {})
    if not isinstance(policy_raw, dict):
        raise ValueError("payload['enforce_policy'] must be a dictionary")

    normalized: Dict[str, Any] = {
        "tier": tier,
        "org": org,
        "seats": seats_raw,
        "expires_at": expires_at,
        "features": features,
        "enforce_policy": dict(policy_raw),
    }
    for extra_k, extra_v in payload.items():
        if extra_k not in normalized:
            normalized[extra_k] = extra_v

    seed = _parse_hex_key(private_key_hex, 32, "private_key_hex")
    payload_bytes = json.dumps(
        normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    b64_payload = _b64url_encode(payload_bytes)
    signing_input = f"{TOKEN_PREFIX}.{b64_payload}".encode("ascii")
    sig_bytes = ed25519_sign(signing_input, seed)
    return f"{TOKEN_PREFIX}.{b64_payload}.{_b64url_encode(sig_bytes)}"


def verify_license(
    license_input: Optional[str] = None,
    public_key_hex: Optional[str] = None,
    now: Optional[float] = None,
) -> Dict[str, Any]:
    """Verify a T-Zero commercial license offline.

    When no license is configured, returns a valid free ``community`` tier status
    so open-source / individual Community users are never restricted.
    """
    token = _resolve_license_input(license_input)
    if token is None:
        return _community_status()

    parts = token.split(".")
    if len(parts) != 3 or parts[0] != TOKEN_PREFIX:
        return _invalid_status("Malformed license format: expected TZERO1.<payload>.<sig>.")

    _, b64_payload, b64_sig = parts
    try:
        payload_bytes = _b64url_decode(b64_payload)
        sig_bytes = _b64url_decode(b64_sig)
    except Exception:
        return _invalid_status("Malformed base64url encoding in license token.")

    pub_hex = (
        public_key_hex
        or os.environ.get("TZERO_LICENSE_PUBLIC_KEY", "").strip()
        or DEFAULT_PUBLIC_KEY_HEX
    )
    try:
        pub_bytes = _parse_hex_key(pub_hex, 32, "public_key_hex")
    except ValueError as exc:
        return _invalid_status(f"Invalid public verification key: {exc}")

    try:
        payload = json.loads(payload_bytes.decode("utf-8"))
    except Exception:
        return _invalid_status("License payload is not valid UTF-8 JSON.")

    if not isinstance(payload, dict):
        return _invalid_status("License payload must be a JSON object.")

    tier = str(payload.get("tier", "")).strip().lower()
    org = str(payload.get("org", "")).strip() or "Unknown"
    seats = payload.get("seats", 1)
    expires_at = payload.get("expires_at")
    features = payload.get("features")
    enforce_policy = payload.get("enforce_policy", {})

    signing_input = f"{TOKEN_PREFIX}.{b64_payload}".encode("ascii")
    if not hmac.compare_digest(
        bytes([1 if ed25519_verify(signing_input, sig_bytes, pub_bytes) else 0]),
        b"\x01",
    ):
        return _invalid_status(
            "Ed25519 signature verification failed.",
            tier=tier,
            org=org,
            seats=seats if isinstance(seats, int) and seats >= 1 else 1,
            expires_at=expires_at if isinstance(expires_at, str) else None,
            features=features if isinstance(features, list) else None,
            enforce_policy=enforce_policy if isinstance(enforce_policy, dict) else None,
        )

    if tier not in VALID_TIERS:
        return _invalid_status(f"Unsupported license tier: {tier!r}", org=org)
    if isinstance(seats, bool) or not isinstance(seats, int) or seats < 1:
        return _invalid_status("Invalid seat count in license payload.", tier=tier, org=org)
    if features is None:
        features = list(TIER_DEFAULT_FEATURES[tier])
    elif not isinstance(features, list) or not all(isinstance(f, str) for f in features):
        return _invalid_status("Invalid features list in license payload.", tier=tier, org=org, seats=seats)
    if not isinstance(enforce_policy, dict):
        return _invalid_status("Invalid enforce_policy object in license payload.", tier=tier, org=org, seats=seats)

    if expires_at is not None:
        try:
            exp_ts = _parse_iso8601_utc(str(expires_at))
        except Exception:
            return _invalid_status("Invalid ISO-8601 expires_at timestamp.", tier=tier, org=org, seats=seats)
        now_ts = time.time() if now is None else float(now)
        if now_ts > exp_ts:
            return _invalid_status(
                f"License expired at {expires_at}.",
                tier=tier,
                org=org,
                seats=seats,
                expires_at=str(expires_at),
                features=features,
                enforce_policy=enforce_policy,
            )

    return {
        "valid": True,
        "tier": tier,
        "org": org,
        "seats": seats,
        "expires_at": str(expires_at) if expires_at is not None else None,
        "features": list(features),
        "enforce_policy": dict(enforce_policy),
        "reason": f"Valid {tier} license for {org}.",
    }


def format_license_report(status: Dict[str, Any]) -> str:
    """Format a verified license status dict as a concise human-readable report."""
    valid = bool(status.get("valid", False))
    badge = "VALID" if valid else "INVALID"
    tier = str(status.get("tier", "community")).upper()
    org = str(status.get("org", "Community (AGPL-3.0)"))
    seats = status.get("seats", 1)
    expires_at = status.get("expires_at") or "Never (Perpetual / AGPL-3.0)"
    features = status.get("features") or []
    policy = status.get("enforce_policy") or {}
    reason = str(status.get("reason", ""))

    lines = [
        f"T-Zero License Status: [{badge}]",
        f"- Tier: {tier}",
        f"- Organization: {org}",
        f"- Seats: {seats}",
        f"- Expires At: {expires_at}",
        f"- Features: {', '.join(features) if features else 'none'}",
    ]
    if policy:
        policy_str = ", ".join(f"{k}={v}" for k, v in sorted(policy.items()))
        lines.append(f"- Enforce Policy: {policy_str}")
    if reason:
        lines.append(f"- Details: {reason}")
    return "\n".join(lines)
