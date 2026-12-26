# -*- coding: utf-8 -*-
"""File-path confinement tests for read-only MCP tools."""

import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path

from tzero import tzero_mcp

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def tool_text(result):
    if isinstance(result, tuple):
        result = result[0]
    content = getattr(result, "content", result)
    return content[0].text


class TestMcpFilePathJail(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        old = os.environ.get("TZERO_MCP_TOOL_MODE")
        os.environ["TZERO_MCP_TOOL_MODE"] = "canonical"
        try:
            cls.server = tzero_mcp.create_mcp_server()
        finally:
            if old is None:
                os.environ.pop("TZERO_MCP_TOOL_MODE", None)
            else:
                os.environ["TZERO_MCP_TOOL_MODE"] = old

    def test_helper_allows_workspace_and_temp_only(self):
        self.assertTrue(tzero_mcp.is_allowed_mcp_path(str(ROOT_DIR / "README.md")))
        self.assertFalse(tzero_mcp.is_allowed_mcp_path(os.path.join(os.path.expanduser("~"), "__probe_outside_repo__.py")))
        self.assertFalse(tzero_mcp.is_allowed_mcp_path(""))

    def test_passport_tool_denies_home_file_outside_scope(self):
        outside = os.path.join(os.path.expanduser("~"), "__probe_outside_repo__.py")
        text = tool_text(asyncio.run(self.server.call_tool(
            "generate_architectural_passport", {"file_path": outside}
        )))
        self.assertIn("Access denied", text)

    def test_passport_tool_accepts_workspace_file(self):
        text = tool_text(asyncio.run(self.server.call_tool(
            "generate_architectural_passport", {"file_path": "tzero/tzero_paths.py"}
        )))
        self.assertNotIn("Access denied", text)
        self.assertIn("Architectural Passport", text)

    def test_passport_tool_accepts_temp_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "probe_mod.py")
            with open(target, "w", encoding="utf-8") as fh:
                fh.write("def probe(x: int) -> int:\n    return x + 1\n")
            text = tool_text(asyncio.run(self.server.call_tool(
                "generate_architectural_passport", {"file_path": target}
            )))
            self.assertNotIn("Access denied", text)

    def test_transpile_tool_denies_outside_file(self):
        outside = os.path.join(os.path.expanduser("~"), "__probe_outside_repo__.py")
        text = tool_text(asyncio.run(self.server.call_tool(
            "transpile_model_bridge", {"file_path": outside}
        )))
        self.assertIn("Access denied", text)

    def test_memory_store_rejects_traversal_store_name(self):
        for bad in ("../evil", "a/b", "..", "has space", "x" * 65):
            text = tool_text(asyncio.run(self.server.call_tool(
                "manage_memory_store", {"operation": "list", "store_name": bad}
            )))
            self.assertIn("Invalid store_name", text, bad)

    def test_memory_store_rejects_outside_project_root(self):
        outside = os.path.join(os.path.expanduser("~"), "__mcp_outside_root__")
        text = tool_text(asyncio.run(self.server.call_tool(
            "manage_memory_store", {"operation": "list", "project_root": outside}
        )))
        self.assertIn("Access denied", text)

    def test_memory_store_export_rejects_outside_path(self):
        outside = os.path.join(os.path.expanduser("~"), "__mcp_outside_export__.json")
        text = tool_text(asyncio.run(self.server.call_tool(
            "manage_memory_store", {"operation": "export", "content": outside}
        )))
        self.assertIn("Access denied", text)

    def test_query_memory_store_rejects_outside_project_root(self):
        outside = os.path.join(os.path.expanduser("~"), "__mcp_outside_query_root__")
        text = tool_text(asyncio.run(self.server.call_tool(
            "query_memory_store", {"query": "tzero", "project_root": outside}
        )))
        self.assertIn("Access denied", text)

    def test_query_memory_store_accepts_temp_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            text = tool_text(asyncio.run(self.server.call_tool(
                "query_memory_store", {"query": "tzero", "project_root": tmp}
            )))
            self.assertNotIn("Access denied", text)

    def test_memory_store_accepts_temp_scoped_root_and_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            text = tool_text(asyncio.run(self.server.call_tool(
                "manage_memory_store", {"operation": "list", "store_name": "team_memory", "project_root": tmp}
            )))
            self.assertNotIn("Access denied", text)
            self.assertNotIn("Invalid store_name", text)
            self.assertIn("team_memory", text)


if __name__ == "__main__":
    unittest.main()
