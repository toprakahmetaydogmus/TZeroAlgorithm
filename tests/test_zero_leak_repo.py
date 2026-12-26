# -*- coding: utf-8 -*-
"""Zero-Leak cleanliness checks for the hybrid benchmark script."""

import pathlib
import unittest

from scripts.benchmark_rust_hybrid import _build_sample_secret_text
from tzero.tzero_security import ZeroLeakEngine

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent


class TestZeroLeakBenchmarkScript(unittest.TestCase):
    def test_script_source_has_no_static_secret_candidates(self):
        source = (ROOT_DIR / "scripts" / "benchmark_rust_hybrid.py").read_text(encoding="utf-8")
        self.assertEqual(ZeroLeakEngine.scan_text(source), [])

    def test_runtime_sample_still_exercises_the_detector(self):
        sample = _build_sample_secret_text()
        self.assertIn("aB9_xK2mP9qR3sTuVwXyZ1234567890QWE", sample)
        self.assertTrue(ZeroLeakEngine.scan_text(sample))


if __name__ == "__main__":
    unittest.main()
