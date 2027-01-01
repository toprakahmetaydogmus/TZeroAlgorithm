import tempfile
import unittest
from pathlib import Path

from tzero.pro_gate import evaluate_release_gate


class ProGateTests(unittest.TestCase):
    def test_outdated_version_is_blocked_with_update_notice(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "usage.json"
            result = evaluate_release_gate(
                current_version="v12.0.0",
                min_version="v12.4.8",
                machine_id="dev-machine-1",
                usage_store=store,
                date_str="2027-01-01",
            )
            self.assertFalse(result["allowed"])
            self.assertTrue(result["update"]["update_required"])
            self.assertEqual(result["usage"]["unique_users"], 1)
            self.assertIn("Do you like TZero?", result["feedback_banner"])

    def test_current_version_is_allowed_without_store(self):
        result = evaluate_release_gate(
            current_version="v12.4.8",
            min_version="v12.4.8",
            machine_id="dev-machine-2",
        )
        self.assertTrue(result["allowed"])
        self.assertFalse(result["update"]["update_required"])
        self.assertIsNone(result["usage"])
