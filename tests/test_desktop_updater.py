import unittest
from unittest.mock import patch

from tzero.desktop_updater import (
    build_update_notice,
    check_on_startup,
    is_update_required,
    parse_version,
)


class DesktopUpdaterTests(unittest.TestCase):
    def test_startup_update_is_disabled(self):
        with patch("urllib.request.urlopen", side_effect=AssertionError("unexpected network")), patch(
            "subprocess.Popen", side_effect=AssertionError("unexpected process")
        ):
            self.assertFalse(check_on_startup())

    def test_parse_version_handles_prefix_and_extra_parts(self):
        self.assertEqual(parse_version("v12.4.8"), (12, 4, 8))
        self.assertEqual(parse_version("14.0"), (14, 0))
        self.assertEqual(parse_version(""), (0,))

    def test_is_update_required_compares_versions_accurately(self):
        self.assertTrue(is_update_required("v12.4.7", "v12.4.8"))
        self.assertTrue(is_update_required("12.4", "12.4.8"))
        self.assertFalse(is_update_required("v12.4.8", "v12.4.8"))
        self.assertFalse(is_update_required("v13.0.0", "v12.4.8"))

    def test_build_update_notice_returns_structured_payload(self):
        outdated = build_update_notice("v12.0.0", "v12.4.8", "https://example.com/release")
        self.assertTrue(outdated["update_required"])
        self.assertIn("Pro features", outdated["message"])

        current = build_update_notice("v12.4.8", "v12.4.8")
        self.assertFalse(current["update_required"])
        self.assertIn("Up to date", current["message"])
