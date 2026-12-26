# -*- coding: utf-8 -*-
"""Unit tests for scripts/verify_markdown_links.py."""

import pathlib
import tempfile
import unittest

from scripts import verify_markdown_links as vml


class TestVerifyMarkdownLinks(unittest.TestCase):
    def test_github_double_hyphen_slug_is_preserved(self):
        self.assertIn(
            "whats-new-in-v1200-turbo-rust-hybrid-core--multi-language-tree-sitter",
            vml.extract_anchors("## What's New in v12.0.0: Turbo Rust Hybrid Core & Multi-Language Tree-Sitter"),
        )

    def test_explicit_anchor_and_heading_slug_both_extracted(self):
        text = '<a id="custom-id"></a>\n## My Section Two\n'
        anchors = vml.extract_anchors(text)
        self.assertIn("custom-id", anchors)
        self.assertIn("my-section-two", anchors)

    def test_check_file_accepts_uri_scheme_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = pathlib.Path(tmp) / "doc.md"
            doc.write_text(
                "See [wallet](ethereum:0xABC) and [mail](mailto:a@b.c) and [web](https://example.com).\n",
                encoding="utf-8",
            )
            self.assertTrue(vml.check_file(str(doc)))

    def test_check_file_detects_broken_internal_anchor(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = pathlib.Path(tmp) / "doc.md"
            doc.write_text("Jump [here](#does-not-exist)\n", encoding="utf-8")
            self.assertFalse(vml.check_file(str(doc)))

    def test_check_file_detects_broken_relative_file_and_remote_anchor(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / "other.md"
            target.write_text("## Real Section\n", encoding="utf-8")
            doc = pathlib.Path(tmp) / "doc.md"
            doc.write_text(
                "[missing](nope.md) [bad anchor](other.md#not-real) [good](other.md#real-section)\n",
                encoding="utf-8",
            )
            self.assertFalse(vml.check_file(str(doc)))


if __name__ == "__main__":
    unittest.main()
