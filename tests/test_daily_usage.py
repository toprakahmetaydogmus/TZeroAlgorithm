import tempfile
import unittest
from pathlib import Path

from tzero.daily_usage import get_daily_summary, hash_machine_id, record_daily_visit


class DailyUsageTests(unittest.TestCase):
    def test_unique_users_and_sessions_counted_correctly(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "usage.json"
            s1 = record_daily_visit(store, "user-alpha", "2027-01-01")
            s2 = record_daily_visit(store, "user-alpha", "2027-01-01")
            s3 = record_daily_visit(store, "user-beta", "2027-01-01")

            self.assertEqual(s1, {"date": "2027-01-01", "unique_users": 1, "total_sessions": 1})
            self.assertEqual(s2, {"date": "2027-01-01", "unique_users": 1, "total_sessions": 2})
            self.assertEqual(s3, {"date": "2027-01-01", "unique_users": 2, "total_sessions": 3})

            summary = get_daily_summary(store, "2027-01-01")
            self.assertEqual(summary, s3)

    def test_raw_id_is_never_persisted(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "usage.json"
            raw = "secret-machine-identifier-123"
            record_daily_visit(store, raw, "2027-01-01")
            content = store.read_text(encoding="utf-8")
            self.assertNotIn(raw, content)
            self.assertIn(hash_machine_id(raw), content)

    def test_missing_day_returns_zeros(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "usage.json"
            self.assertEqual(
                get_daily_summary(store, "2099-01-01"),
                {"date": "2099-01-01", "unique_users": 0, "total_sessions": 0},
            )
