# -*- coding: utf-8 -*-
"""`tzero --scan <file>` should report the single file, not an empty scan."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestScanSingleFile(unittest.TestCase):
    def test_scan_single_file_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "only_module.py")
            other = os.path.join(tmp, "other_module.py")
            with open(target, "w", encoding="utf-8") as fh:
                fh.write("def add(a, b):\n    total = a + b\n    return total\n")
            with open(other, "w", encoding="utf-8") as fh:
                fh.write("def mul(a, b):\n    return a * b\n")
            env = dict(os.environ, TZERO_NO_BANNER="1", CI="true")
            proc = subprocess.run(
                [sys.executable, os.path.join(ROOT_DIR, "tzero", "tzero_v3.py"), "--scan", target, "--format", "json"],
                capture_output=True, text=True, check=True, env=env,
            )
            data = json.loads(proc.stdout)
            self.assertEqual(data["total_files"], 1)
            self.assertEqual([entry["file"] for entry in data["files"]], ["only_module.py"])
            self.assertGreater(data["raw_tokens"], 0)


if __name__ == "__main__":
    unittest.main()
