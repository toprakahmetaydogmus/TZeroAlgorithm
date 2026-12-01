# -*- coding: utf-8 -*-
"""Comprehensive Unit Tests for T-Zero Anti-REA Armor Engine.

Developer: Toprak Ahmet Aydoğmuş (Siber Akademi)
Part of Siber Akademi T-Zero Context Architect Master Edition.
License: MIT
"""

import os
import sys
import tempfile
import unittest
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

class TestRemovedArmor(unittest.TestCase):
    def test_08_mcp_workflow_blocks_armor_actions(self):
        import asyncio
        from tzero.tzero_mcp import create_mcp_server

        server = create_mcp_server()
        for action in ("armor", "anti_rea", "audit_rea", "armor_against_ai_reverse_engineering", "audit_ai_decompilation_resistance"):
            res = asyncio.run(server.call_tool("execute_codebase_workflow", {"action": action}))
            txt = getattr(getattr(res, "content", [res])[0], "text", str(res))
            self.assertIn("Unknown action", txt)

    def test_09_offline_sqlite_telemetry_and_cli(self):
        """Verify tzero_telemetry SQLite recording, aggregation, and CLI --telemetry --format json."""
        import json
        from tzero.tzero_telemetry import record_event, get_summary, render_report

        with tempfile.TemporaryDirectory() as tmp:
            db_file = os.path.join(tmp, "telemetry_test.db")
            env = os.environ.copy()
            env["TZERO_TELEMETRY_DB"] = db_file
            old_env = os.environ.get("TZERO_TELEMETRY_DB")
            os.environ["TZERO_TELEMETRY_DB"] = db_file
            try:
                rec = record_event("pack", 10000, 1200, workspace_dir=tmp)
                self.assertEqual(rec["saved_tokens"], 8800)
                summary = get_summary(workspace_dir=tmp, days=7)
                self.assertEqual(summary["runs"], 1)
                self.assertEqual(summary["saved_tokens"], 8800)
                self.assertAlmostEqual(summary["reduction_pct"], 88.0, places=1)
                self.assertIn("Offline SQLite Telemetry", render_report(workspace_dir=tmp))

                proc = subprocess.run(
                    [sys.executable, "-m", "tzero.tzero_v3", "telemetry", "--format", "json"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    cwd=str(REPO_ROOT),
                    env=env,
                    timeout=10,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                parsed = json.loads(proc.stdout)
                self.assertEqual(parsed["saved_tokens"], 8800)
            finally:
                if old_env is None:
                    os.environ.pop("TZERO_TELEMETRY_DB", None)
                else:
                    os.environ["TZERO_TELEMETRY_DB"] = old_env
