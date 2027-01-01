import unittest
from unittest.mock import patch

from tzero.local_ai_security import (
    build_local_security_prompt,
    get_ollama_setup_plan,
    recommend_ollama_model,
    redact_secrets_for_prompt,
)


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
