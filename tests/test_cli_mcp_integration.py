# -*- coding: utf-8 -*-
"""Integration tests for CLI, NVIDIA NIM provider, SARIF audit, MCP workflows, Packer telemetry, and Dashboard APIs."""

import asyncio
import contextlib
import io
import json
import os
import sys
import tempfile
import threading
import types
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import MagicMock, patch

from tzero import tzero_mcp, tzero_v3
from tzero.tzero_dashboard import start_dashboard_server
from tzero.tzero_packer import TokenBudgetPacker
from tzero.tzero_telemetry import get_summary, record_event


class TestNvidiaProviderUpgrades(unittest.TestCase):
    def test_nemotron_aliases_and_payload(self):
        provider = tzero_v3.NvidiaProvider()
        self.assertEqual(
            provider.resolve_model("nemotron-super"),
            "nvidia/llama-3.3-nemotron-super-49b-v1",
        )
        self.assertEqual(
            provider.resolve_model("nemotron-ultra"),
            "nvidia/llama-3.1-nemotron-ultra-253b-v1",
        )
        self.assertEqual(
            provider.resolve_model("nemotron-nano"),
            "nvidia/nvidia-nemotron-nano-9b-v2",
        )
        payload = provider.format_payload(
            "nemotron-super-49b",
            [{"role": "user", "content": "hi"}],
            stream=True,
        )
        self.assertEqual(payload["model"], "nvidia/llama-3.3-nemotron-super-49b-v1")
        self.assertTrue(payload["stream"])
        self.assertEqual(len(provider.get_models()), 5)
        all_models = provider.get_all_models()
        self.assertEqual(all_models, provider.get_models(include_extended=True))
        for expected_ext in (
            "nvidia/llama-3.3-nemotron-super-49b-v1",
            "nvidia/llama-3.1-nemotron-ultra-253b-v1",
            "nvidia/nvidia-nemotron-nano-9b-v2",
            "nvidia/nv-embedqa-e5-v5",
            "nvidia/nv-rerankqa-mistral-4b-v3",
        ):
            self.assertIn(expected_ext, all_models)

    def test_stream_chat_sse_and_chunks(self):
        provider = tzero_v3.NvidiaProvider()
        sse_lines = [
            b'data: {"choices":[{"delta":{"content":"Hello "}}]}',
            b'data: {"choices":[{"delta":{"content":"Nemotron!"}}]}',
            b"data: [DONE]",
        ]
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.iter_lines.return_value = iter(sse_lines)

        chunks = []
        with patch("tzero.tzero_v3.requests.post", return_value=mock_resp) as mock_post:
            full = provider.stream_chat(
                api_key="test-placeholder-key",
                model="nemotron-nano",
                messages=[{"role": "user", "content": "ping"}],
                on_chunk=chunks.append,
            )
        self.assertEqual(full, "Hello Nemotron!")
        self.assertEqual(chunks, ["Hello ", "Nemotron!"])
        call_kw = mock_post.call_args.kwargs
        self.assertTrue(call_kw["stream"])
        self.assertTrue(call_kw["json"]["stream"])
        self.assertEqual(call_kw["json"]["model"], "nvidia/nvidia-nemotron-nano-9b-v2")

    def test_embed_and_rerank(self):
        provider = tzero_v3.NvidiaProvider()
        mock_embed_resp = MagicMock(status_code=200)
        mock_embed_resp.json.return_value = {"data": [{"embedding": [0.1, 0.2], "index": 0}]}
        mock_rerank_resp = MagicMock(status_code=200)
        mock_rerank_resp.json.return_value = {"rankings": [{"index": 1, "logit": 4.2}]}

        with patch("tzero.tzero_v3.requests.post", side_effect=[mock_embed_resp, mock_rerank_resp]) as mock_post:
            emb = provider.embed("test-placeholder-key", ["hello world"])
            rr = provider.rerank("test-placeholder-key", "auth flow", ["a", "b"], top_n=1)

        self.assertEqual(emb["data"][0]["embedding"], [0.1, 0.2])
        self.assertEqual(rr["rankings"][0]["index"], 1)
        self.assertTrue(mock_post.call_args_list[0].args[0].endswith("/embeddings"))
        self.assertIn("/reranking", mock_post.call_args_list[1].args[0])


class TestSarifAuditAndCliSubcommands(unittest.TestCase):
    def test_run_audit_cli_sarif_merges_ast_zeroleak_and_boundaries(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            os.makedirs(os.path.join(tmpdir, "presentation"), exist_ok=True)
            os.makedirs(os.path.join(tmpdir, "persistence"), exist_ok=True)
            rules = {
                "layers": {
                    "presentation": ["presentation/*"],
                    "persistence": ["persistence/*"],
                },
                "forbidden_imports": [
                    {
                        "from_layer": "presentation",
                        "cannot_import": ["persistence"],
                        "reason": "Presentation must not import persistence directly",
                    }
                ],
            }
            with open(os.path.join(tmpdir, "tzero.rules.json"), "w", encoding="utf-8") as rf:
                json.dump(rules, rf)
            with open(os.path.join(tmpdir, "persistence", "db.py"), "w", encoding="utf-8") as df:
                df.write("def connect():\n    return True\n")

            fake_token = "nvapi-" + ("A" * 36)
            assign_lhs = "API_" + "KEY"
            with open(os.path.join(tmpdir, "presentation", "ui.py"), "w", encoding="utf-8") as uf:
                uf.write(
                    "import persistence.db\n"
                    + assign_lhs
                    + ' = "'
                    + fake_token
                    + '"\n'
                    "def render():\n"
                    "    global state\n"
                    "    return persistence.db.connect()\n"
                )

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                tzero_v3.run_audit_cli(tmpdir, output_format="sarif")

            sarif = json.loads(buf.getvalue())
            self.assertEqual(sarif["version"], "2.1.0")
            results = sarif["runs"][0]["results"]
            rule_ids = {r["ruleId"] for r in results}
            self.assertIn("NoDocstring", rule_ids)
            self.assertIn("ARCH-BOUNDARY", rule_ids)
            self.assertTrue(
                any(rid.startswith(("ZERO-LEAK", "SEC-")) for rid in rule_ids),
                f"Missing ZERO-LEAK/SEC- in {rule_ids}",
            )
            self.assertNotIn(fake_token, buf.getvalue())

            # Single-file audit should audit 1 file (not 0)
            single_json_buf = io.StringIO()
            with contextlib.redirect_stdout(single_json_buf):
                tzero_v3.run_audit_cli(os.path.join(tmpdir, "persistence", "db.py"), output_format="json")
            single_rep = json.loads(single_json_buf.getvalue())
            self.assertEqual(single_rep["audited_files"], 1)

    def test_cost_cli_supports_json_shorthand_flag(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with open(os.path.join(tmpdir, "sample.py"), "w", encoding="utf-8") as sf:
                sf.write("def hello():\n    return 'world'\n")
            buf = io.StringIO()
            with patch.object(sys, "argv", ["tzero", "--cost", tmpdir, "--json"]), contextlib.redirect_stdout(buf):
                with self.assertRaises(SystemExit) as cm:
                    tzero_v3.main()
            self.assertEqual(cm.exception.code, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["total_files"], 1)
            self.assertIn("comparisons", payload)

    def test_run_license_cli_fallback_and_mocked_module(self):
        buf = io.StringIO()
        with patch.dict(sys.modules, {"tzero.tzero_license": None}), contextlib.redirect_stdout(buf):
            rc = tzero_v3.run_license_cli(["status", "--json"])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertTrue(parsed["valid"])
        self.assertEqual(parsed["tier"], "community")

        fake_mod = types.ModuleType("tzero.tzero_license")
        fake_mod.verify_license = lambda license_input=None, **kw: {
            "valid": True,
            "tier": "enterprise",
            "org": "Acme Corp",
            "seats": 50,
            "expires_at": "2099-01-01T00:00:00Z",
            "features": ["sarif", "envcloak"],
            "enforce_policy": {"require_cloaked_env": True},
            "reason": "Verified",
        }
        fake_mod.format_license_report = lambda st: f"Enterprise: {st['org']}"
        buf2 = io.StringIO()
        with patch.dict(sys.modules, {"tzero.tzero_license": fake_mod}), contextlib.redirect_stdout(buf2):
            rc2 = tzero_v3.run_license_cli(["verify", "--key", "TZERO1.a.b"])
        self.assertEqual(rc2, 0)
        self.assertIn("Enterprise: Acme Corp", buf2.getvalue())

    def test_run_telemetry_cli_and_proxy_forwarding(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "telemetry.db")
            with patch.dict(os.environ, {"TZERO_TELEMETRY_DB": db_path}):
                record_event("tzero_v3", 1000, 100, workspace_dir=tmpdir)
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = tzero_v3.run_telemetry_cli([tmpdir, "--json"])
                self.assertEqual(rc, 0)
                data = json.loads(buf.getvalue())
                self.assertEqual(data["runs"], 1)
                self.assertEqual(data["saved_tokens"], 900)

        fake_server = MagicMock()
        def _fake_proxy(host="127.0.0.1", port=7350, max_concurrent=16, upstream=None, workspace_dir="."):
            return fake_server

        with patch("tzero.tzero_proxy.start_context_proxy", side_effect=_fake_proxy) as mock_start:
            srv = tzero_v3.run_proxy_cli(
                ["--host", "127.0.0.1", "--port", "7359", "--upstream", "https://integrate.api.nvidia.com/v1", "--dir", "."],
                block=False,
            )
        self.assertIs(srv, fake_server)
        self.assertEqual(mock_start.call_args.kwargs["upstream"], "https://integrate.api.nvidia.com/v1")
        self.assertEqual(mock_start.call_args.kwargs["port"], 7359)

    def test_duplicity_finder_rust_bridge_wiring(self):
        finder = tzero_v3.WorkspaceDuplicityFinder({"a.py": "line\n" * 8, "b.py": "line\n" * 8})
        mock_res = {
            "blocks": [
                {
                    "file_a": "a.py",
                    "start_line_a": 1,
                    "file_b": "b.py",
                    "start_line_b": 1,
                    "line_count": 6,
                    "snippet": "line\nline",
                }
            ]
        }
        with patch("tzero.tzero_rust_bridge.is_native_available", return_value=True), patch(
            "tzero.tzero_rust_bridge.find_code_duplicity", return_value=mock_res
        ):
            dups = finder.find_duplicates(min_lines=6)
        self.assertEqual(len(dups), 1)
        self.assertEqual(dups[0]["file1"], "a.py")
        self.assertEqual(dups[0]["file2"], "b.py")


class TestPackerAndMcpTelemetryAndWorkflows(unittest.TestCase):
    def setUp(self):
        self.server = tzero_mcp.create_mcp_server()

    def _run(self, coro):
        return asyncio.run(coro)

    def test_mcp_tool_counts_preserved(self):
        for mode, expected in (("canonical", 22), ("all", 58)):
            with patch.dict(os.environ, {"TZERO_MCP_TOOL_MODE": mode}):
                tools = self._run(tzero_mcp.create_mcp_server().list_tools())
                self.assertEqual(len(tools), expected)

    def test_packer_and_mcp_telemetry_recording(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "tel.db")
            src_file = os.path.join(tmpdir, "sample.py")
            with open(src_file, "w", encoding="utf-8") as sf:
                sf.write(
                    "def compute(x: int) -> int:\n"
                    "    total = 0\n"
                    "    for i in range(x):\n"
                    "        total += i\n"
                    "    return total\n"
                )

            with patch.dict(os.environ, {"TZERO_TELEMETRY_DB": db_path}):
                TokenBudgetPacker.pack(workspace_dir=tmpdir, budget_tokens=4000)
                self._run(
                    self.server.call_tool(
                        "prune_code_snippet",
                        {"code": "def foo(a: int) -> int:\n    x = a + 1\n    return x\n", "file_name_or_lang": "a.py"},
                    )
                )
                self._run(
                    self.server.call_tool(
                        "build_project_context",
                        {"project_root": tmpdir, "context_type": "tree"},
                    )
                )
                self._run(
                    self.server.call_tool(
                        "build_project_context",
                        {"project_root": tmpdir, "context_type": "skeleton", "focus_file": "sample.py"},
                    )
                )
                summary = get_summary(workspace_dir=tmpdir)
                cmds = {item["command"] for item in summary["by_command"]}
                self.assertIn("packer", cmds)
                self.assertIn("prune_code_snippet", cmds)
                self.assertIn("get_project_context_tree", cmds)
                self.assertIn("get_smart_skeleton_context", cmds)

    def test_mcp_workflow_license_nim_route_and_search_tools(self):
        with patch.dict(sys.modules, {"tzero.tzero_license": None}):
            res_lic = self._run(
                self.server.call_tool(
                    "execute_codebase_workflow",
                    {"action": "license", "target": ".", "options": {"format": "json"}},
                )
            )
        lic_data = json.loads(res_lic.content[0].text)
        self.assertTrue(lic_data["valid"])
        self.assertEqual(lic_data["tier"], "community")

        res_route = self._run(
            self.server.call_tool(
                "execute_codebase_workflow",
                {
                    "action": "nim_route",
                    "target": ".",
                    "options": {
                        "model": "nvidia/llama-3.3-nemotron-super-49b-v1",
                        "hardware_override": {"vram_total_mb": 48000, "vram_used_mb": 4000},
                    },
                },
            )
        )
        route_data = json.loads(res_route.content[0].text)
        self.assertEqual(route_data["target"], "local_nim")
        self.assertGreaterEqual(route_data["free_vram_mb"], 40000)

        for q in ("license", "telemetry", "env_inspect", "nim_route", "hypervisor"):
            res_search = self._run(self.server.call_tool("search_tools", {"query": q, "limit": 5}))
            payload = json.loads(res_search.content[0].text)
            names = [t["name"] for t in payload["tools"]]
            self.assertIn("execute_codebase_workflow", names, f"Expected workflow hint for query={q}")

        res_unknown = self._run(
            self.server.call_tool("execute_codebase_workflow", {"action": "definitely_invalid_xyz"})
        )
        err_txt = res_unknown.content[0].text
        for expected_action in ("license", "nim_route", "hypervisor_route", "env_inspect", "telemetry", "agency"):
            self.assertIn(expected_action, err_txt)


class TestDashboardTelemetryAndEnvCloak(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = start_dashboard_server(port=0, open_browser=False)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_dashboard_telemetry_env_inspect_and_xss_safe_ui(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "dash_tel.db")
            with patch.dict(os.environ, {"TZERO_TELEMETRY_DB": db_path}):
                record_event("prune_code_snippet", 2000, 200, workspace_dir=tmpdir)
                with self.opener.open(f"http://127.0.0.1:{self.port}/api/telemetry") as resp:
                    self.assertEqual(resp.status, 200)
                    tel_data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(tel_data["success"])
                self.assertEqual(tel_data["runs"], 1)
                self.assertEqual(tel_data["saved_tokens"], 1800)

        with self.opener.open(f"http://127.0.0.1:{self.port}/api/env/inspect") as resp:
            self.assertEqual(resp.status, 200)
            env_data = json.loads(resp.read().decode("utf-8"))
        self.assertTrue(env_data["success"])
        self.assertIn("policy", env_data)

        with self.opener.open(f"http://127.0.0.1:{self.port}/") as resp:
            html = resp.read().decode("utf-8")
        for marker in (
            "/api/telemetry",
            "/api/env/inspect",
            "/api/cost/cockpit",
            "escapeHtml",
            "loadLiveROIAndTelemetry",
            "inspectEnvCloak",
            "tab-envcloak",
            "tab-telemetry",
        ):
            self.assertIn(marker, html)


class TestReviewerFeedbackFixes(unittest.TestCase):
    def test_mcp_slim_mode_registers_5_tools_and_omits_viral_footer(self):
        with patch.dict(os.environ, {"TZERO_MCP_TOOL_MODE": "slim"}, clear=False):
            os.environ.pop("TZERO_PROMO_FOOTER", None)
            srv = tzero_mcp.create_mcp_server()
            tools = asyncio.run(srv.list_tools())
            names = [t.name for t in tools]
            self.assertEqual(len(names), 5, f"Expected 5 slim tools, got: {names}")
            for expected in (
                "build_project_context",
                "analyze_change_impact",
                "verify_security_guard",
                "generate_architectural_passport",
                "execute_codebase_workflow",
            ):
                self.assertIn(expected, names)
            with tempfile.TemporaryDirectory() as tmpdir:
                Path(tmpdir, "sample.py").write_text("def hello():\n    return 1\n", encoding="utf-8")
                res = asyncio.run(
                    srv.call_tool("build_project_context", {"project_root": tmpdir, "context_type": "tree"})
                )
                txt = res.content[0].text
                self.assertNotIn("Leave a ⭐ on GitHub", txt)

    def test_growth_stats_do_not_clamp_real_lower_counts(self):
        from tzero import tzero_growth

        with tempfile.TemporaryDirectory() as tmpdir:
            cache_file = Path(tmpdir) / "stats.json"
            cache_file.write_text(
                json.dumps({"stars": 42, "downloads": 1200, "updated_at": 9999999999.0}),
                encoding="utf-8",
            )
            with patch("tzero.tzero_growth._community_cache_path", return_value=cache_file):
                cached = tzero_growth.get_cached_community_stats()
                self.assertEqual(cached["stars"], 42)
                self.assertEqual(cached["downloads"], 1200)
                live = tzero_growth.get_live_community_stats()
                self.assertEqual(live["stars"], 42)
                self.assertEqual(live["downloads"], 1200)

    def test_run_init_without_flags_does_not_modify_configs(self):
        import addmcp

        with patch("addmcp.install_targets") as mock_install:
            code = addmcp.run_init([])
        self.assertEqual(code, 0)
        mock_install.assert_not_called()


if __name__ == "__main__":
    unittest.main()
