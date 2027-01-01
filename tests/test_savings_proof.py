import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tzero.savings_proof import (
    DISCLOSURE_NOTICE,
    compute_savings_metrics,
    fetch_public_proof,
    get_disclosure_notice,
    get_proof_consent_status,
    prompt_consent_once,
    report_savings_proof,
    set_proof_consent,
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


class SavingsProofTests(unittest.TestCase):
    def test_disclosure_notice_states_privacy_guarantees(self):
        self.assertIn("TZERO_SAVINGS_PROOF=1", DISCLOSURE_NOTICE)
        self.assertIn("raw_tokens", DISCLOSURE_NOTICE)
        self.assertIn("NO IP address", DISCLOSURE_NOTICE)

    def test_localized_disclosure_notices_cover_all_supported_languages(self):
        for lang, marker in [
            ("en", "NO IP address"),
            ("tr", "IP adresiniz"),
            ("ja", "IPアドレス"),
            ("zh", "IP 地址"),
        ]:
            notice = get_disclosure_notice(lang)
            self.assertIn("TZERO_SAVINGS_PROOF=1", notice)
            self.assertIn(marker, notice)
        self.assertEqual(get_disclosure_notice("xx-UNKNOWN"), DISCLOSURE_NOTICE)

    def test_compute_savings_metrics_exact_math(self):
        m = compute_savings_metrics(raw_tokens=1_000_000, pruned_tokens=120_000, price_per_1m_usd=3.0)
        self.assertEqual(m["saved_tokens"], 880_000)
        self.assertEqual(m["reduction_pct"], 88.0)
        self.assertEqual(m["saved_usd"], 2.64)

    def test_opt_out_by_default_makes_no_network_call(self):
        with patch("urllib.request.urlopen", side_effect=AssertionError("unexpected network")):
            res = report_savings_proof(100_000, 12_000, opt_in=False)
            self.assertFalse(res["ok"])
            self.assertTrue(res["skipped"])

    def test_opt_in_sends_only_three_numeric_fields(self):
        captured = {}

        def _fake_open(req, timeout=3.0):
            captured["body"] = json.loads(req.data.decode("utf-8"))
            return _FakeResp({"ok": True})

        with patch("urllib.request.urlopen", side_effect=_fake_open):
            res = report_savings_proof(500_000, 50_000, price_per_1m_usd=3.0, opt_in=True)
            self.assertTrue(res["ok"])
            self.assertEqual(set(captured["body"].keys()), {"raw_tokens", "pruned_tokens", "saved_usd"})
            self.assertEqual(captured["body"]["raw_tokens"], 500_000)
            self.assertEqual(captured["body"]["pruned_tokens"], 50_000)

    def test_fetch_public_proof_returns_aggregate_json(self):
        sample = {"ok": True, "runs": 12, "saved_tokens": 5_000_000, "avg_reduction_pct": 88.0, "saved_usd": 15.0}
        with patch("urllib.request.urlopen", return_value=_FakeResp(sample)):
            out = fetch_public_proof()
            self.assertTrue(out["ok"])
            self.assertEqual(out["runs"], 12)

    def test_prompt_consent_once_never_nags_and_respects_non_tty(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "consent.json"
            # Non-TTY never prompts and defaults to False
            self.assertFalse(prompt_consent_once(consent_path=path, is_tty=False))
            self.assertFalse(path.exists())

            calls = []

            def _say_yes(msg):
                calls.append(msg)
                return "y"

            # Asks once and persists choice
            self.assertTrue(prompt_consent_once(consent_path=path, input_fn=_say_yes, is_tty=True))
            self.assertTrue(prompt_consent_once(consent_path=path, input_fn=_say_yes, is_tty=True))
            self.assertEqual(len(calls), 1)

    def test_settings_toggle_enables_and_disables_consent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "consent.json"
            self.assertIsNone(get_proof_consent_status(path)["opt_in"])
            set_proof_consent(True, path)
            self.assertTrue(get_proof_consent_status(path)["opt_in"])
            set_proof_consent(False, path)
            self.assertFalse(get_proof_consent_status(path)["opt_in"])
