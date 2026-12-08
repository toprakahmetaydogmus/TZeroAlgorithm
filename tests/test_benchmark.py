# -*- coding: utf-8 -*-
"""
Tests for T-Zero Autonomous Benchmark & Performance Optimization Engine.
"""

import os
import sys
import unittest
import tempfile
import shutil
from pathlib import Path
from unittest.mock import Mock, patch
from xml.etree import ElementTree

from tzero.tzero_benchmark import TZeroBenchmarkEngine, JarvisBenchmarkOptimizer, BenchmarkReport
from tzero.tzero_polyglot import _BPE_ENCODING_CACHE, PolyglotTokenReducer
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

        source = Path(self.file1).read_text(encoding="utf-8")
        light = PolyglotTokenReducer.reduce_code(source, "service.py", mode="light")
        ultra = PolyglotTokenReducer.reduce_code(source, "service.py", mode="ultra")

        def estimated_tokens(code):
            context = f"## service.py\n```python\n{code}\n```"
            return (len(context) + 3) // 4

        rep = TZeroBenchmarkEngine.run_benchmark(self.test_dir)
        self.assertIsInstance(rep, BenchmarkReport)
        self.assertEqual(rep.version, tz_ver)
        self.assertEqual(rep.total_files, 1)
        self.assertEqual(rep.total_loc, len(source.splitlines()))
        self.assertEqual(rep.raw_tokens, estimated_tokens(source))
        self.assertEqual(rep.tzero_tokens, estimated_tokens(light))
        self.assertEqual(rep.tiers[2].token_count, estimated_tokens(ultra))
        self.assertEqual(rep.tokens_saved, rep.raw_tokens - rep.tzero_tokens)
        self.assertEqual(rep.reduction_pct, round(rep.tokens_saved * 100 / rep.raw_tokens, 1))
        self.assertEqual(rep.token_count_method, "estimated_chars_div_4")
        self.assertGreaterEqual(rep.scan_latency_ms, 0)
        self.assertGreaterEqual(rep.raw_latency_ms, 0)
        self.assertEqual(rep.tzero_latency_ms, rep.tiers[1].latency_ms)
        self.assertIsNone(rep.speedup_ratio)
        self.assertTrue(all(tier.accuracy_score is None for tier in rep.tiers))
        self.assertEqual(len(rep.tiers), 3)
        self.assertEqual(len(rep.models), 4)

    def test_empty_workspace_has_zero_counts(self):
        with tempfile.TemporaryDirectory(dir=self.test_dir) as empty:
            rep = TZeroBenchmarkEngine.run_benchmark(empty)
        self.assertEqual(rep.total_files, 0)
        self.assertEqual(rep.total_loc, 0)
        self.assertEqual(rep.raw_tokens, 0)
        self.assertEqual(rep.tzero_tokens, 0)
        self.assertEqual(rep.reduction_pct, 0.0)
        self.assertEqual([tier.token_count for tier in rep.tiers], [0, 0, 0])
        self.assertEqual(JarvisBenchmarkOptimizer.auto_tune_context(report=rep)["status"], "NO_SOURCE")

    def test_benchmark_does_not_load_missing_tokenizer(self):
        tokenizer = Mock()
        with patch.dict(sys.modules, {"tiktoken": tokenizer}), patch.dict(_BPE_ENCODING_CACHE, clear=True):
            TZeroBenchmarkEngine.run_benchmark(self.test_dir)
        tokenizer.get_encoding.assert_not_called()

    def test_markdown_and_svg_generation(self):
        rep = TZeroBenchmarkEngine.run_benchmark(self.test_dir)
        md = TZeroBenchmarkEngine.export_markdown_table(rep)
        self.assertIn("Local render/count", md)
        self.assertIn("Cost simulation using illustrative rates", md)
        self.assertNotIn("Hallucinations", md)
        self.assertNotIn("TTFT", md)
        self.assertIn("Claude 3.5 Sonnet", md)

        svg_out = os.path.join(self.test_dir, "test_terminal.svg")
        res_p = TZeroBenchmarkEngine.generate_animated_svg(rep, output_file=svg_out)
        self.assertTrue(os.path.exists(res_p))
        with open(res_p, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("<svg", content)
        self.assertIn("Estimated tokens", content)
        self.assertIn("Scan and preparation of all tiers", content)
        self.assertNotIn("Faster", content)
        ElementTree.fromstring(content)

    def test_jarvis_auto_tuner(self):
        tuning = JarvisBenchmarkOptimizer.auto_tune_context(self.test_dir, target_token_budget=16000)
        self.assertEqual(tuning["status"], "OPTIMAL")
        self.assertEqual(tuning["selected_tier"], "Raw")
        self.assertEqual(tuning["effective_tokens"], tuning["raw_tokens"])
        self.assertEqual(tuning["estimated_savings_pct"], 0.0)

    def test_auto_tuner_uses_measured_tiers_and_reports_no_fit(self):
        rep = TZeroBenchmarkEngine.run_benchmark(self.test_dir)
        tier2 = rep.tiers[1].token_count
        tuning = JarvisBenchmarkOptimizer.auto_tune_context(target_token_budget=tier2, report=rep)
        self.assertEqual(tuning["selected_tier"], "Tier-2")
        self.assertEqual(tuning["effective_tokens"], tier2)
        self.assertEqual(tuning["estimated_savings_pct"], rep.reduction_pct)

        overview = rep.tiers[0].token_count
        tuning = JarvisBenchmarkOptimizer.auto_tune_context(target_token_budget=overview, report=rep)
        self.assertEqual(tuning["selected_tier"], "Tier-1")
        self.assertEqual(tuning["effective_tokens"], overview)

        tuning = JarvisBenchmarkOptimizer.auto_tune_context(target_token_budget=0, report=rep)
        self.assertEqual(tuning["status"], "NO_FIT")
        self.assertIsNone(tuning["selected_tier"])
        self.assertIsNone(tuning["effective_tokens"])

    def test_jarvis_orchestrator_benchmark_call(self):
        from tzero import __version__ as tz_ver

        orch = JarvisOrchestrator(workspace_root=self.test_dir)
        svg_path = os.path.join(self.test_dir, "test_terminal.svg")
        with patch.object(TZeroBenchmarkEngine, "generate_animated_svg", return_value=svg_path), patch.object(
            TZeroBenchmarkEngine, "run_benchmark", wraps=TZeroBenchmarkEngine.run_benchmark
        ) as benchmark:
            res = orch.run_autonomous_benchmark(target_budget=32000)
        benchmark.assert_called_once_with(self.test_dir)
        self.assertTrue(res.get("success"))
        self.assertEqual(res.get("version"), tz_ver)
        self.assertIn("tuning", res)


if __name__ == "__main__":
    unittest.main()
