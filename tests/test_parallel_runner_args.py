# -*- coding: utf-8 -*-
"""Unit tests for scripts/run_parallel_tests.py argument parsing."""

import unittest

from scripts import run_parallel_tests as rpt


class TestParallelRunnerArgs(unittest.TestCase):
    def test_parse_shard_valid(self):
        self.assertEqual(rpt.parse_shard("1/2"), (0, 2))
        self.assertEqual(rpt.parse_shard(" 2 / 4 "), (1, 4))
        self.assertEqual(rpt.parse_shard("1/1"), (0, 1))

    def test_parse_shard_invalid(self):
        for bad in ("", "abc", "1-2", "0/2", "3/2", "1/0", "1/2/3"):
            with self.assertRaises(ValueError, msg=bad):
                rpt.parse_shard(bad)

    def test_parse_workers(self):
        self.assertEqual(rpt.parse_workers("4"), 4)
        for bad in ("0", "-2", "abc"):
            with self.assertRaises(ValueError, msg=bad):
                rpt.parse_workers(bad)

    def test_main_reports_argument_errors_with_exit_code_2(self):
        self.assertEqual(rpt.main(["--shard", "bad", "tests"]), 2)
        self.assertEqual(rpt.main(["--workers", "0", "tests"]), 2)
        self.assertEqual(rpt.main(["--shard"]), 2)

    def test_main_missing_target_returns_nonzero(self):
        self.assertNotEqual(rpt.main(["does-not-exist-dir"]), 0)


if __name__ == "__main__":
    unittest.main()
