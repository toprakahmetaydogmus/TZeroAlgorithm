# -*- coding: utf-8 -*-
"""Tests for the --slim 5-tool MCP surface."""

import asyncio
import os
import unittest

from tzero import tzero_mcp

EXPECTED_SLIM_TOOLS = {
    "build_project_context",
    "analyze_change_impact",
    "verify_security_guard",
    "generate_architectural_passport",
    "execute_codebase_workflow",
}


class TestSlimToolMode(unittest.TestCase):
    def test_slim_mode_exposes_five_essential_tools(self):
        old = os.environ.get("TZERO_MCP_TOOL_MODE")
        os.environ["TZERO_MCP_TOOL_MODE"] = "slim"
        try:
            tools = asyncio.run(tzero_mcp.create_mcp_server().list_tools())
        finally:
            if old is None:
                os.environ.pop("TZERO_MCP_TOOL_MODE", None)
            else:
                os.environ["TZERO_MCP_TOOL_MODE"] = old
        self.assertEqual({t.name for t in tools}, EXPECTED_SLIM_TOOLS)
        for tool in tools:
            self.assertIsNotNone(tool.annotations, tool.name)
            self.assertIn("When to use:", tool.description or "", tool.name)
            self.assertIn("Returns:", tool.description or "", tool.name)


if __name__ == "__main__":
    unittest.main()
