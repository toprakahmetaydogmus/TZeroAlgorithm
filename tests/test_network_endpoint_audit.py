# -*- coding: utf-8 -*-
"""Unit tests for scripts/audit_network_endpoints.py."""

import json
import pathlib
import tempfile
import unittest

from scripts import audit_network_endpoints as ane

ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestClassifyHost(unittest.TestCase):
    def test_loopback_hosts(self):
        for host in ("127.0.0.1", "localhost", "LOCALHOST"):
            self.assertEqual(ane.classify_host(host), "loopback")

    def test_documentation_and_runtime_hosts(self):
        self.assertEqual(ane.classify_host("github.com"), "documentation")
        self.assertEqual(ane.classify_host("api.openai.com"), "runtime")
        self.assertEqual(ane.classify_host("news.example-not-allowed.invalid"), "unknown")

    def test_scan_counts_hosts_across_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "a.py").write_text('URL = "https://api.openai.com/v1/chat"\n', encoding="utf-8")
            (root / "b.py").write_text('P = "http://127.0.0.1:11434/api/tags"\n', encoding="utf-8")
            counts = ane.scan_python_sources([root])
        self.assertEqual(counts.get("api.openai.com"), 1)
        self.assertEqual(counts.get("127.0.0.1"), 1)

    def test_escaped_regex_dots_are_normalized(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "s.py").write_text(r'PAT = r"https://hooks\.slack\.com/services/"' + "\n", encoding="utf-8")
            counts = ane.scan_python_sources([root])
        self.assertIn("hooks.slack.com", counts)

    def test_report_flags_unknown_hosts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "a.py").write_text('X = "https://tracker.mystery.invalid/p"\n', encoding="utf-8")
            report = ane.build_report([root])
        self.assertFalse(report["ok"])
        self.assertEqual(report["unknown_hosts"], ["tracker.mystery.invalid"])

    def test_strict_cli_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "a.py").write_text('X = "https://tracker.mystery.invalid/p"\n', encoding="utf-8")
            self.assertEqual(ane.main(["--root", str(root), "--strict"]), 1)
            self.assertEqual(ane.main(["--root", str(root)]), 0)

    def test_json_cli_emits_parseable_report(self):
        import contextlib
        import io

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "a.py").write_text('X = "http://127.0.0.1:11434"\n', encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = ane.main(["--root", str(root), "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertTrue(data["ok"])
        self.assertEqual(data["hosts"][0]["category"], "loopback")

    def test_repository_tzero_package_has_no_unknown_hosts(self):
        report = ane.build_report([ROOT / "tzero"])
        self.assertTrue(report["ok"], report["unknown_hosts"])

    def test_repository_package_has_no_pollinations_or_telegram(self):
        counts = ane.scan_python_sources([ROOT / "tzero"])
        self.assertNotIn("text.pollinations.ai", counts)
        self.assertNotIn("api.telegram.org", counts)

    def test_npm_mirror_has_no_unknown_hosts(self):
        mirror = ROOT / "installers" / "npm" / "src" / "tzero"
        report = ane.build_report([mirror])
        self.assertTrue(report["ok"], report["unknown_hosts"])


if __name__ == "__main__":
    unittest.main()
