# -*- coding: utf-8 -*-
"""Comprehensive verification tests for TZeroSwarmHypervisor (Rust & Python hybrid)."""

import asyncio
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
from urllib.request import Request, urlopen

from tzero.tzero_hypervisor import (
    HallucinationFirewall,
    HardwareLoadScheduler,
    ModelProfile,
    SemanticGravityTracker,
    SymbolBloomFilter,
    TZeroSwarmHypervisor,
    TimeTravelAstStore,
)
from tzero.tzero_jarvis.swarm import SwarmCoordinator

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent


class TestSwarmHypervisorPillars(unittest.TestCase):
    def test_elastic_compression_and_token_budget_auction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            heavy_code = (
                "def compute_pipeline(items: list) -> int:\n"
                "    total = 0\n"
                + "".join(f"    step_{i} = total + {i}\n" for i in range(45))
                + "    return total\n"
            )
            (root / "pipeline.py").write_text(heavy_code, encoding="utf-8")

            hv = TZeroSwarmHypervisor(str(root))
            claude_rep = hv.auction_context_for_model(
                model_name="claude-200k",
                nodes=[{"node_id": "pipeline", "path": "pipeline.py", "source": heavy_code, "centrality": 0.95}],
                hardware_override={"vram_used_pct": 25.0, "vram_total_mb": 12288, "nvme_queue_depth": 1},
            )
            qwen_rep = hv.auction_context_for_model(
                model_name="qwen-8k",
                nodes=[{"node_id": "pipeline", "path": "pipeline.py", "source": heavy_code, "centrality": 0.95}],
                hardware_override={"vram_used_pct": 25.0, "vram_total_mb": 12288, "nvme_queue_depth": 1},
            )

            self.assertEqual(claude_rep["model_profile"]["preferred_tier"], "full_body")
            self.assertEqual(qwen_rep["model_profile"]["preferred_tier"], "signature_only")
            self.assertEqual(claude_rep["allocations"][0]["tier_used"], "full_body")
            self.assertEqual(qwen_rep["allocations"][0]["tier_used"], "signature_only")
            self.assertLess(
                qwen_rep["allocations"][0]["allocated_tokens"],
                claude_rep["allocations"][0]["allocated_tokens"],
            )

    def test_semantic_gravity_hotspot_and_super_package(self):
        tracker = SemanticGravityTracker(window_secs=600.0, hotspot_threshold=5)
        tracker.register_node("verify_jwt_session", neighbors=["decode_claims", "load_jwks"], byte_size=1200)
        tracker.register_node("decode_claims", byte_size=700)
        tracker.register_node("load_jwks", byte_size=500)

        t0 = 1_700_000_000.0
        for idx in range(4):
            pkg = tracker.record_query("verify_jwt_session", f"agent-{idx}", timestamp_secs=t0 + idx)
            self.assertFalse(pkg["is_hot_spot"])
            self.assertEqual(pkg["included_nodes"], ["verify_jwt_session"])

        pkg5 = tracker.record_query("verify_jwt_session", "agent-4", timestamp_secs=t0 + 120.0)
        self.assertTrue(pkg5["is_hot_spot"])
        self.assertEqual(pkg5["distinct_agents"], 5)
        self.assertEqual(pkg5["included_nodes"], ["verify_jwt_session", "decode_claims", "load_jwks"])
        self.assertEqual(pkg5["merged_bytes"], 2400)
        self.assertGreater(tracker.gravity_boost("verify_jwt_session"), 2.0)

        # Sliding window evicts stale queries > 600s old
        pkg_expired = tracker.record_query("verify_jwt_session", "agent-fresh", timestamp_secs=t0 + 1000.0)
        self.assertEqual(pkg_expired["distinct_agents"], 1)

    def test_hallucination_firewall_blocks_fake_and_allows_real_insight(self):
        fw = HallucinationFirewall(["verify_jwt_session", "verify_user_session", "revoke_access_token"])

        blocked = fw.inject_cross_model_insight(
            agent_id="agent-a",
            insight_text="Handler invokes validate_user_token() without checking expiry.",
            referenced_symbols=["validate_user_token"],
            target_file="auth.py",
        )
        self.assertFalse(blocked["accepted"])
        self.assertTrue(blocked["quarantined"])
        self.assertFalse(blocked["propagated_to_pool"])
        self.assertEqual(blocked["pool_size"], 0)
        self.assertTrue(blocked["mismatches"])
        self.assertIsNotNone(blocked["mismatches"][0]["closest_real_match"])
        self.assertIn("closest real match", blocked["mismatches"][0]["correction_message"])

        accepted = fw.inject_cross_model_insight(
            agent_id="agent-b",
            insight_text="Verified verify_jwt_session() enforces JWT expiry claim.",
            referenced_symbols=["verify_jwt_session"],
            target_file="auth.py",
        )
        self.assertTrue(accepted["accepted"])
        self.assertFalse(accepted["quarantined"])
        self.assertTrue(accepted["propagated_to_pool"])
        self.assertEqual(accepted["pool_size"], 1)

    def test_time_travel_cow_branches_commit_rollback_and_conflict(self):
        store = TimeTravelAstStore({"auth.py": "def check(): return False\n"})
        store.create_branch("branch-a", "agent-a")
        store.create_branch("branch-b", "agent-b")

        store.mutate_plan("branch-a", "auth.py", "def check(): return True\n", "Fixed check")
        store.mutate_plan("branch-b", "auth.py", "def check(): raise RuntimeError()\n", "Failing trial")

        self.assertIn("return True", store.inspect_branch_view("branch-a", "auth.py"))
        self.assertIn("RuntimeError", store.inspect_branch_view("branch-b", "auth.py"))

        diff = store.diff_branch("branch-a")
        self.assertTrue(diff["files"][0]["syntax_valid"])

        commit_a = store.commit_mutation("branch-a")
        self.assertTrue(commit_a["committed"])
        self.assertEqual(commit_a["new_revision"], 1)

        # Sibling branch created at rev 0 touching same file hits deterministic conflict guard
        stale_commit = store.commit_mutation("branch-b")
        self.assertFalse(stale_commit["committed"])
        self.assertEqual(stale_commit["conflict_modules"], ["auth.py"])

        # Zero-I/O rollback drops deltas cleanly
        rb = store.rollback_branch("branch-b")
        self.assertTrue(rb["rolled_back"])
        self.assertEqual(rb["io_bytes_written"], 0)
        self.assertEqual(rb["dropped_deltas"], 1)

    def test_hardware_scheduler_adapts_to_vram_and_nvme_saturation(self):
        hot_gpu = {
            "gpu_name": "RTX 3060 12GB",
            "vram_total_mb": 12288,
            "vram_used_pct": 92.5,
            "nvme_queue_depth": 22,
            "ram_used_pct": 72.0,
            "active_local_jobs": 4,
        }
        heavy = HardwareLoadScheduler.evaluate_dispatch("heavy_ast", 64_000, telemetry_override=hot_gpu)
        self.assertEqual(heavy["route"], "cloud")
        self.assertEqual(heavy["vram_pressure"], "critical")
        self.assertEqual(heavy["io_pressure"], "saturated")

        light = HardwareLoadScheduler.evaluate_dispatch("light_verify", 8_192, telemetry_override=hot_gpu)
        self.assertEqual(light["route"], "local")
        self.assertEqual(light["recommended_tier"], "signature_only")
        self.assertLessEqual(light["max_token_budget"], 4_096)

        cool_gpu = {
            "gpu_name": "RTX 4060 8GB",
            "vram_total_mb": 8192,
            "vram_used_pct": 21.0,
            "nvme_queue_depth": 2,
            "ram_used_pct": 40.0,
            "active_local_jobs": 1,
        }
        cool = HardwareLoadScheduler.evaluate_dispatch("heavy_ast", 32_000, telemetry_override=cool_gpu)
        self.assertEqual(cool["route"], "local")
        self.assertEqual(cool["recommended_tier"], "full_body")

        live_tel = HardwareLoadScheduler.sample_telemetry()
        self.assertGreater(live_tel["ram_used_pct"], 0.0)
        self.assertLessEqual(live_tel["ram_used_pct"], 100.0)
        self.assertIn(live_tel["source"], ("nvidia-smi", "host-telemetry"))


class TestSwarmHypervisorIntegrations(unittest.TestCase):
    def test_swarm_coordinator_and_cli_mcp_dashboard_and_rust_parity(self):
        coord = SwarmCoordinator()
        fw = coord.inject_cross_model_insight(
            "agent-x",
            "Checking nonexistent_ghost_fn()",
            referenced_symbols=["nonexistent_ghost_fn"],
            project_dir=str(ROOT_DIR / "scripts"),
        )
        self.assertFalse(fw["accepted"])
        self.assertTrue(fw["quarantined"])

        sched = coord.schedule_for_hardware(
            "heavy_ast",
            32_000,
            hardware_override={"vram_used_pct": 91.0, "vram_total_mb": 8192, "nvme_queue_depth": 18},
        )
        self.assertEqual(sched["route"], "cloud")

        # CLI fast-path test
        from tests._pro_test_helper import with_test_pro_env
        cli = subprocess.run(
            [sys.executable, "tzero.py", "hypervisor", "hardware", "--vram-pct", "93", "--json"],
            cwd=ROOT_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=with_test_pro_env(),
        )
        self.assertEqual(cli.returncode, 0, cli.stderr)
        cli_data = json.loads(cli.stdout)
        self.assertEqual(cli_data["route"], "cloud")

        # MCP workflow routing test (preserving 58 tool count)
        from tzero import tzero_mcp
        with mock.patch.dict(os.environ, {"TZERO_MCP_TOOL_MODE": "all"}):
            server = tzero_mcp.create_mcp_server()
            tools = asyncio.run(server.list_tools())
            self.assertEqual(len(tools), 58)
            mcp_res = asyncio.run(server.call_tool(
                "execute_codebase_workflow",
                {
                    "action": "hardware_schedule",
                    "target": str(ROOT_DIR),
                    "options": json.dumps({
                        "task_weight": "heavy_ast",
                        "hardware_override": {"vram_used_pct": 94.0, "vram_total_mb": 12288, "nvme_queue_depth": 20},
                    }),
                },
            ))
            mcp_txt = mcp_res[0].text if isinstance(mcp_res, list) else mcp_res.content[0].text
            self.assertEqual(json.loads(mcp_txt)["route"], "cloud")

        # Dashboard API endpoint test
        from tzero.tzero_dashboard import start_dashboard_server
        server_http = start_dashboard_server(port=0, open_browser=False)
        t = threading.Thread(target=server_http.serve_forever, daemon=True)
        t.start()
        port = server_http.server_address[1]
        old_np = os.environ.get("NO_PROXY")
        os.environ["NO_PROXY"] = "127.0.0.1,localhost"
        try:
            req = Request(
                f"http://127.0.0.1:{port}/api/hypervisor/schedule",
                data=json.dumps({"task_weight": "heavy_ast", "vram_used_pct": 91}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urlopen(req, timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                body = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(body["success"])
                self.assertEqual(body["route"], "cloud")
        finally:
            if old_np is None:
                os.environ.pop("NO_PROXY", None)
            else:
                os.environ["NO_PROXY"] = old_np
            server_http.shutdown()
            server_http.server_close()

        # Verify Rust crate parity files exist and expose PyO3 symbols
        rust_src = ROOT_DIR / "crates" / "tzero_core" / "src"
        for mod_name in (
            "semantic_gravity.rs",
            "hallucination_firewall.rs",
            "time_travel_ast.rs",
            "hardware_scheduler.rs",
        ):
            self.assertTrue((rust_src / mod_name).is_file(), f"Missing Rust module {mod_name}")
        py_bind = (rust_src / "python_bindings.rs").read_text(encoding="utf-8")
        for sym in (
            "auction_token_budget",
            "inject_cross_model_insight",
            "simulate_cow_branch",
            "evaluate_hardware_dispatch",
        ):
            self.assertIn(sym, py_bind)

        from tzero.tzero_rust_bridge import get_bridge
        bridge = get_bridge()
        for attr in (
            "auction_token_budget",
            "inject_cross_model_insight",
            "simulate_cow_branch",
            "evaluate_hardware_dispatch",
            "check_bloom_symbol",
            "three_way_merge_cow",
        ):
            self.assertTrue(callable(getattr(bridge, attr)), f"Missing Rust bridge wrapper {attr}")

    def test_hypervisor_pro_bloom_arity_rewind_three_way_merge_timeline_and_diff(self):
        # 1. Bloom Filter: zero false negatives across 100 indexed symbols
        syms = [f"fn_worker_{i}" for i in range(100)]
        bf = SymbolBloomFilter(syms)
        for s in syms:
            self.assertTrue(bf.might_contain(s))

        # 2. Hallucination Firewall parameter arity verification
        fw = HallucinationFirewall(["verify_jwt_session"])
        fw.register_arity("verify_jwt_session", 1, 2)
        bad_arity = fw.inject_cross_model_insight(
            "agent-arity",
            "Call verify_jwt_session(tok, secret, extra_bad)",
            referenced_symbols=["verify_jwt_session"],
        )
        self.assertFalse(bad_arity["accepted"])
        self.assertTrue(bad_arity["quarantined"])
        self.assertIn("arity mismatch", bad_arity["mismatches"][0]["correction_message"].lower())

        ok_arity = fw.inject_cross_model_insight(
            "agent-arity",
            "Call verify_jwt_session(tok, True)",
            referenced_symbols=["verify_jwt_session"],
        )
        self.assertTrue(ok_arity["accepted"])

        # 3. CoW rewind_steps + 3-way disjoint merge + conflict detection
        store = TimeTravelAstStore({"svc.py": "def a():\n    return 1\n\ndef b():\n    return 2\n"})
        store.create_branch("b-left", "agent-a")
        store.create_branch("b-right", "agent-b")
        store.mutate_plan("b-left", "svc.py", "def a():\n    return 10\n\ndef b():\n    return 2\n", "Step 1")
        store.mutate_plan("b-left", "svc.py", "def a():\n    return 999\n\ndef b():\n    return 2\n", "Step 2 bad")
        rw = store.rewind_steps("b-left", steps_back=1)
        self.assertEqual(rw["remaining_files"], 1)
        self.assertIn("return 10", store.inspect_branch_view("b-left", "svc.py"))

        store.mutate_plan("b-right", "svc.py", "def a():\n    return 1\n\ndef b():\n    return 20\n", "Disjoint right")
        merged = store.three_way_merge_branches("b-left", "b-right", merged_branch_id="b-merged")
        self.assertTrue(merged["committed"])
        merged_src = store.inspect_branch_view("b-merged", "svc.py")
        self.assertIn("return 10", merged_src)
        self.assertIn("return 20", merged_src)

        store.create_branch("b-conflict", "agent-c")
        store.mutate_plan("b-conflict", "svc.py", "def a():\n    return 77\n\ndef b():\n    return 2\n", "Same line")
        conflict = store.three_way_merge_branches("b-left", "b-conflict", merged_branch_id="b-fail")
        self.assertFalse(conflict["committed"])
        self.assertEqual(conflict["conflict_modules"], ["svc.py"])

        # 4. Semantic gravity prediction + Hypervisor timeline + diff + Hardware health_score
        tracker = SemanticGravityTracker()
        tracker.register_node("auth.py", neighbors=["tokens.py", "jwks.py"])
        tracker.record_query("auth.py", "agent-1", timestamp_secs=100.0)
        tracker.record_query("tokens.py", "agent-1", timestamp_secs=101.0)
        preds = tracker.predict_next_nodes("auth.py", top_k=3)
        self.assertEqual(preds[0]["node_id"], "tokens.py")

        sched = HardwareLoadScheduler.evaluate_dispatch(
            "heavy_ast",
            64_000,
            telemetry_override={"vram_used_pct": 18.0, "vram_total_mb": 12288, "nvme_queue_depth": 1},
        )
        self.assertGreaterEqual(sched["health_score"], 80)
        self.assertEqual(sched["recommended_workers"], 4)

        with tempfile.TemporaryDirectory() as tmp:
            (pathlib.Path(tmp) / "mod.py").write_text(
                "def ping(x: int) -> int:\n    return x + 1\n", encoding="utf-8"
            )
            hv = TZeroSwarmHypervisor(tmp)
            hv.auction_context_for_model("qwen-8k")
            bad_auto = hv.verify_insight("agent-z", "Call ping(1, 2, 3)", referenced_symbols=["ping"])
            self.assertFalse(bad_auto["accepted"])
            tl = hv.export_timeline()
            self.assertGreaterEqual(tl["event_count"], 2)
            diff = hv.diff_context_tokens("def f():\n    a = 1\n    b = 2\n    return a + b\n", "def f(): ...", "claude-200k")
            self.assertGreater(diff["reduction_pct"], 0.0)

        # 5. MCP agency_pr_review & hypervisor_timeline routing
        from tzero import tzero_mcp
        with mock.patch.dict(os.environ, {"TZERO_MCP_TOOL_MODE": "all"}):
            server = tzero_mcp.create_mcp_server()
            pr_res = asyncio.run(server.call_tool(
                "execute_codebase_workflow",
                {"action": "agency_pr_review", "target": str(ROOT_DIR / "scripts")},
            ))
            pr_txt = pr_res[0].text if isinstance(pr_res, list) else pr_res.content[0].text
            self.assertIn("T-Zero Agency PR Review", pr_txt)

            tl_res = asyncio.run(server.call_tool(
                "execute_codebase_workflow",
                {"action": "hypervisor_timeline", "target": str(ROOT_DIR / "scripts")},
            ))
            tl_txt = tl_res[0].text if isinstance(tl_res, list) else tl_res.content[0].text
            self.assertIn("event_count", tl_txt)


if __name__ == "__main__":
    unittest.main()
