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


# ============================================================================
# 4. PRO TIER GATING, ANTI-ROLLBACK, DEVICE BINDING & ETHEREUM ACTIVATION
# ============================================================================

ETH_WALLET_ADDRESS = "0xF36Cd453f9F2bE91647C006C46ff66fB41d9F0c5"
MANUAL_LICENSE_EMAIL = "toprakahmetileq@gmail.com"
DEFAULT_VERIFIER_URL = "https://tzero-indol.vercel.app/api/verify-eth"
MAX_DEVICES_LIMIT = 3

PRO_PLAN_CATALOG: Dict[str, Dict[str, Any]] = {
    "1m": {"label": "1 Month", "days": 30, "usd": 20.0, "min_usd": 19.40},
    "2m": {"label": "2 Months", "days": 60, "usd": 40.0, "min_usd": 38.80},
    "5m": {"label": "5 Months (1mo bonus)", "days": 150, "usd": 80.0, "min_usd": 77.60},
}


class ProLicenseError(PermissionError):
    """Raised when a gated Pro feature is invoked without a valid Pro license."""


SUPPORTED_CHAINS = ("base", "arbitrum", "ethereum")


def pro_upgrade_message(feature_name: str) -> str:
    """Return the clean, non-annoying upgrade prompt for a gated Pro feature."""
    return (
        f"🔒 {feature_name} requires TZeroAlgorithm Pro. "
        f"Plans: $20/1mo · $40/2mo · $80/5mo (1mo bonus). "
        f"Send USDC on Base/Arbitrum (~$0.01 fee) or ETH/USDC/USDT on Ethereum to {ETH_WALLET_ADDRESS} "
        f"and run: tzero login <TX_HASH> --chain base — "
        f"or email {MANUAL_LICENSE_EMAIL} for a manually issued key/invoice. "
        f"Core AST & standard MCP stay free forever."
    )


def _guard_state_path() -> str:
    home_dir = os.path.expanduser("~")
    return os.path.join(home_dir, ".tzero", "guard_state.json")


def _default_license_save_path() -> str:
    home_dir = os.path.expanduser("~")
    return os.path.join(home_dir, ".tzerolic")


def compute_hardware_fingerprint() -> str:
    """Compute a non-reversible SHA-256 hardware fingerprint for device binding."""
    import platform

    h = hashlib.sha256()
    parts = [
        "tzero-hw-v1",
        platform.system(),
        platform.machine(),
        os.environ.get("COMPUTERNAME") or os.environ.get("HOSTNAME") or "",
        os.environ.get("USERNAME") or os.environ.get("USER") or "",
    ]
    mid_path = "/etc/machine-id"
    if os.path.isfile(mid_path):
        try:
            with open(mid_path, "r", encoding="utf-8", errors="ignore") as fh:
                parts.append(fh.read().strip())
        except OSError:
            pass
    h.update("|".join(parts).encode("utf-8"))
    return h.hexdigest()


def _bind_device_hmac(subject: str, fingerprint: str) -> str:
    return hmac.new(
        fingerprint.encode("utf-8"),
        f"tzero-device-bind:{subject}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _state_seal(state: Dict[str, Any]) -> str:
    """Compute an HMAC-SHA256 integrity seal over guard state bound to this hardware."""
    fp = compute_hardware_fingerprint()
    canonical = json.dumps(
        {
            "last_seen_ts": int(state.get("last_seen_ts", 0) or 0),
            "trial_started_ts": int(state.get("trial_started_ts", 0) or 0),
            "device_hmacs": list(state.get("device_hmacs", [])),
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hmac.new(fp.encode("utf-8"), b"tzero-guard-seal-v1:" + canonical, hashlib.sha256).hexdigest()


def _load_guard_state() -> Dict[str, Any]:
    path = _guard_state_path()
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                stored_seal = data.get("_seal")
                if isinstance(stored_seal, str) and hmac.compare_digest(stored_seal, _state_seal(data)):
                    return data
                # Tampered guard_state.json: mark trial/state compromised (fail closed)
                return {
                    "last_seen_ts": int(time.time()),
                    "trial_started_ts": 1,
                    "device_hmacs": list(data.get("device_hmacs", [])),
                    "_tampered": True,
                }
        except (OSError, json.JSONDecodeError):
            pass
    return {"last_seen_ts": 0, "device_hmacs": []}


def _save_guard_state(state: Dict[str, Any]) -> None:
    path = _guard_state_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        payload = {
            "last_seen_ts": int(state.get("last_seen_ts", 0) or 0),
            "trial_started_ts": int(state.get("trial_started_ts", 0) or 0),
            "device_hmacs": list(state.get("device_hmacs", [])),
        }
        payload["_seal"] = _state_seal(payload)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
    except OSError:
        pass


TRIAL_DAYS = 14


def get_local_trial_status(now: Optional[float] = None) -> Dict[str, Any]:
    """Return status of the automatic 14-day Pro trial (anti-rollback & HMAC tamper protected)."""
    if os.environ.get("TZERO_DISABLE_TRIAL", "").strip().lower() in ("1", "true", "yes"):
        return {
            "trial_active": False,
            "trial_expired": True,
            "days_remaining": 0,
            "reason": "14-day Pro trial disabled by environment policy.",
        }
    now_ts = time.time() if now is None else float(now)
    state = _load_guard_state()
    if state.get("_tampered"):
        return {
            "trial_active": False,
            "trial_expired": True,
            "days_remaining": 0,
            "reason": "Tampered guard state detected; 14-day Pro trial revoked.",
        }
    last_seen = float(state.get("last_seen_ts", 0) or 0)
    if last_seen > 0 and now_ts + 300.0 < last_seen:
        return {
            "trial_active": False,
            "trial_expired": True,
            "days_remaining": 0,
            "reason": "Clock rollback detected; 14-day Pro trial ended.",
        }

    started_ts = float(state.get("trial_started_ts", 0) or 0)
    if started_ts <= 0:
        started_ts = now_ts
        state["trial_started_ts"] = int(started_ts)
    if now_ts > last_seen:
        state["last_seen_ts"] = int(now_ts)
    _save_guard_state(state)

    exp_ts = started_ts + (TRIAL_DAYS * 86_400)
    if now_ts > exp_ts:
        return {
            "trial_active": False,
            "trial_expired": True,
            "days_remaining": 0,
            "expires_at": datetime.datetime.fromtimestamp(exp_ts, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "reason": f"Your {TRIAL_DAYS}-day free Pro trial has ended.",
        }

    remaining = max(1, int((exp_ts - now_ts + 86_399) // 86_400))
    return {
        "trial_active": True,
        "trial_expired": False,
        "days_remaining": remaining,
        "expires_at": datetime.datetime.fromtimestamp(exp_ts, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "reason": f"14-day free Pro trial active ({remaining} day(s) remaining).",
    }


def check_pro_license(
    license_input: Optional[str] = None,
    public_key_hex: Optional[str] = None,
    now: Optional[float] = None,
) -> Dict[str, Any]:
    """Verify whether a valid, non-expired Pro license (or active 14-day trial) is active on this device."""
    status = verify_license(
        license_input=license_input,
        public_key_hex=public_key_hex,
        now=now,
    )
    if not status.get("valid"):
        return {**status, "pro_active": False, "days_remaining": 0}

    tier = str(status.get("tier", "community")).lower()
    if tier == "community":
        trial = get_local_trial_status(now=now)
        if trial.get("trial_active"):
            return {
                **status,
                "tier": "trial",
                "org": "14-Day Free Pro Trial",
                "pro_active": True,
                "trial": True,
                "days_remaining": trial["days_remaining"],
                "expires_at": trial["expires_at"],
                "max_devices": 1,
                "reason": trial["reason"],
            }
        return {
            **status,
            "pro_active": False,
            "trial": False,
            "trial_expired": True,
            "days_remaining": 0,
            "reason": trial["reason"],
        }

    now_ts = time.time() if now is None else float(now)
    # Anti-clock-rollback guard
    state = _load_guard_state()
    last_seen = float(state.get("last_seen_ts", 0) or 0)
    if last_seen > 0 and now_ts + 300.0 < last_seen:
        return {
            **status,
            "valid": False,
            "pro_active": False,
            "days_remaining": 0,
            "reason": "Clock rollback detected; Pro license suspended.",
        }

    # Device limit check (maxDevices: 3)
    fp = compute_hardware_fingerprint()
    subject = str(status.get("org") or status.get("sub") or "pro-user")
    device_hmac = _bind_device_hmac(subject, fp)
    seen_devices = list(state.get("device_hmacs", []))
    max_devices = min(int(status.get("seats", MAX_DEVICES_LIMIT) or MAX_DEVICES_LIMIT), MAX_DEVICES_LIMIT)
    if device_hmac not in seen_devices:
        if len(seen_devices) >= max_devices:
            return {
                **status,
                "valid": False,
                "pro_active": False,
                "days_remaining": 0,
                "reason": f"Device limit exceeded (maxDevices: {max_devices}).",
            }
        seen_devices.append(device_hmac)
        state["device_hmacs"] = seen_devices

    if now_ts > last_seen:
        state["last_seen_ts"] = int(now_ts)
    _save_guard_state(state)

    days_remaining = 0
    exp_raw = status.get("expires_at")
    if exp_raw:
        try:
            exp_ts = _parse_iso8601_utc(str(exp_raw))
            days_remaining = max(0, int((exp_ts - now_ts + 86399) // 86400))
        except Exception:
            days_remaining = 0

    return {
        **status,
        "pro_active": True,
        "days_remaining": days_remaining,
        "max_devices": max_devices,
        "device_hash": device_hmac[:16],
    }


def require_pro_mode(feature_name: str) -> Dict[str, Any]:
    """Gate a Pro feature behind cryptographic license verification.

    Zero mock bypasses: always verifies Ed25519 signature, expiration,
    anti-rollback clock state, and 3-device limit.
    """
    status = check_pro_license()
    if status.get("pro_active"):
        return status
    raise ProLicenseError(pro_upgrade_message(feature_name))


def activate_eth_license(
    tx_hash: str,
    *,
    chain: str = "base",
    renew: bool = False,
    verifier_url: Optional[str] = None,
    timeout: int = 20,
) -> Dict[str, Any]:
    """Submit an on-chain txHash (Base, Arbitrum, or Ethereum) to the verifier and save the token."""
    import urllib.error
    import urllib.request

    cleaned = (tx_hash or "").strip()
    if not cleaned.startswith("0x") or len(cleaned) != 66:
        raise ValueError(
            "Invalid transaction hash. Expected 0x followed by 64 hex characters."
        )

    normalized_chain = (chain or "base").strip().lower()
    if normalized_chain not in SUPPORTED_CHAINS:
        raise ValueError(
            f"Unsupported chain {chain!r}. Choose from: {', '.join(SUPPORTED_CHAINS)}."
        )

    endpoint = (
        verifier_url
        or os.environ.get("TZERO_VERIFIER_URL", "").strip()
        or DEFAULT_VERIFIER_URL
    )
    payload: Dict[str, Any] = {
        "txHash": cleaned,
        "chain": normalized_chain,
        "deviceId": compute_hardware_fingerprint()[:24],
    }
    if renew:
        existing = _resolve_license_input(None)
        if existing:
            payload["existingToken"] = existing

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_text = exc.read().decode("utf-8", errors="ignore")
        try:
            err_json = json.loads(err_text)
            msg = err_json.get("error") or err_text
        except json.JSONDecodeError:
            msg = err_text or f"HTTP {exc.code}"
        raise RuntimeError(f"License verification failed: {msg}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not reach license verifier at {endpoint}: {exc.reason}") from exc

    token = str(body.get("token", "")).strip()
    if not token.startswith(f"{TOKEN_PREFIX}."):
        raise RuntimeError("Verifier returned an invalid license token.")

    save_path = _default_license_save_path()
    with open(save_path, "w", encoding="utf-8") as fh:
        fh.write(f"# TZeroAlgorithm Pro License\n{token}\n")

    return {
        "ok": True,
        "saved_to": save_path,
        "plan": body.get("plan"),
        "days_added": body.get("daysAdded"),
        "expires_at": body.get("expires_at"),
        "max_devices": body.get("maxDevices", MAX_DEVICES_LIMIT),
        "renewed": bool(body.get("renewed", False)),
    }


def activate_manual_license_key(token: str) -> Dict[str, Any]:
    """Verify a manually issued Ed25519 TZERO1.<payload>.<sig> key offline and persist it."""
    cleaned = (token or "").strip()
    if not cleaned.startswith(f"{TOKEN_PREFIX}."):
        raise ValueError("Invalid license key format. Expected TZERO1.<payload>.<sig>.")

    status = check_pro_license(license_input=cleaned)
    if not status.get("pro_active"):
        raise ValueError(f"License key rejected: {status.get('reason', 'Invalid or expired key.')}")

    save_path = _default_license_save_path()
    with open(save_path, "w", encoding="utf-8") as fh:
        fh.write(f"# TZeroAlgorithm Pro License\n{cleaned}\n")

    return {
        "ok": True,
        "saved_to": save_path,
        "plan": status.get("tier"),
        "days_remaining": status.get("days_remaining"),
        "expires_at": status.get("expires_at"),
        "max_devices": status.get("max_devices", MAX_DEVICES_LIMIT),
        "mode": "manual",
    }


def login_license(
    tx_hash_or_key: str,
    *,
    chain: str = "base",
    verifier_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Unified login accepting either a manually issued TZERO1. key or an on-chain TX hash."""
    cleaned = (tx_hash_or_key or "").strip()
    if cleaned.startswith(f"{TOKEN_PREFIX}."):
        return activate_manual_license_key(cleaned)
    return activate_eth_license(cleaned, chain=chain, renew=False, verifier_url=verifier_url)


def deactivate_local_license() -> Dict[str, Any]:
    """Remove the locally stored license token file (reverts to free Core tier)."""
    removed: List[str] = []
    for path in (_default_license_save_path(), os.path.join(os.getcwd(), ".tzerolic")):
        if os.path.isfile(path):
            try:
                os.remove(path)
                removed.append(path)
            except OSError:
                pass
    return {"ok": True, "removed": removed, "tier": "community"}


def get_pro_status_report() -> Dict[str, Any]:
    """Return a structured status dict for `tzero status`."""
    status = check_pro_license()
    if status.get("pro_active"):
        return {
            "active": True,
            "edition": "Pro",
            "plan": status.get("tier", "team"),
            "days_remaining": status.get("days_remaining", 0),
            "expires_at": status.get("expires_at"),
            "max_devices": status.get("max_devices", MAX_DEVICES_LIMIT),
            "reason": status.get("reason", "Valid Pro license active."),
        }
    return {
        "active": False,
        "edition": "Free",
        "plan": "community",
        "days_remaining": 0,
        "expires_at": None,
        "max_devices": 1,
        "wallet": ETH_WALLET_ADDRESS,
        "plans": PRO_PLAN_CATALOG,
        "reason": status.get("reason", "Core AST & standard MCP active (AGPL-3.0)."),
    }
