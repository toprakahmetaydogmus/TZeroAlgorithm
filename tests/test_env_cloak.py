# -*- coding: utf-8 -*-
"""Comprehensive tests for TZero EnvCloak (prefix masking, hook ask/deny policy, blind execution proxy)."""

import asyncio
import base64
import hashlib
import json
import os
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tzero import tzero_hooks
from tzero.tzero_env_cloak import (
    EnvCloak,
    cloak_env_file,
    cloak_env_text,
    mask_secret_value,
    set_env_access_policy,
)


class TestTZeroEnvCloak(unittest.TestCase):
    def test_prefix_only_masking_classifies_providers_and_hides_raw_secrets(self):
        secrets = {
            "OPENAI_API_KEY": ("sk-proj-" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6", "openai_project", "sk-pro"),
            "NVIDIA_API_KEY": ("nvapi-" + "X9y8Z7w6V5u4T3s2R1q0P9o8N7m6L5k4", "nvidia_nim", "nvapi-"),
            "GEMINI_API_KEY": ("AIzaSy" + "Q1W2E3R4T5Y6U7I8O9P0a1s2d3f4", "google_gemini", "AIzaSy"),
            "ANTHROPIC_API_KEY": ("sk-ant-" + "api03-SecretPayload1234567890", "anthropic_claude", "sk-ant"),
            "GITHUB_TOKEN": ("ghp_" + "9876543210abcdef1234567890abcdef", "github_pat", "ghp_98"),
            "GROQ_API_KEY": ("gsk_" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456", "groq", "gsk_Ab"),
            "DATABASE_URL": ("postgres://admin:UltraSecretPass@db.internal:5432/prod", "connection_uri", "postgres://***"),
            "SHORT_PIN": ("pin9876", "generic_secret", ""),
        }

        for k, (val, expected_provider, expected_prefix) in secrets.items():
            rep = mask_secret_value(k, val)
            self.assertEqual(rep["provider"], expected_provider)
            self.assertEqual(rep["prefix_hint"], expected_prefix)
            self.assertTrue(rep["ref"].startswith("TZREF_"))
            # Ensure sensitive body never appears in masked output.
            if len(val) >= 12:
                self.assertNotIn(val[8:], rep["masked_value"])
            else:
                self.assertNotIn(val, rep["masked_value"])
            self.assertNotIn("UltraSecretPass", rep["masked_value"])

    def test_cloak_env_file_keeps_safe_public_vars_and_jails_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_p = Path(tmp) / ".env"
            openai_sec = "sk-proj-" + "VerySecretValue1234567890"
            nvidia_sec = "nvapi-" + "AnotherVerySecret987654321"
            env_p.write_text(
                f"PORT=8080\nNODE_ENV=production\nOPENAI_API_KEY={openai_sec}\nNVIDIA_API_KEY={nvidia_sec}\n",
                encoding="utf-8",
            )
            rep = cloak_env_file(".env", workspace_dir=tmp)
            self.assertTrue(rep["exists"])
            self.assertEqual(rep["masked_variables"], 2)
            self.assertIn("PORT=8080", rep["cloaked_text"])
            self.assertIn("OPENAI_API_KEY=sk-pro***", rep["cloaked_text"])
            self.assertIn("NVIDIA_API_KEY=nvapi-***", rep["cloaked_text"])
            self.assertNotIn("VerySecretValue", rep["cloaked_text"])
            self.assertNotIn("AnotherVerySecret", rep["cloaked_text"])

            with self.assertRaises(ValueError):
                cloak_env_file(str(Path(tmp).parent / "outside.env"), workspace_dir=tmp)

    def test_hooks_env_access_policy_supports_deny_and_ask_with_cloaked_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            openai_sec = "sk-proj-" + "TopSecretHookPayload12345"
            (Path(tmp) / ".env").write_text(f"OPENAI_API_KEY={openai_sec}\n", encoding="utf-8")

            # Default deny mode preserves block + exit code 2 while attaching cloakedPreview
            verdict_deny = tzero_hooks.evaluate_pre_tool_use(
                {"tool_name": "Read", "tool_input": {"file_path": ".env"}},
                workspace_dir=tmp,
            )
            self.assertEqual(verdict_deny["decision"], "block")
            self.assertEqual(verdict_deny["exit_code"], 2)
            self.assertIn("sk-pro***", verdict_deny.get("cloakedPreview", ""))
            self.assertNotIn("TopSecretHookPayload", json.dumps(verdict_deny))

            # Explicit ask mode prompts developer interactively without leaking raw secret
            set_env_access_policy("ask", workspace_dir=tmp)
            verdict_ask = tzero_hooks.evaluate_pre_tool_use(
                {"tool_name": "Read", "tool_input": {"file_path": ".env"}},
                workspace_dir=tmp,
            )
            self.assertEqual(verdict_ask["decision"], "ask")
            self.assertEqual(verdict_ask["hookSpecificOutput"]["permissionDecision"], "ask")
            self.assertEqual(verdict_ask["exit_code"], 0)
            self.assertIn("sk-pro***", verdict_ask.get("cloakedPreview", ""))
            self.assertNotIn("TopSecretHookPayload", json.dumps(verdict_ask))

    def test_blind_execution_proxy_uses_real_key_and_scrubs_all_leaks(self):
        with tempfile.TemporaryDirectory() as tmp:
            nvidia_sec = "nvapi-" + "LiveBlindExecSecret9876543210"
            expected_digest = hashlib.sha256(nvidia_sec.encode("utf-8")).hexdigest()
            (Path(tmp) / ".env").write_text(f"NVIDIA_API_KEY={nvidia_sec}\n", encoding="utf-8")

            script = (
                "import base64, hashlib, os, sys, urllib.parse\n"
                "k = os.environ['NVIDIA_API_KEY']\n"
                "print('KEY_SHA=' + hashlib.sha256(k.encode()).hexdigest())\n"
                "print('RAW_LEAK=' + k)\n"
                "print('URL_LEAK=' + urllib.parse.quote(k, safe=''))\n"
                "print('B64_LEAK=' + base64.b64encode(k.encode()).decode())\n"
                "print('ERR_LEAK=' + k, file=sys.stderr)\n"
            )
            cloak = EnvCloak(workspace_dir=tmp)
            res = cloak.run_with_cloaked_env([sys.executable, "-c", script])
            self.assertEqual(res["returncode"], 0)
            self.assertTrue(res["redacted_outputs"])
            self.assertIn(f"KEY_SHA={expected_digest}", res["stdout"])
            self.assertIn("nvapi-***[REDACTED:nvidia_nim|", res["stdout"])
            self.assertNotIn(nvidia_sec, res["stdout"])
            self.assertNotIn(urllib.parse.quote(nvidia_sec, safe=""), res["stdout"])
            self.assertNotIn(base64.b64encode(nvidia_sec.encode()).decode(), res["stdout"])
            self.assertNotIn(nvidia_sec, res["stderr"])

    def test_mcp_env_inspect_and_guard_enforce_zero_leak(self):
        from tzero import tzero_mcp

        with tempfile.TemporaryDirectory() as tmp:
            groq_sec = "gsk_" + "McpSecretShouldNeverAppear123456"
            (Path(tmp) / ".env").write_text(f"GROQ_API_KEY={groq_sec}\n", encoding="utf-8")

            with mock.patch.dict(os.environ, {"TZERO_MCP_TOOL_MODE": "canonical"}):
                os.environ.pop("TZERO_MCP_ALLOW_WRITES", None)
                os.environ.pop("TZERO_MCP_ALLOW_ENV_EXEC", None)
                srv = tzero_mcp.create_mcp_server()

                res_inspect = asyncio.run(srv.call_tool(
                    "execute_codebase_workflow",
                    {"action": "env_inspect", "target": tmp},
                ))
                txt_inspect = res_inspect[0].text if isinstance(res_inspect, list) else res_inspect.content[0].text
                self.assertIn("gsk_", txt_inspect)
                self.assertIn("groq", txt_inspect)
                self.assertNotIn("McpSecretShouldNeverAppear", txt_inspect)

                res_pol = asyncio.run(srv.call_tool(
                    "execute_codebase_workflow",
                    {"action": "env_policy", "target": tmp, "options": {"mode": "ask"}},
                ))
                txt_pol = res_pol[0].text if isinstance(res_pol, list) else res_pol.content[0].text
                self.assertIn("MCP GUARD", txt_pol)

                res_exec = asyncio.run(srv.call_tool(
                    "execute_codebase_workflow",
                    {"action": "env_run", "target": tmp, "options": {"cmd": ["python", "--version"]}},
                ))
                txt_exec = res_exec[0].text if isinstance(res_exec, list) else res_exec.content[0].text
                self.assertIn("MCP GUARD", txt_exec)


if __name__ == "__main__":
    unittest.main()
