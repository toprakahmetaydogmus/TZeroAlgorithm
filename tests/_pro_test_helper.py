# -*- coding: utf-8 -*-
"""Test-only helper that issues an ephemeral Ed25519 Pro license token.

Uses the real RFC 8032 Ed25519 keygen/signing code in tzero.tzero_license;
no mock bypasses exist in production code.
"""

from __future__ import annotations

import os
from typing import Dict

from tzero.tzero_license import generate_ed25519_keypair, issue_signed_license

_CACHE: Dict[str, str] | None = None


def get_test_pro_env() -> Dict[str, str]:
    """Return env vars containing a valid ephemeral Pro Ed25519 license + public key."""
    global _CACHE
    if _CACHE is None:
        priv_hex, pub_hex = generate_ed25519_keypair()
        token = issue_signed_license(
            {
                "tier": "team",
                "org": "T-Zero Unit Test Suite",
                "seats": 3,
                "expires_at": "2035-01-01T00:00:00Z",
            },
            priv_hex,
        )
        _CACHE = {
            "TZERO_LICENSE_KEY": token,
            "TZERO_LICENSE_PUBLIC_KEY": pub_hex,
        }
    return dict(_CACHE)


def with_test_pro_env() -> Dict[str, str]:
    """Return a copy of os.environ merged with a valid ephemeral Pro test license."""
    env = dict(os.environ)
    env.update(get_test_pro_env())
    return env
