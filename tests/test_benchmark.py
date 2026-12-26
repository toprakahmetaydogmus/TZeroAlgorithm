# -*- coding: utf-8 -*-
"""
Tests for T-Zero Autonomous Benchmark & Performance Optimization Engine.
"""

import os
import unittest
import tempfile
import shutil

from tzero.tzero_benchmark import TZeroBenchmarkEngine, JarvisBenchmarkOptimizer, BenchmarkReport
from tzero.tzero_jarvis.orchestrator import JarvisOrchestrator


class TestTZeroBenchmark(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.file1 = os.path.join(self.test_dir, "service.py")
        with open(self.file1, "w", encoding="utf-8") as f:
            f.write("""
def calculate_tax(amount: float, rate: float = 0.20) -> float:
    \"\"\"Calculates VAT on transaction.\"\"\"
    if amount < 0:
        raise ValueError("Invalid amount")
    return amount * rate

class BillingManager:
    def process_invoice(self, user_id: str, items: list) -> dict:
        total = sum(i['price'] for i in items)
        tax = calculate_tax(total)
        return {"user_id": user_id, "total": total + tax}
""")

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_run_benchmark(self):
        from tzero import __version__ as tz_ver

        rep = TZeroBenchmarkEngine.run_benchmark(self.test_dir)
        self.assertIsInstance(rep, BenchmarkReport)
        self.assertEqual(rep.version, tz_ver)
        self.assertGreater(rep.raw_tokens, 0)
        self.assertGreater(rep.tzero_tokens, 0)
        self.assertGreater(rep.reduction_pct, 20.0)
        self.assertLess(rep.tzero_tokens, rep.raw_tokens)
        self.assertEqual(len(rep.tiers), 3)
        self.assertEqual(len(rep.models), 4)

    def test_benchmark_reports_measured_tiers_for_real_workspace(self):
        """Workspaces >=10k raw tokens report exact summed BPE tier totals, not a ratio."""
        from tzero.tzero_packer import TokenBudgetPacker

        real_dir = tempfile.mkdtemp()
        try:
            body = "\n".join(f"    value_{i} = {i} * 3 + {i}" for i in range(2500))
            with open(os.path.join(real_dir, "big_service.py"), "w", encoding="utf-8") as f:
                f.write("def heavy_calc() -> int:\n" + body + "\n    return value_0\n")

            entries = TokenBudgetPacker.scan_workspace(real_dir, max_files=400)
            expected_raw = sum(e.raw_tokens for e in entries)
            expected_t2 = sum(e.tier_tokens["T-2"] for e in entries)
            self.assertGreaterEqual(expected_raw, 10000)

            rep = TZeroBenchmarkEngine.run_benchmark(real_dir)
            self.assertEqual(rep.measurement, "measured")
            self.assertIn(rep.tokenizer, ("tiktoken (o200k_base)", "approx_chars_div_3.8"))
            self.assertEqual(rep.raw_tokens, expected_raw)
            self.assertEqual(rep.tzero_tokens, expected_t2)
            self.assertEqual(rep.tiers[1].token_count, expected_t2)
            self.assertAlmostEqual(
                rep.reduction_pct,
                round(((expected_raw - expected_t2) / expected_raw) * 100, 1),
            )
        finally:
            shutil.rmtree(real_dir, ignore_errors=True)

    def test_empty_directory_uses_modeled_fallback(self):
        empty = tempfile.mkdtemp()
        try:
            rep = TZeroBenchmarkEngine.run_benchmark(empty)
            self.assertEqual(rep.measurement, "modeled")
            self.assertEqual(rep.total_files, 281)
            md = TZeroBenchmarkEngine.export_markdown_table(rep)
            self.assertIn("empty directories", md)
        finally:
            shutil.rmtree(empty, ignore_errors=True)

    def test_parse_max_files_flag(self):
        from tzero.tzero_benchmark import _parse_max_files

        self.assertEqual(_parse_max_files([]), 400)
        self.assertEqual(_parse_max_files(["--max-files", "5"]), 5)
        self.assertIsNone(_parse_max_files(["--max-files", "all"]))
        with self.assertRaises(SystemExit):
            _parse_max_files(["--max-files", "abc"])
        with self.assertRaises(SystemExit):
            _parse_max_files(["--max-files", "-1"])
        with self.assertRaises(SystemExit):
            _parse_max_files(["--max-files"])

    def test_benchmark_cli_json_exposes_measurement_and_tokenizer(self):
        import json, subprocess, sys

        tests_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests")
        proc = subprocess.run(
            [sys.executable, "-m", "tzero.tzero_benchmark", tests_dir, "--json"],
            capture_output=True, text=True, check=True,
        )
        data = json.loads(proc.stdout)
        self.assertEqual(data["measurement"], "measured")
        self.assertIn(data["tokenizer"], ("tiktoken (o200k_base)", "approx_chars_div_3.8"))
        self.assertGreater(data["total_files"], 0)
        self.assertGreater(data["reduction_pct"], 50.0)

    def test_run_benchmark_respects_max_files_and_validates_it(self):
        tests_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests")
        rep = TZeroBenchmarkEngine.run_benchmark(tests_dir, max_files=2)
        self.assertLessEqual(rep.total_files, 2)
        self.assertGreaterEqual(rep.total_files, 1)
        with self.assertRaises(ValueError):
            TZeroBenchmarkEngine.run_benchmark(self.test_dir, max_files=0)

    def test_latency_phrase_never_claims_slower_run_is_faster(self):
        from tzero.tzero_benchmark import latency_phrase

        self.assertEqual(latency_phrase(2.5), "2.5x faster")
        self.assertEqual(latency_phrase(1.0), "1.0x faster")
        self.assertEqual(latency_phrase(0.8), "0.8x of baseline latency")

    def test_markdown_reports_slow_scan_honestly(self):
        rep = TZeroBenchmarkEngine.run_benchmark(self.test_dir)
        rep.speedup_ratio = 0.75
        md = TZeroBenchmarkEngine.export_markdown_table(rep)
        self.assertIn("0.75x of baseline latency", md)
        self.assertNotIn("0.75x faster", md)

    def test_free_mode_fallback_scanner_measures_tiers(self):
        """Without the Pro packer (free wheel), the benchmark still measures real tiers."""
        from unittest import mock
        import tzero.tzero_benchmark as bench_mod

        real_dir = tempfile.mkdtemp()
        try:
            body = "\n".join(f"    value_{i} = {i} * 3 + {i}" for i in range(2500))
            with open(os.path.join(real_dir, "big_service.py"), "w", encoding="utf-8") as f:
                f.write("def heavy_calc() -> int:\n" + body + "\n    return value_0\n")

            with mock.patch.object(bench_mod, "TokenBudgetPacker", None):
                rep = bench_mod.TZeroBenchmarkEngine.run_benchmark(real_dir)
            self.assertEqual(rep.measurement, "measured")
            self.assertGreaterEqual(rep.raw_tokens, 10000)
            self.assertLess(rep.tzero_tokens, rep.raw_tokens)
            self.assertGreater(rep.reduction_pct, 50.0)
        finally:
            shutil.rmtree(real_dir, ignore_errors=True)

    def test_markdown_and_svg_generation(self):
        rep = TZeroBenchmarkEngine.run_benchmark(self.test_dir)
        md = TZeroBenchmarkEngine.export_markdown_table(rep)
        self.assertIn("Frontier LLM Token Reduction & Financial ROI Matrix", md)
        self.assertIn("Claude 3.5 Sonnet", md)
        self.assertIn("Measurement", md)
        self.assertIn("Tokenizer", md)
        self.assertIn(rep.tokenizer, md)

        svg_out = os.path.join(self.test_dir, "test_terminal.svg")
        res_p = TZeroBenchmarkEngine.generate_animated_svg(rep, output_file=svg_out)
        self.assertTrue(os.path.exists(res_p))
        with open(res_p, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("<svg", content)
        self.assertIn("toprak@macbook-pro", content)

    def test_jarvis_auto_tuner(self):
        tuning = JarvisBenchmarkOptimizer.auto_tune_context(self.test_dir, target_token_budget=16000)
        self.assertIn("status", tuning)
        self.assertEqual(tuning["status"], "OPTIMAL")
        self.assertIn("selected_tier", tuning)
        self.assertIn("recommendation", tuning)

    def test_jarvis_orchestrator_benchmark_call(self):
        from tzero import __version__ as tz_ver

        orch = JarvisOrchestrator(workspace_root=self.test_dir)
        svg_out = os.path.join(self.test_dir, "orchestrator_bench.svg")
        res = orch.run_autonomous_benchmark(target_budget=32000, output_svg=svg_out)
        self.assertTrue(res.get("success"))
        self.assertEqual(res.get("version"), tz_ver)
        self.assertIn("tuning", res)
        self.assertIn(res.get("measurement"), ("measured", "modeled"))
        self.assertTrue(os.path.isfile(res.get("svg_recording", "")))


if __name__ == "__main__":
    unittest.main()
