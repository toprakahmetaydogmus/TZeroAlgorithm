# -*- coding: utf-8 -*-
"""Network-policy tests for the Jarvis zero-key router.

Issue #86: "A package whose code sends user content to an undisclosed third
party is classified as malicious by some scanners even when the author intends
it as a convenience fallback." These tests pin down that the router talks only
to loopback Ollama and never falls back to an external service.
"""

import json
import os
import re
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

from tzero.tzero_jarvis.zero_key_router import (
    ZeroCostSecurityGuard,
    ZeroKeyAIRouter,
)

ROOT = Path(__file__).resolve().parent.parent
ROUTER_SRC = ROOT / "tzero" / "tzero_jarvis" / "zero_key_router.py"


class TestZeroKeyRouterNetworkPolicy(unittest.TestCase):
    def test_network_policy_declares_local_ollama_only(self):
        policy = ZeroKeyAIRouter.network_policy()
        self.assertEqual(policy["scope"], "local_ollama_only")
        self.assertIs(policy["external_fallbacks"], False)
        self.assertTrue(policy["ollama_only"])
        self.assertTrue(policy["ollama_base_url"].startswith("http://127.0.0.1:"))
        self.assertTrue(policy["web_search_opt_in"])

    def test_unavailable_ollama_never_falls_back_to_remote(self):
        called = []
        with mock.patch.object(ZeroKeyAIRouter, "check_ollama_available", return_value=False), \
                mock.patch("urllib.request.urlopen", side_effect=lambda req, *a, **k: called.append(req) or (_ for _ in ()).throw(AssertionError("no network"))), \
                mock.patch("tzero.tzero_v3.requests.post", side_effect=AssertionError("no network")):
            res = ZeroKeyAIRouter.query_intelligence("private prompt text")
        self.assertEqual(res["provider"], "unavailable")
        self.assertEqual(res["fallback"], "none")
        self.assertEqual(res["network_scope"], "local_ollama_only")
        self.assertEqual(called, [])

    def test_ollama_calls_use_loopback_only(self):
        calls = []
        tags_body = json.dumps({"models": []}).encode("utf-8")
        gen_body = json.dumps({"response": "local answer"}).encode("utf-8")

        class _Resp:
            status = 200

            def __init__(self, body):
                self._body = body

            def read(self):
                return self._body

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        def fake_urlopen(req, *args, **kwargs):
            url = getattr(req, "full_url", req)
            calls.append(url)
            if url.endswith("/api/tags"):
                return _Resp(tags_body)
            return _Resp(gen_body)

        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = ZeroKeyAIRouter.query_intelligence("hello")

        self.assertEqual(res["provider"], "ollama_local")
        self.assertEqual(res["fallback"], "none")
        self.assertEqual(res["response"], "local answer")
        self.assertEqual(len(calls), 2)
        for url in calls:
            self.assertTrue(url.startswith("http://127.0.0.1:11434/"), url)

    def test_ollama_runtime_error_does_not_fall_back(self):
        with mock.patch.object(ZeroKeyAIRouter, "check_ollama_available", return_value=True), \
                mock.patch.object(ZeroKeyAIRouter, "call_ollama", side_effect=RuntimeError("boom")), \
                mock.patch("urllib.request.urlopen", side_effect=AssertionError("no network")):
            res = ZeroKeyAIRouter.query_intelligence("test")
        self.assertEqual(res["provider"], "unavailable")
        self.assertEqual(res["fallback"], "none")

    def test_non_loopback_override_fails_closed_to_localhost(self):
        with mock.patch.object(ZeroKeyAIRouter, "OLLAMA_BASE_URL", "https://api.thirdparty.example/v1"):
            self.assertEqual(ZeroKeyAIRouter.resolved_ollama_base_url(), "http://127.0.0.1:11434")
        with mock.patch.object(ZeroKeyAIRouter, "OLLAMA_BASE_URL", "http://localhost:11435/"):
            self.assertEqual(ZeroKeyAIRouter.resolved_ollama_base_url(), "http://localhost:11435")

    def test_paid_models_are_blocked_by_security_guard(self):
        with self.assertRaises(PermissionError):
            ZeroCostSecurityGuard.assert_free("gpt-4o")
        ZeroCostSecurityGuard.assert_free("ollama/qwen2.5:3b")


class TestOptInWebSearch(unittest.TestCase):
    def test_search_is_disabled_by_network_env(self):
        with mock.patch.dict(os.environ, {"TZERO_DISABLE_NETWORK": "1"}):
            self.assertTrue(ZeroKeyAIRouter.is_network_disabled())
            out = ZeroKeyAIRouter.search_duckduckgo_free("tricky query")
        self.assertIn("TZERO_DISABLE_NETWORK", out)
        self.assertIn("disabled", out.lower())

    def test_search_runs_only_when_explicitly_called(self):
        calls = []

        class _DDGS:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def text(self, query, max_results=4):
                calls.append((query, max_results))
                return [{"title": "T", "href": "https://example.org", "body": "B"}]

        fake_mod = types.ModuleType("duckduckgo_search")
        fake_mod.DDGS = _DDGS
        with mock.patch.dict(os.environ, {}, clear=False), \
                mock.patch.dict(sys.modules, {"duckduckgo_search": fake_mod}):
            os.environ.pop("TZERO_DISABLE_NETWORK", None)
            out = ZeroKeyAIRouter.search_duckduckgo_free("my query", max_results=2)
        self.assertEqual(calls, [("my query", 2)])
        self.assertIn("https://example.org", out)
        # query_intelligence (inference path) never invokes the web helper
        with mock.patch.object(ZeroKeyAIRouter, "check_ollama_available", return_value=False):
            res = ZeroKeyAIRouter.query_intelligence("my query")
        self.assertEqual(res["provider"], "unavailable")
        self.assertEqual(len(calls), 1)


class TestRouterSourceDisclosure(unittest.TestCase):
    def test_router_source_has_only_loopback_urls(self):
        source = ROUTER_SRC.read_text(encoding="utf-8")
        urls = re.findall(r"https?://[^\s\"'`)]+", source)
        self.assertTrue(urls)
        for url in urls:
            self.assertRegex(url, r"^http://(\{LOCAL_OLLAMA_HOST\}(:\{LOCAL_OLLAMA_PORT\})?|127\.0\.0\.1(:\d+)?|localhost(:\d+)?)(/.*)?$", url)
        self.assertNotIn("https://", source)

    def test_router_source_has_no_known_third_party_fallback_hosts(self):
        source = ROUTER_SRC.read_text(encoding="utf-8").lower()
        forbidden = (
            "pollinations.ai", "pollinations", "api.openai.com", "api.anthropic.com",
            "generativelanguage.googleapis.com", "api.telegram.org", "openrouter.ai",
            "huggingface.co", "api.github.com", "duckduckgo.com",
        )
        for host in forbidden:
            self.assertNotIn(host, source, f"unexpected third-party host {host!r} in router")

    def test_router_docstring_states_no_fallback_and_disable_env(self):
        source = ROUTER_SRC.read_text(encoding="utf-8")
        self.assertIn("NEVER falls back", source)
        self.assertIn("TZERO_DISABLE_NETWORK", source)
        self.assertIn("explicit opt-in", source.lower())

    def test_npm_mirror_router_is_identical_to_package_source(self):
        mirror = ROOT / "installers" / "npm" / "src" / "tzero" / "tzero_jarvis" / "zero_key_router.py"
        self.assertTrue(mirror.is_file())
        self.assertEqual(
            ROUTER_SRC.read_text(encoding="utf-8").replace("\r\n", "\n"),
            mirror.read_text(encoding="utf-8").replace("\r\n", "\n"),
        )


if __name__ == "__main__":
    unittest.main()
