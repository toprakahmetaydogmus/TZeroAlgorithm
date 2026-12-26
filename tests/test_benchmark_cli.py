# -*- coding: utf-8 -*-
"""CLI tests for `tzero --benchmark` JSON and --max-files handling."""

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


class TestBenchmarkCli(unittest.TestCase):
    def test_json_mode_emits_measured_report_without_writing_svg(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "mod.py"), "w", encoding="utf-8") as fh:
                fh.write("def square(x):\n    y = x * x\n    return y\n")
            proc = run_cli("--benchmark", tmp, "--json", "--max-files", "1")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["total_files"], 1)
            self.assertEqual(data["measurement"], "measured")
            self.assertIn(data["tokenizer"], ("tiktoken (o200k_base)", "approx_chars_div_3.8"))
            self.assertGreater(data["raw_tokens"], 0)
            self.assertLess(data["tzero_tokens"], data["raw_tokens"])
            self.assertFalse(os.path.exists(os.path.join(tmp, "assets")))

    def test_negative_max_files_exits_with_code_2(self):
        proc = run_cli("--benchmark", ".", "--json", "--max-files", "-1")
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
