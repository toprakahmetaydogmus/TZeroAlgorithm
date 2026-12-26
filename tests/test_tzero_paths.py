# -*- coding: utf-8 -*-
"""Tests for cross-platform path containment helper."""

import os
import tempfile
import unittest
from unittest import mock

from tzero.tzero_paths import path_within


class TestPathWithin(unittest.TestCase):
    def test_nested_and_sibling_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.join(tmp, "workspace")
            nested = os.path.join(root, "src", "app.py")
            sibling = os.path.join(tmp, "workspace2", "app.py")
            self.assertTrue(path_within(nested, root))
            self.assertTrue(path_within(root, root))
            self.assertFalse(path_within(sibling, root))
            self.assertFalse(path_within(os.path.join(root, "..", "other.py"), root))

    def test_different_drives_do_not_raise(self):
        """commonpath raises ValueError across Windows drives; containment must just be False."""
        if os.name == "nt":
            nested_on_c = "C:\\repo\\module.py"
            root_on_f = "F:\\temp\\shadow"
            self.assertFalse(path_within(nested_on_c, root_on_f))
            self.assertFalse(path_within(root_on_f, nested_on_c))
        with mock.patch("os.path.commonpath", side_effect=ValueError("different drives")):
            self.assertFalse(path_within("/a/b/c.py", "/a/b"))

    def test_empty_inputs_are_never_contained(self):
        self.assertFalse(path_within("", "/tmp"))
        self.assertFalse(path_within("/tmp/a.py", ""))
        self.assertFalse(path_within("", ""))

    def test_traversal_segments_are_resolved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.join(tmp, "ws")
            outside = os.path.join(tmp, "outside.py")
            self.assertFalse(path_within(os.path.join(root, "..", "outside.py"), root))
            self.assertTrue(path_within(outside, tmp))


if __name__ == "__main__":
    unittest.main()
