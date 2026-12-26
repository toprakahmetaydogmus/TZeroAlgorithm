# -*- coding: utf-8 -*-
"""Tests for the text-mode workspace scanner output."""

import os
import subprocess
import sys
import tempfile
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestScanTextOutput(unittest.TestCase):
    def test_text_scan_reports_tokenizer_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "sample.py"), "w", encoding="utf-8") as fh:
                fh.write("def add(a, b):\n    result = a + b\n    return result\n")
            env = dict(os.environ, TZERO_NO_BANNER="1", CI="true")
            proc = subprocess.run(
                [sys.executable, os.path.join(ROOT_DIR, "tzero", "tzero_v3.py"), "--scan", tmp],
                capture_output=True, text=True, check=True, env=env,
            )
            out = proc.stdout
            self.assertIn("sample.py", out)
            self.assertTrue("tiktoken (o200k_base)" in out or "approx_chars_div_3.8" in out, out)
            self.assertNotIn("~", out.split("Total:")[-1].split("tokens")[0])


if __name__ == "__main__":
    unittest.main()
