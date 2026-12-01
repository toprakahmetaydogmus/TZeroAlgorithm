import unittest
from unittest.mock import patch

from tzero.desktop_updater import check_on_startup


class DesktopUpdaterTests(unittest.TestCase):
    def test_startup_update_is_disabled(self):
        with patch("urllib.request.urlopen", side_effect=AssertionError("unexpected network")), patch(
            "subprocess.Popen", side_effect=AssertionError("unexpected process")
        ):
            self.assertFalse(check_on_startup())
