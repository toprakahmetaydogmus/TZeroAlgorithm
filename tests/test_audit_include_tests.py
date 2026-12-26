# -*- coding: utf-8 -*-
"""Audit CLI: Zero-Leak findings in JSON output and --include-tests flag."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import tzero.tzero_v3 as tzero_v3


class TestAuditIncludeTests(unittest.TestCase):
    def _run_audit(self, target, *extra):
        buf = io.StringIO()
        argv = ["tzero", "--audit", target, "--format", "json", *extra]
        with mock.patch("sys.argv", argv), contextlib.redirect_stdout(buf):
            try:
                tzero_v3.main()
            except SystemExit as exc:
                self.assertIn(exc.code, (0, None))
        return json.loads(buf.getvalue())

    def test_default_audit_excludes_test_fixtures(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, "tests", "test_secret.py"), "w", encoding="utf-8") as fh:
                fh.write('KEY = "sk-1234567890abcdef1234567890abcdef1234"\n')
            report = self._run_audit(tmp)
            leaks = [i for i in report["issues"] if i["rule"].startswith("SEC-")]
            self.assertEqual(leaks, [])

    def test_include_tests_flag_reports_secret_without_plaintext(self):
        key = "sk-1234567890abcdef1234567890abcdef1234"
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "tests"))
            with open(os.path.join(tmp, "tests", "test_secret.py"), "w", encoding="utf-8") as fh:
                fh.write(f'KEY = "{key}"\n')
            report = self._run_audit(tmp, "--include-tests")
            leaks = [i for i in report["issues"] if i["rule"].startswith("SEC-")]
            self.assertEqual(len(leaks), 1)
            self.assertEqual(leaks[0]["file"], "tests/test_secret.py")
            self.assertEqual(leaks[0]["line"], 1)
            self.assertNotIn(key, json.dumps(report))


if __name__ == "__main__":
    unittest.main()
