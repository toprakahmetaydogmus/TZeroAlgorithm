# -*- coding: utf-8 -*-
"""Unit tests for offline RFC 8032 Ed25519 commercial licensing (tzero.tzero_license)."""

import datetime
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from tzero.tzero_license import (
    COMMUNITY_FEATURES,
    ed25519_sign,
    ed25519_verify,
    format_license_report,
    generate_ed25519_keypair,
    issue_signed_license,
    verify_license,
)


class TestTZeroLicense(unittest.TestCase):
    def test_rfc8032_ed25519_test_vector_1(self):
        seed = bytes.fromhex(
            "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60"
        )
        expected_pub = (
            "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
        )
        expected_sig = (
            "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
            "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"
        )
        priv_hex, pub_hex = generate_ed25519_keypair(seed_bytes=seed)
        self.assertEqual(priv_hex, seed.hex())
        self.assertEqual(pub_hex, expected_pub)

        sig = ed25519_sign(b"", seed)
        self.assertEqual(sig.hex(), expected_sig)
        self.assertTrue(ed25519_verify(b"", sig, bytes.fromhex(pub_hex)))
        self.assertFalse(ed25519_verify(b"tampered", sig, bytes.fromhex(pub_hex)))

    def test_no_license_returns_valid_community_tier(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig = os.getcwd()
            try:
                os.chdir(tmp)
                with patch.dict(os.environ, {}, clear=False):
                    os.environ.pop("TZERO_LICENSE_KEY", None)
                    os.environ.pop("TZERO_LICENSE_FILE", None)
                    with patch("os.path.expanduser", return_value=tmp):
                        status = verify_license()
            finally:
                os.chdir(orig)

        self.assertTrue(status["valid"])
        self.assertEqual(status["tier"], "community")
        self.assertEqual(status["org"], "Community (AGPL-3.0)")
        self.assertEqual(status["seats"], 1)
        self.assertIsNone(status["expires_at"])
        self.assertEqual(status["features"], COMMUNITY_FEATURES)
        self.assertEqual(status["enforce_policy"], {})

    def test_issue_and_verify_team_and_enterprise_licenses(self):
        priv_hex, pub_hex = generate_ed25519_keypair()
        exp = "2035-01-01T00:00:00Z"
        payload = {
            "tier": "enterprise",
            "org": "Acme Robotics",
            "seats": 50,
            "expires_at": exp,
            "features": ["oem_sdk_embedding", "env_policy_templates"],
            "enforce_policy": {
                "require_cloaked_env": True,
                "enforce_boundaries": True,
            },
        }
        token = issue_signed_license(payload, priv_hex)
        self.assertTrue(token.startswith("TZERO1."))
        self.assertEqual(len(token.split(".")), 3)

        before_exp = datetime.datetime(2030, 1, 1, tzinfo=datetime.timezone.utc).timestamp()
        status = verify_license(token, public_key_hex=pub_hex, now=before_exp)
        self.assertTrue(status["valid"])
        self.assertEqual(status["tier"], "enterprise")
        self.assertEqual(status["org"], "Acme Robotics")
        self.assertEqual(status["seats"], 50)
        self.assertEqual(status["expires_at"], exp)
        self.assertEqual(status["features"], ["oem_sdk_embedding", "env_policy_templates"])
        self.assertTrue(status["enforce_policy"]["require_cloaked_env"])
        self.assertTrue(status["enforce_policy"]["enforce_boundaries"])

        report = format_license_report(status)
        self.assertIn("[VALID]", report)
        self.assertIn("ENTERPRISE", report)
        self.assertIn("Acme Robotics", report)
        self.assertIn("require_cloaked_env=True", report)

    def test_expired_tampered_and_malformed_licenses_fail(self):
        priv_hex, pub_hex = generate_ed25519_keypair()
        _, other_pub_hex = generate_ed25519_keypair()

        token = issue_signed_license(
            {
                "tier": "team",
                "org": "Beta Labs",
                "seats": 10,
                "expires_at": "2026-06-01T00:00:00Z",
                "enforce_policy": {"require_cloaked_env": False},
            },
            priv_hex,
        )

        # Wrong key
        wrong_key = verify_license(token, public_key_hex=other_pub_hex, now=1700000000.0)
        self.assertFalse(wrong_key["valid"])
        self.assertIn("signature", wrong_key["reason"].lower())

        # Tampered payload
        p0, p1, p2 = token.split(".")
        tampered_b64 = p1[:-1] + ("A" if p1[-1] != "A" else "B")
        tampered = verify_license(f"{p0}.{tampered_b64}.{p2}", public_key_hex=pub_hex, now=1700000000.0)
        self.assertFalse(tampered["valid"])

        # Expired timestamp
        after_exp = datetime.datetime(2027, 1, 1, tzinfo=datetime.timezone.utc).timestamp()
        expired = verify_license(token, public_key_hex=pub_hex, now=after_exp)
        self.assertFalse(expired["valid"])
        self.assertIn("expired", expired["reason"].lower())
        self.assertIn("[INVALID]", format_license_report(expired))

        # Malformed token
        malformed = verify_license("NOT-A-VALID-TOKEN", public_key_hex=pub_hex)
        self.assertFalse(malformed["valid"])
        self.assertIn("malformed", malformed["reason"].lower())

    def test_tzerolic_file_and_env_loading(self):
        priv_hex, pub_hex = generate_ed25519_keypair()
        token = issue_signed_license(
            {
                "tier": "team",
                "org": "FileOrg",
                "seats": 15,
                "expires_at": "2035-12-31T23:59:59Z",
            },
            priv_hex,
        )
        with tempfile.TemporaryDirectory() as tmp:
            lic_path = os.path.join(tmp, ".tzerolic")
            with open(lic_path, "w", encoding="utf-8") as fh:
                fh.write("# T-Zero Commercial License\n" + token + "\n")

            from_file = verify_license(lic_path, public_key_hex=pub_hex, now=1700000000.0)
            self.assertTrue(from_file["valid"])
            self.assertEqual(from_file["org"], "FileOrg")

            with patch.dict(
                os.environ,
                {"TZERO_LICENSE_KEY": token, "TZERO_LICENSE_PUBLIC_KEY": pub_hex},
                clear=False,
            ):
                from_env = verify_license(now=1700000000.0)
                self.assertTrue(from_env["valid"])
                self.assertEqual(from_env["tier"], "team")
                self.assertEqual(from_env["seats"], 15)


if __name__ == "__main__":
    unittest.main()
