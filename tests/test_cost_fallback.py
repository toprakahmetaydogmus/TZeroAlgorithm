# -*- coding: utf-8 -*-
"""Free-mode fallback tests for TokenCostCalculator."""

import tempfile
import unittest
from unittest import mock

import tzero.tzero_cost as cost_mod
from tzero.tzero_cost import TokenCostCalculator


class TestCostFallback(unittest.TestCase):
    def test_calculate_cost_measures_without_pro_packer(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(f"{tmp}/service.py", "w", encoding="utf-8") as fh:
                body = "\n".join(f"    v{i} = {i} * 2 + 1" for i in range(1200))
                fh.write("def compute():\n" + body + "\n    return v0\n")

            with mock.patch.object(cost_mod, "TokenBudgetPacker", None):
                report = TokenCostCalculator.calculate_cost(tmp)

            self.assertEqual(report.total_files, 1)
            self.assertGreater(report.raw_tokens, 0)
            self.assertLess(report.tzero_pruned_tokens, report.raw_tokens)
            self.assertGreater(report.reduction_pct, 0.0)
            self.assertIn("Anthropic Claude 3.5 Sonnet", [c.model_name for c in report.comparisons])


if __name__ == "__main__":
    unittest.main()
