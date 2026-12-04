# -*- coding: utf-8 -*-
"""Regression suite covering Issues #58, #59, path prefix bypass, XSS, and MCP write guards."""

import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


class TestSecurityIssuesRegression(unittest.TestCase):
    def test_diagnose_and_heal_system_and_rules_jail_via_mcp(self):
        from tzero import tzero_mcp

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"TZERO_MCP_TOOL_MODE": "all"}):
                os.environ.pop("TZERO_MCP_ALLOW_WRITES", None)
                server = tzero_mcp.create_mcp_server()

                res_heal = asyncio.run(server.call_tool(
                    "diagnose_and_heal_system",
                    {"workspace_dir": tmp, "auto_repair": True, "dry_run": False},
                ))
                heal_txt = res_heal[0].text if isinstance(res_heal, list) else res_heal.content[0].text
                self.assertIn("MCP GUARD", heal_txt)

                outside_dir = str(Path(ROOT_DIR).parent / "__tzero_nonexistent_outside__")
                res_rules = asyncio.run(server.call_tool(
                    "manage_architecture_rules",
                    {"action": "update", "project_root": outside_dir, "rule_name": "pwn"},
                ))
                rules_txt = res_rules[0].text if isinstance(res_rules, list) else res_rules.content[0].text
                self.assertIn("Access denied", rules_txt)

    def test_superdesign_iterate_and_scip_reject_arbitrary_file_reads(self):
        from tzero.tzero_superdesign import superdesign_iterate
        from tzero.tzero_scip import ScipIndexImporter

        with tempfile.TemporaryDirectory() as tmp:
            outside_file = str(Path(ROOT_DIR).parent / "hosts_fake_outside.txt")
            out = superdesign_iterate(design_file=outside_file, feedback="refine", workspace_path=tmp)
            self.assertFalse(out["success"])
            self.assertIn("Access denied", out["error"])

            home_probe = os.path.join(os.path.expanduser("~"), "__tzero_nonexistent_home_probe.scip")
            with self.assertRaises(ValueError):
                ScipIndexImporter.load(home_probe)

    def test_sibling_prefix_bypass_blocked_in_debt_golden_budget(self):
        from tzero.tzero_debt import CodeHealthAnalyzer
        from tzero.tzero_golden import ASTGoldenRegressionEngine
        from tzero.tzero_budget import ASTTokenBudgetOptimizer

        ws_real = os.path.realpath(".")
        sibling = ws_real + "_evil_sibling"
        with self.assertRaises(ValueError):
            ASTTokenBudgetOptimizer.estimate_raw_tokens(sibling)
        with self.assertRaises(ValueError):
            CodeHealthAnalyzer.analyze_workspace(sibling)
        g_res = ASTGoldenRegressionEngine.verify_against_golden(sibling)
        self.assertFalse(g_res["success"])

    def test_gateway_escapes_html_logs_and_defaults_to_localhost(self):
        if not (ROOT_DIR / "tzero_gateway.py").is_file():
            self.skipTest("tzero_gateway.py is not present in this checkout")
        import tzero_gateway

        tzero_gateway.METRICS["recent_logs"] = [{
            "time": "12:00:00",
            "model": "<script>alert(1)</script>",
            "orig_tokens": 100,
            "pruned_tokens": 10,
            "reduction_pct": "90.0%",
            "saved_dollars": "$0.01",
            "secrets_blocked": 0,
        }]
        resp = asyncio.run(tzero_gateway.dashboard())
        html_body = resp.body.decode("utf-8") if hasattr(resp, "body") else str(resp)
        self.assertNotIn("<script>alert(1)</script>", html_body)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html_body)

        gw_src = (ROOT_DIR / "tzero_gateway.py").read_text(encoding="utf-8")
        self.assertIn('os.environ.get("GATEWAY_HOST", "127.0.0.1")', gw_src)
        self.assertNotIn('allow_origins=["*"]', gw_src)


if __name__ == "__main__":
    unittest.main()
