# -*- coding: utf-8 -*-
"""Reproducible `tzero --token-diff` CLI tests."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_cli(*args):
    env = dict(os.environ, TZERO_NO_BANNER="1", CI="true")
    return subprocess.run(
        [sys.executable, os.path.join(ROOT_DIR, "tzero", "tzero_v3.py"), *args],
        capture_output=True, text=True, env=env,
    )


class TestTokenDiffCli(unittest.TestCase):
    def test_file_diff_reports_tokens_savings_and_tokenizer(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "service.py")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("class Service:\n    def run(self):\n" + "".join(
                    f"        x{i} = {i} * 2\n" for i in range(60)
                ) + "        return x0\n")
            proc = run_cli("--token-diff", path, "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["kind"], "file")
            self.assertTrue(data["include_security_guards"])
            self.assertGreater(data["raw_tokens"], data["pruned_tokens"])
            self.assertGreater(data["savings_pct"], 50.0)
            self.assertIn(data["tokenizer"], ("tiktoken (o200k_base)", "approx_chars_div_4"))

    def test_workspace_diff_reports_measured_tier(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "mod.py"), "w", encoding="utf-8") as fh:
                fh.write("def add(a, b):\n    return a + b\n")
            proc = run_cli("--token-diff", tmp, "--json", "--max-files", "5")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["kind"], "workspace")
            self.assertEqual(data["measurement"], "measured")
            self.assertEqual(data["total_files"], 1)
            self.assertIn("tokenizer", data)

    def test_missing_path_returns_exit_code_1(self):
        proc = run_cli("--token-diff", "definitely-missing-token-diff-path", "--json")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("error", json.loads(proc.stdout))


if __name__ == "__main__":
    unittest.main()
