import json
import unittest
from unittest.mock import patch

from tzero.local_ai_security import (
    PRO_FEATURE_ID,
    build_local_security_prompt,
    get_ollama_setup_plan,
    recommend_ollama_model,
    redact_secrets_for_prompt,
    run_local_ollama_security_review,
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


class LocalAiSecurityTests(unittest.TestCase):
    def test_recommend_model_by_hardware_tier(self):
        self.assertEqual(recommend_ollama_model(24.0, 32.0)["model"], "qwen2.5-coder:32b")
        self.assertEqual(recommend_ollama_model(12.0, 16.0)["model"], "qwen2.5-coder:14b")
        self.assertEqual(recommend_ollama_model(8.0, 16.0)["model"], "qwen2.5-coder:7b")
        self.assertEqual(recommend_ollama_model(0.0, 8.0)["model"], "qwen2.5-coder:3b")

    def test_secret_redaction_strips_known_tokens(self):
        raw = "key=sk-1234567890abcdefghijklmnop and tok=ghp_1234567890abcdefghij"
        cleaned = redact_secrets_for_prompt(raw)
        self.assertNotIn("sk-1234567890", cleaned)
        self.assertNotIn("ghp_1234567890", cleaned)
        self.assertEqual(cleaned.count("[REDACTED_SECRET]"), 2)

    def test_setup_plan_respects_ollama_presence_without_running_install(self):
        with patch("shutil.which", return_value=None):
            plan = get_ollama_setup_plan(vram_gb=16.0, ram_gb=32.0, opt_in=True)
            self.assertFalse(plan["ollama_installed"])
            self.assertEqual(plan["recommendation"]["model"], "qwen2.5-coder:14b")
            self.assertTrue(any("ollama.com/download" in c for c in plan["commands"]))

        with patch("shutil.which", return_value="/usr/bin/ollama"):
            plan = get_ollama_setup_plan(vram_gb=24.0, ram_gb=64.0, opt_in=True)
            self.assertTrue(plan["ollama_installed"])
            self.assertEqual(plan["commands"], ["ollama pull qwen2.5-coder:32b"])

    def test_build_local_security_prompt_redacts_findings(self):
        findings = [
            {
                "rule": "SEC-AI-001",
                "file": "app.py",
                "line": 12,
                "message": "Found key sk-abcdefghijklmnop123456",
            }
        ]
        prompt = build_local_security_prompt(findings)
        self.assertIn("[SEC-AI-001] app.py:12", prompt)
        self.assertIn("[REDACTED_SECRET]", prompt)
        self.assertNotIn("sk-abcdefghijklmnop123456", prompt)

    def test_pro_gated_local_ollama_review_requires_valid_license(self):
        with patch("tzero.local_ai_security.enforce_pro_feature", side_effect=PermissionError("Pro required")):
            with self.assertRaises(PermissionError):
                run_local_ollama_security_review([], license_token="TZERO1.bad.sig")

    def test_pro_gated_local_ollama_review_calls_localhost_only_with_redaction(self):
        captured = {}

        def _fake_open(req, timeout=30.0):
            captured["url"] = req.full_url
            captured["body"] = json.loads(req.data.decode("utf-8"))
            return _FakeResp({"response": "Move credential to env var."})

        with patch("tzero.local_ai_security.enforce_pro_feature", return_value={"ok": True}) as gate, patch(
            "urllib.request.urlopen", side_effect=_fake_open
        ):
            res = run_local_ollama_security_review(
                [{"rule": "SEC-AI-001", "file": "x.py", "line": 3, "message": "sk-1234567890abcdefgh"}],
                license_token="TZERO1.valid.sig",
                model="qwen2.5-coder:7b",
            )
            gate.assert_called_once_with(token="TZERO1.valid.sig", feature=PRO_FEATURE_ID, device_id="")
            self.assertTrue(res["ok"])
            self.assertTrue(res["local_only"])
            self.assertTrue(captured["url"].startswith("http://127.0.0.1:11434/"))
            self.assertIn("[REDACTED_SECRET]", captured["body"]["prompt"])
            self.assertNotIn("sk-1234567890abcdefgh", captured["body"]["prompt"])
