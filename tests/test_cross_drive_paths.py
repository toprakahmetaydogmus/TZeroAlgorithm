# -*- coding: utf-8 -*-
"""Cross-drive Windows regression tests for containment checks."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tzero.tzero_superdesign import superdesign_iterate


class TestCrossDriveContainment(unittest.TestCase):
    def test_superdesign_iterate_does_not_fail_when_commonpath_raises(self):
        """Windows TEMP on another drive makes os.path.commonpath raise ValueError."""
        real_commonpath = os.path.commonpath

        def fake_commonpath(paths):
            # Emulate Windows behaviour: raise only when drives differ.
            try:
                if os.path.splitdrive(str(next(iter(paths))))[0].lower() != os.path.splitdrive(str(list(paths)[1]))[0].lower():
                    raise ValueError("Paths don't have the same drive")
            except (StopIteration, IndexError):
                pass
            return real_commonpath(paths)

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            design = ws / "landing.html"
            design.write_text("<html><body>hello</body></html>", encoding="utf-8")

            with mock.patch("tempfile.gettempdir", return_value="Z:\\different-drive-temp"):
                with mock.patch("os.path.commonpath", side_effect=fake_commonpath):
                    result = superdesign_iterate(str(design), "make it bolder", variations=1, workspace_path=str(ws))

            self.assertTrue(result.get("success"), result)
            self.assertNotIn("same drive", str(result.get("error", "")))
            self.assertEqual(len(result.get("files_to_create", [])), 1)

    def test_superdesign_iterate_still_blocks_outside_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir()
            outside = Path(tmp) / "secret.html"
            outside.write_text("<html></html>", encoding="utf-8")

            # Force an isolated temp root so `outside` is not under TEMP.
            with mock.patch("tempfile.gettempdir", return_value=str(ws / "tmp")):
                result = superdesign_iterate(str(outside), "tweak", variations=1, workspace_path=str(ws))

            self.assertFalse(result.get("success"))
            self.assertIn("Access denied", result.get("error", ""))


if __name__ == "__main__":
    unittest.main()
