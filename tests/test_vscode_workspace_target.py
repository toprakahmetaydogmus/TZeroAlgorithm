# -*- coding: utf-8 -*-
"""Tests for the VS Code workspace (.vscode/mcp.json) installer target."""

import json
import tempfile
import unittest
from pathlib import Path

import addmcp
from addmcp import build_client_targets, merge_server_config, server_entry


class TestVSCodeWorkspaceTarget(unittest.TestCase):
    def test_workspace_target_uses_servers_schema_and_cwd_path(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            cwd = root / "project"
            cwd.mkdir()
            (cwd / ".vscode").mkdir()
            targets = build_client_targets(
                home=root / "home",
                app_data=root / "roaming",
                local_app_data=root / "local",
                which=lambda command: None,
                cwd=cwd,
            )
            ws = next(t for t in targets if t.key == "vscode-workspace")
            self.assertEqual(ws.config_path, cwd / ".vscode" / "mcp.json")
            self.assertEqual(ws.root_key, "servers")
            self.assertTrue(ws.detected)

    def test_workspace_target_not_detected_without_vscode_folder(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            targets = build_client_targets(
                home=root / "home",
                app_data=root / "roaming",
                local_app_data=root / "local",
                which=lambda command: None,
                cwd=root,
            )
            ws = next(t for t in targets if t.key == "vscode-workspace")
            self.assertFalse(ws.detected)

    def test_merge_writes_stdio_servers_block(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            server = root / "tzero-mcp"
            server.write_bytes(b"bin")
            target = addmcp.ClientTarget(
                "vscode-workspace", "VS Code Workspace", root / ".vscode" / "mcp.json", "servers", True
            )
            res = merge_server_config(target, server)
            self.assertEqual(res["status"], "installed")
            data = json.loads(target.config_path.read_text(encoding="utf-8"))
            entry = data["servers"]["tzero"]
            self.assertEqual(entry["type"], "stdio")
            self.assertEqual(entry["command"], str(server.resolve()))
            self.assertEqual(entry, server_entry(target, server))

    def test_vscode_alias_includes_workspace_target(self):
        source = Path(addmcp.__file__).read_text(encoding="utf-8")
        self.assertIn('"vscode": ["vscode", "vscode-workspace"]', source)
        self.assertIn('"vscode-workspace": ["vscode-workspace"]', source)


if __name__ == "__main__":
    unittest.main()
