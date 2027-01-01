# -*- coding: utf-8 -*-
"""Rust/Python parity fields in the Turbo Rust Hybrid benchmark script."""

import unittest

import tzero
from scripts import benchmark_rust_hybrid as bh


class TestHybridBenchmarkParity(unittest.TestCase):
    def test_bpe_benchmark_reports_parity_with_python(self):
        result = bh.run_bpe_tokenizer_benchmark(iterations=1)
        self.assertIn("parity_with_python", result)
        self.assertIsInstance(result["parity_with_python"], bool)
        self.assertGreater(result["token_count"], 0)

    def test_ast_benchmark_reports_parity_with_python(self):
        result = bh.run_ast_pruner_benchmark(iterations=1)
        self.assertIn("parity_with_python", result)
        self.assertIsInstance(result["parity_with_python"], bool)
        self.assertGreater(result["reduction_pct"], 0.0)

    def test_banner_uses_package_version(self):
        source = open(bh.__file__, encoding="utf-8").read()
        self.assertIn("from tzero import __version__ as TZERO_VERSION", source)
        self.assertIn("v{TZERO_VERSION}", source)
        self.assertNotIn("v12.0.0", source)
        self.assertRegex(tzero.__version__, r"^\d+\.\d+\.\d+")


if __name__ == "__main__":
    unittest.main()
