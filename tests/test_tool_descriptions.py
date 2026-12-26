# -*- coding: utf-8 -*-
"""Regression tests for canonical MCP tool descriptions."""

import asyncio
import os
import unittest

from tzero import tzero_mcp


class TestToolDescriptions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._old = os.environ.get("TZERO_MCP_TOOL_MODE")
        os.environ["TZERO_MCP_TOOL_MODE"] = "canonical"
        cls.tools = {t.name: t for t in asyncio.run(tzero_mcp.create_mcp_server().list_tools())}

    @classmethod
    def tearDownClass(cls):
        if cls._old is not None:
            os.environ["TZERO_MCP_TOOL_MODE"] = cls._old
        else:
            os.environ.pop("TZERO_MCP_TOOL_MODE", None)

    def test_verify_security_guard_documents_detection_and_redaction(self):
        desc = self.tools["verify_security_guard"].description
        for needle in ("Shannon", "redacted", "masked", "tzero:ignore", "Parameters:", "When to use:", "When NOT to use:", "Returns:"):
            self.assertIn(needle, desc)
        self.assertGreater(len(desc), 800)

    def test_search_tools_documents_mode_aware_catalog(self):
        desc = self.tools["search_tools"].description
        for needle in ("tool-surface mode", "limit", "deterministic", "When NOT to use:"):
            self.assertIn(needle, desc)

    def test_every_canonical_tool_has_annotations_and_structured_description(self):
        for name, tool in self.tools.items():
            self.assertIsNotNone(tool.annotations, name)
            desc = tool.description or ""
            for section in ("Parameters:", "Behavior:", "Returns:"):
                self.assertIn(section, desc, f"{name} missing {section}")


if __name__ == "__main__":
    unittest.main()
