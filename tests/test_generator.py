# -*- coding: utf-8 -*-
"""Unit tests for prompt template engine and context tree generation."""

import importlib.util
import unittest
from unittest import mock

_HAS_TIKTOKEN = importlib.util.find_spec("tiktoken") is not None
import tzero.tzero_v3 as tzero_v3
from tzero.tzero_v3 import (
    TemplateEngine,
    count_tokens_precise,
    get_budgeted_snippets,
    generate_offline_context,
)


class TestGenerator(unittest.TestCase):
    def test_template_engine_render(self):
        engine = TemplateEngine()
        rendered = engine.render({
            "PROJECT_NAME": "AlphaBot",
            "MODULES_REFERENCE": "### Core Modules",
            "HALLUCINATION_GUARDRAILS": "Do not fabricate code."
        })
        self.assertIn("# AlphaBot Context Tree", rendered)
        self.assertIn("### Core Modules", rendered)
        self.assertIn("Do not fabricate code.", rendered)

    @unittest.skipUnless(_HAS_TIKTOKEN, "tiktoken not installed")
    def test_count_tokens_precise(self):
        import tiktoken
        text = "Hello world! This is a test for token estimation across programming interfaces and type hints."
        toks = count_tokens_precise(text, "gpt-4o")
        expected_o200k = len(tiktoken.get_encoding("o200k_base").encode(text))
        self.assertEqual(toks, expected_o200k)
        self.assertNotEqual(toks, len(text) // 4)

        toks_claude = count_tokens_precise(text, "claude-3-7-sonnet")
        expected_cl100k = len(tiktoken.get_encoding("cl100k_base").encode(text))
        self.assertEqual(toks_claude, expected_cl100k)

    def test_count_tokens_precise_fallback(self):
        from unittest import mock
        from tzero import tzero_v3
        text = "Hello world! Fallback estimation check."
        with mock.patch.dict("sys.modules", {"tiktoken": None}):
            if hasattr(tzero_v3, "_BPE_ENCODING_CACHE"):
                tzero_v3._BPE_ENCODING_CACHE.clear()
            toks = tzero_v3.count_tokens_precise(text, "gpt-4o")
            self.assertEqual(toks, max(1, len(text) // 4))

    def test_get_budgeted_snippets(self):
        selected = ["main.py", "utils.py"]
        snippets = {
            "main.py": "def main(): pass",
            "utils.py": "def helper(): pass",
        }
        budgeted = get_budgeted_snippets(selected, snippets)
        self.assertIn("main.py", budgeted)
        self.assertIn("utils.py", budgeted)

    def test_get_budgeted_snippets_uses_precise_token_counter(self):
        selected = ["first.py", "second.py"]
        snippets = {"first.py": "def first(): pass", "second.py": "def second(): pass"}

        def fake_counter(text):
            return 1000 if "second" in text else 5

        with mock.patch.object(tzero_v3, "count_tokens_precise", side_effect=fake_counter), \
                mock.patch.object(tzero_v3._config_mgr, "get_profile", return_value={"max_tokens_budget": 500}):
            budgeted = get_budgeted_snippets(selected, snippets)

        self.assertEqual(budgeted["first.py"], snippets["first.py"])
        self.assertIn("Token budget limit reached", budgeted["second.py"])

    def test_generate_offline_context(self):
        selected = ["app.py", "db.py"]
        snippets = {
            "app.py": "import os\ndef run(): pass",
            "db.py": "import sqlite3\nclass DB: pass"
        }
        res = generate_offline_context("C:/projects/demo", selected, snippets)
        self.assertIn("# demo — T-Zero Context Tree", res)
        self.assertIn("Architecture Overview", res)
        self.assertIn("Module Reference & Signatures", res)
        self.assertIn("### `app.py`", res)
        self.assertIn("### `db.py`", res)
        self.assertIn("100% Zero-Leak", res)
        # Verify 4-Tier Context hierarchy
        self.assertIn("Tier T-1", res)
        self.assertIn("Tier T-2", res)
        self.assertIn("Tier T-3", res)
        self.assertIn("Tier T-4", res)
        # Verify canonical T-Zero Algorithm rules
        self.assertIn("Rule T-001: Zero-Leak Isolation", res)
        self.assertIn("Rule T-002: Architectural Boundary Enforcement", res)
        self.assertIn("Rule T-003: AST Interface Contract Fidelity", res)
        self.assertIn("Rule T-004: Anti-Pattern & Maintainability Guard", res)

    def test_generate_offline_context_cache_aligned(self):
        selected = ["z_mod.py", "a_mod.py"]
        snippets = {
            "z_mod.py": "def z_fn(): pass",
            "a_mod.py": "def a_fn(): pass",
        }
        res_a = generate_offline_context("C:/projects/demo", selected, snippets, cache_aligned=True)
        res_b = generate_offline_context("C:/projects/other_view", selected, snippets, cache_aligned=True)
        marker = "<!-- TZERO_DYNAMIC_SUFFIX -->"
        self.assertIn(marker, res_a)
        self.assertIn(marker, res_b)
        self.assertEqual(res_a.split(marker, 1)[0], res_b.split(marker, 1)[0])


if __name__ == "__main__":
    unittest.main()
