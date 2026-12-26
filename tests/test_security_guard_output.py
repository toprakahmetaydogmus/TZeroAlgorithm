# -*- coding: utf-8 -*-
"""MCP verify_security_guard output: severity, rule id, confidence and masking."""

import asyncio
import os
import unittest

from tzero import tzero_mcp


def tool_text(result):
    if isinstance(result, tuple):
        result = result[0]
    content = getattr(result, "content", result)
    return content[0].text


class TestSecurityGuardOutput(unittest.TestCase):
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

    def test_snippet_finding_is_redacted_and_scored(self):
        key = "sk-1234567890abcdef1234567890abcdef1234"
        text = tool_text(asyncio.run(self.server.call_tool(
            "verify_security_guard", {"action": "scan", "content": f'API_KEY = "{key}"'}
        )))
        self.assertIn("Zero-Leak Security Alert", text)
        self.assertNotIn(key, text)
        self.assertIn("sk-****...****1234", text)
        self.assertIn("[CRITICAL]", text)
        self.assertIn("SEC-AI-001", text)
        self.assertIn("confidence=", text)

    def test_tzero_ignore_hides_intentional_key(self):
        key = "sk-1234567890abcdef1234567890abcdef1234"
        text = tool_text(asyncio.run(self.server.call_tool(
            "verify_security_guard",
            {"action": "scan", "content": f'API_KEY = "{key}"  # tzero:ignore'},
        )))
        self.assertIn("ZERO-LEAK PASS", text)

    def test_helper_formats_missing_mask_gracefully(self):
        line = tzero_mcp._format_secret_finding({
            "line": 3, "severity": "HIGH", "rule_id": "SEC-X", "confidence": 0.7,
            "desc": "Provider: key", "masked_value": "",
        })
        self.assertIn("Line 3", line)
        self.assertIn("SEC-X", line)
        self.assertNotIn("— `", line)


if __name__ == "__main__":
    unittest.main()
