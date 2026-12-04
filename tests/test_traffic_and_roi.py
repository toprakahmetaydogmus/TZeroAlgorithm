# -*- coding: utf-8 -*-
"""Comprehensive tests for T-Zero Traffic, Update, Crypto Support, and ROI Engine.

Developer: Toprak Ahmet Aydoğmuş (Siber Akademi)
License: AGPL-3.0-only
"""

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from tzero.tzero_traffic import (
    CURRENT_VERSION,
    CRYPTO_USDT_TRC20,
    CRYPTO_BTC,
    REPO_URL,
    BIO_URL,
    LLM_PRICING,
    check_version_and_updates,
    print_crypto_support_card,
    open_github_star_page,
    run_live_roi_dashboard,
    run_system_disk_doctor,
)
from tzero.tzero_rust_bridge import RustCoreBridge, get_bridge


class TestTrafficAndSupport(unittest.TestCase):
    def test_crypto_addresses_and_links(self):
        self.assertEqual(CRYPTO_USDT_TRC20, "TE7uKxZJ414u938gWf6bYh9QvRk2141517")
        self.assertEqual(CRYPTO_BTC, "bc1q9k4hvd6c2g8l9w3z7v8f2k3j5l8n9m1p4q7r0s")
        self.assertIn("github.com", REPO_URL)
        self.assertIn("hopp.bio", BIO_URL)

    def test_support_card_output(self):
        res = print_crypto_support_card()
        self.assertEqual(res["usdt_trc20"], CRYPTO_USDT_TRC20)
        self.assertEqual(res["btc"], CRYPTO_BTC)
        self.assertEqual(res["repo"], REPO_URL)
        self.assertEqual(res["bio"], BIO_URL)

    def test_open_github_star_page(self):
        with patch("tzero.tzero_traffic._resolve_community_stats", return_value={
            "stars": 111,
            "target_stars": 250,
            "progress_pct": 44.4,
            "downloads_label": "22,900+",
            "saved_tokens_label": "1,120,000+",
        }):
            res = open_github_star_page(open_browser=False)
        self.assertEqual(res["repo_url"], REPO_URL)
        self.assertEqual(res["current_stars"], 111)
        self.assertEqual(res["target_stars"], 250)
        self.assertEqual(res["downloads"], "22,900+")
        self.assertFalse(res["opened_browser"])

    def test_live_community_stats_and_siber_akademi_logo(self):
        import tempfile
        from tzero.tzero_growth import get_live_community_stats, next_star_milestone

        self.assertEqual(next_star_milestone(45), 100)
        self.assertEqual(next_star_milestone(111), 250)
        self.assertEqual(next_star_milestone(250), 500)

        class MockGitHubResp:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                pass
            def read(self):
                return b'{"stargazers_count": 118}'

        with tempfile.TemporaryDirectory() as tmpdir:
            cache_file = Path(tmpdir) / "stats.json"
            with patch("tzero.tzero_growth._community_cache_path", return_value=cache_file), \
                 patch("urllib.request.urlopen", return_value=MockGitHubResp()):
                stats = get_live_community_stats(force_refresh=True)
        self.assertEqual(stats["stars"], 118)
        self.assertEqual(stats["target_stars"], 250)
        self.assertEqual(stats["source"], "live")
        repo_root = Path(__file__).resolve().parent.parent
        self.assertTrue((repo_root / "assets" / "siber_akademi_logo.png").is_file())
        self.assertTrue((repo_root / "tzero" / "siber_akademi.ico").is_file())

    @patch("webbrowser.open")
    def test_first_launch_repo_open(self, mock_webopen):
        import tempfile
        from tzero.tzero_welcome import check_first_launch_repo_open
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_state = Path(tmpdir) / "state.json"
            opened = check_first_launch_repo_open(force_open=True, state_path=tmp_state)
            self.assertTrue(opened)
            mock_webopen.assert_called_once()

            mock_webopen.reset_mock()
            opened_second = check_first_launch_repo_open(force_open=False, state_path=tmp_state)
            self.assertFalse(opened_second)
            mock_webopen.assert_not_called()

    @patch("urllib.request.urlopen")
    def test_check_version_and_updates_mocked(self, mock_urlopen):
        class MockResp:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                pass
            def read(self):
                return f'{{"info": {{"version": "{CURRENT_VERSION}"}}, "tag_name": "v{CURRENT_VERSION}"}}'.encode("utf-8")

        mock_urlopen.return_value = MockResp()
        res = check_version_and_updates(open_browser=False)
        self.assertEqual(res["current_version"], CURRENT_VERSION)
        self.assertEqual(res["pypi_version"], CURRENT_VERSION)
        self.assertEqual(res["github_version"], CURRENT_VERSION)
        self.assertFalse(res["is_outdated"])

    def test_live_roi_dashboard_execution(self):
        # Run on tests/ directory for quick deterministic scan
        tests_dir = Path(__file__).resolve().parent
        metrics = run_live_roi_dashboard(workspace_dir=str(tests_dir))
        self.assertIn("scanned_files", metrics)
        self.assertGreater(metrics["scanned_files"], 0)
        self.assertIn("dollar_savings", metrics)
        self.assertIn("Claude 3.7 Sonnet", metrics["dollar_savings"])
        self.assertIn("GPT-4o", metrics["dollar_savings"])
        self.assertGreaterEqual(metrics["reduction_pct"], 0.0)

    def test_system_disk_doctor(self):
        tests_dir = Path(__file__).resolve().parent
        res = run_system_disk_doctor(clean=False, workspace_dir=str(tests_dir))
        self.assertIn("workspace", res)
        self.assertIn("total_mb", res)
        self.assertFalse(res["cleaned"])

    def test_rust_bridge_bm25_and_symbols(self):
        bridge = get_bridge()
        docs = [
            {"id": "doc1", "path": "engine.py", "content": "def calculate_shannon_entropy(x): pass"},
            {"id": "doc2", "path": "pruner.py", "content": "def prune_ast_signatures(code): pass"},
        ]
        results = bridge.bm25_search(docs, "shannon entropy", top_k=2)
        self.assertTrue(len(results) > 0)
        self.assertEqual(results[0]["id"], "doc1")
        self.assertIn("snippet", results[0])

        syms = bridge.extract_symbols("test_mod.py", "import os\ndef helper(): pass\nclass Core: pass\n")
        self.assertIn("symbols", syms)
        self.assertIn("edges", syms)
        self.assertEqual(len(syms["symbols"]), 2)
        self.assertEqual(len(syms["edges"]), 1)

    def test_agent_rules_export_all(self):
        import tempfile
        from tzero.tzero_features import AgentRulesGenerator
        with tempfile.TemporaryDirectory() as tmpdir:
            created = AgentRulesGenerator.export_all(tmpdir)
            self.assertGreaterEqual(len(created), 7)
            self.assertTrue(os.path.isfile(os.path.join(tmpdir, ".cursorrules")))
            self.assertTrue(os.path.isfile(os.path.join(tmpdir, ".clinerules")))
            self.assertTrue(os.path.isfile(os.path.join(tmpdir, ".windsurfrules")))
            self.assertTrue(os.path.isfile(os.path.join(tmpdir, "CLAUDE.md")))
            self.assertTrue(os.path.isfile(os.path.join(tmpdir, ".github", "copilot-instructions.md")))
            self.assertTrue(os.path.isfile(os.path.join(tmpdir, ".cursor", "rules", "architecture.mdc")))
            self.assertTrue(os.path.isfile(os.path.join(tmpdir, "AGENTS.md")))

    @patch("webbrowser.open")
    def test_launch_hub_mocked(self, mock_webopen):
        from tzero.tzero_promo import launch_interactive_browser_hub
        res = launch_interactive_browser_hub(channel="cursor", open_browser=True)
        self.assertIn("cursor", res["opened"])
        mock_webopen.assert_called_once()

    def test_semver_and_trusted_release_url_validation(self):
        from tzero.tzero_traffic import is_newer_version, is_trusted_release_url

        self.assertTrue(is_newer_version("12.4.2", "12.4.1"))
        self.assertTrue(is_newer_version("13.0.0", "12.9.9"))
        self.assertFalse(is_newer_version("12.4.1", "12.4.1"))
        self.assertFalse(is_newer_version("12.4.0", "12.4.1"))

        self.assertTrue(is_trusted_release_url("https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.2/TZero-v12.4.2-Setup.exe"))
        self.assertTrue(is_trusted_release_url("https://objects.githubusercontent.com/github-production-release-asset/123"))
        self.assertFalse(is_trusted_release_url("http://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/latest"))
        self.assertFalse(is_trusted_release_url("file:///C:/evil.exe"))
        self.assertFalse(is_trusted_release_url("https://evil.example.com/TZero-Setup.exe"))
        self.assertFalse(is_trusted_release_url("https://github.com/attacker/EvilRepo/releases/download/v1/x.exe"))

    def test_upgrade_requires_consent_and_enforces_sha256(self):
        import hashlib
        from tzero.tzero_traffic import _download_verified_asset, upgrade_tzero

        fake_manifest = {
            "tag_name": "v99.0.0",
            "version": "99.0.0",
            "html_url": "https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/tag/v99.0.0",
            "assets": {
                "TZero-v99.0.0-Setup.exe": {
                    "name": "TZero-v99.0.0-Setup.exe",
                    "url": "https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v99.0.0/TZero-v99.0.0-Setup.exe",
                    "size": 12,
                },
                "TZero-v99.0.0-Setup.exe.sha256": {
                    "name": "TZero-v99.0.0-Setup.exe.sha256",
                    "url": "https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v99.0.0/TZero-v99.0.0-Setup.exe.sha256",
                    "size": 90,
                },
            },
        }

        with patch("tzero.tzero_traffic.fetch_latest_release_manifest", return_value=fake_manifest), \
             patch("tzero.tzero_traffic.fetch_latest_pypi_version", return_value="99.0.0"), \
             patch("tzero.tzero_traffic.subprocess.run", side_effect=AssertionError("Must not execute without consent")):
            declined = upgrade_tzero(yes=False, method="installer", confirm_fn=lambda _p: "n")
            self.assertTrue(declined.get("aborted"))
            self.assertFalse(declined.get("upgraded"))

            dry = upgrade_tzero(yes=False, dry_run=True, method="installer")
            self.assertTrue(dry.get("dry_run"))
            self.assertFalse(dry.get("upgraded"))

        import tempfile

        class _FakeResp:
            def __init__(self, payload: bytes, url: str):
                self._payload = payload
                self._pos = 0
                self._url = url
            def __enter__(self):
                return self
            def __exit__(self, *args):
                pass
            def geturl(self):
                return self._url
            def read(self, size: int = -1):
                if size is None or size < 0:
                    data = self._payload[self._pos:]
                    self._pos = len(self._payload)
                    return data
                chunk = self._payload[self._pos:self._pos + size]
                self._pos += len(chunk)
                return chunk

        good_payload = b"MZ-verified-installer-bytes"
        good_sha = hashlib.sha256(good_payload).hexdigest().encode("ascii")
        bad_sha = (b"0" * 64)

        def _mock_open_bad(url, timeout=10, headers=None):
            if url.endswith(".sha256"):
                return _FakeResp(bad_sha + b"  TZero-v99.0.0-Setup.exe\n", url)
            return _FakeResp(good_payload, url)

        with tempfile.TemporaryDirectory() as tmpdir:
            with patch("tzero.tzero_traffic._validated_urlopen", side_effect=_mock_open_bad):
                with self.assertRaises(RuntimeError):
                    _download_verified_asset(
                        fake_manifest["assets"]["TZero-v99.0.0-Setup.exe"]["url"],
                        fake_manifest["assets"]["TZero-v99.0.0-Setup.exe.sha256"]["url"],
                        Path(tmpdir),
                        "TZero-v99.0.0-Setup.exe",
                    )
            self.assertFalse((Path(tmpdir) / "TZero-v99.0.0-Setup.exe").exists())

        def _mock_open_good(url, timeout=10, headers=None):
            if url.endswith(".sha256"):
                return _FakeResp(good_sha + b"  TZero-v99.0.0-Setup.exe\n", url)
            return _FakeResp(good_payload, url)

        with patch("tzero.tzero_traffic.fetch_latest_release_manifest", return_value=fake_manifest), \
             patch("tzero.tzero_traffic.fetch_latest_pypi_version", return_value="99.0.0"), \
             patch("tzero.tzero_traffic._validated_urlopen", side_effect=_mock_open_good), \
             patch("tzero.tzero_traffic.subprocess.run") as mock_run:
            mock_run.return_value.returncode = 0
            ok = upgrade_tzero(yes=True, method="installer")
            self.assertTrue(ok.get("upgraded"))
            self.assertEqual(ok.get("sha256"), good_sha.decode("ascii"))
            mock_run.assert_called_once()
            self.assertFalse(mock_run.call_args.kwargs.get("shell", False))

    def test_upgrade_not_exposed_in_mcp_tools(self):
        from tzero import tzero_mcp

        with patch.dict(os.environ, {"TZERO_MCP_TOOL_MODE": "all"}):
            srv = tzero_mcp.create_mcp_server()
            tool_names = [t.name for t in getattr(srv, "_tool_manager", srv).list_tools()] if hasattr(getattr(srv, "_tool_manager", srv), "list_tools") else []
            for forbidden_name in ("upgrade_tzero", "self_update", "auto_update"):
                self.assertNotIn(forbidden_name, tool_names)


if __name__ == "__main__":
    unittest.main()
