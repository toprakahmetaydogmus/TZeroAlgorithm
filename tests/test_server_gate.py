import io
import json
import unittest
import urllib.error
from unittest.mock import patch

from tzero.server_gate import (
    enforce_pro_feature,
    parse_tzero_token_structure,
    verify_remote_pro_access,
)


class _FakeResp:
    def __init__(self, payload: dict):
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class ServerGateTests(unittest.TestCase):
    def test_token_structure_validation(self):
        self.assertTrue(parse_tzero_token_structure("TZERO1.abc.def"))
        self.assertFalse(parse_tzero_token_structure("INVALID.abc.def"))
        self.assertFalse(parse_tzero_token_structure("TZERO1.onlytwo"))

    def test_remote_verify_accepts_valid_server_ok(self):
        with patch("urllib.request.urlopen", return_value=_FakeResp({"ok": True, "plan": "1m"})):
            res = verify_remote_pro_access("TZERO1.payload.sig", feature="pro_proxy", device_id="dev-1")
            self.assertTrue(res["ok"])
            self.assertEqual(res["plan"], "1m")

    def test_remote_verify_fails_closed_on_http_403(self):
        err = urllib.error.HTTPError(
            url="https://tzero-indol.vercel.app/api/pro-verify",
            code=403,
            msg="Forbidden",
            hdrs=None,
            fp=io.BytesIO(json.dumps({"error": "Invalid Ed25519 signature."}).encode("utf-8")),
        )
        with patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaises(PermissionError) as ctx:
                enforce_pro_feature("TZERO1.fake.sig", feature="pro_proxy")
            self.assertIn("Ed25519", str(ctx.exception))

    def test_remote_verify_fails_closed_on_network_error(self):
        with patch("urllib.request.urlopen", side_effect=OSError("offline")):
            res = verify_remote_pro_access("TZERO1.payload.sig", feature="pro_proxy")
            self.assertFalse(res["ok"])
            self.assertIn("unavailable", res["error"])
