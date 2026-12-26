# -*- coding: utf-8 -*-
"""Unit tests for T-Zero Agency static rule patterns."""

import unittest

from tzero.tzero_agency import FSTRING_SQL_RE


class TestAgencyRulePatterns(unittest.TestCase):
    def test_fstring_sql_matches_real_sql(self):
        samples = [
            'q = f"SELECT * FROM users WHERE id={uid}"',
            "q = f'SELECT name FROM t'",
            'q = f"INSERT INTO logs VALUES ({row})"',
            'q = f"UPDATE users SET name={name}"',
            'q = f"DELETE FROM sessions WHERE id={sid}"',
        ]
        for sample in samples:
            self.assertTrue(FSTRING_SQL_RE.search(sample), sample)

    def test_fstring_sql_ignores_ordinary_update_strings(self):
        samples = [
            'bullets.append(f"update `{bname}` with {n} hunks")',
            'msg = f"updated {count} files"',
            'sql = "SELECT * FROM users"',
            'other = f"SELECT something"',
        ]
        for sample in samples:
            self.assertFalse(FSTRING_SQL_RE.search(sample), sample)


if __name__ == "__main__":
    unittest.main()
