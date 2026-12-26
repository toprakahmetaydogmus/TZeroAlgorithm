# -*- coding: utf-8 -*-
"""Unit tests for scripts/sync_release_metadata.py helpers."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts import sync_release_metadata as srm


class TestSyncReleaseMetadataHelpers(unittest.TestCase):
    def test_update_json_version_syncs_all_package_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "server.json"
            p.write_text(json.dumps({
                "version": "1.0.0",
                "packages": [
                    {"registryType": "pypi", "identifier": "x", "version": "1.0.0"},
                    {"registryType": "npm", "identifier": "x", "version": "1.0.0"},
                ],
            }), encoding="utf-8")

            changed = srm._update_json_version(p, "2.0.0", ["version", "packages[0].version"], check_only=False)
            self.assertTrue(changed)
            data = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(data["version"], "2.0.0")
            self.assertEqual([pkg["version"] for pkg in data["packages"]], ["2.0.0", "2.0.0"])

            # check-only reports drift without writing
            self.assertTrue(srm._update_json_version(p, "3.0.0", ["version", "packages[0].version"], check_only=True))
            self.assertEqual(json.loads(p.read_text(encoding="utf-8"))["version"], "2.0.0")

    def test_update_json_version_no_change_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "server.json"
            p.write_text(json.dumps({
                "version": "2.0.0",
                "packages": [{"version": "2.0.0"}],
            }), encoding="utf-8")
            self.assertFalse(srm._update_json_version(p, "2.0.0", ["version", "packages[0].version"], check_only=True))

    def test_regex_replace_reports_and_respects_check_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "manifest.txt"
            p.write_text("PackageVersion: 1.0.0\n", encoding="utf-8")
            pattern = r"(?m)^(PackageVersion:\s*).+$"
            self.assertTrue(srm._regex_replace(p, pattern, r"\g<1>2.0.0", check_only=True))
            self.assertIn("1.0.0", p.read_text(encoding="utf-8"))
            self.assertTrue(srm._regex_replace(p, pattern, r"\g<1>2.0.0", check_only=False))
            self.assertIn("2.0.0", p.read_text(encoding="utf-8"))
            self.assertFalse(srm._regex_replace(p, pattern, r"\g<1>2.0.0", check_only=True))


if __name__ == "__main__":
    unittest.main()
