# -*- coding: utf-8 -*-
"""Schema <-> prose consistency tests for canonical MCP tool definitions."""

import asyncio
import os
import unittest

from tzero import tzero_mcp


class TestMcpToolDefinitions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._old = os.environ.get("TZERO_MCP_TOOL_MODE")
        os.environ["TZERO_MCP_TOOL_MODE"] = "canonical"
        cls.server = tzero_mcp.create_mcp_server()
        cls.tools = {t.name: t for t in asyncio.run(cls.server.list_tools())}

    @classmethod
    def tearDownClass(cls):
        if cls._old is not None:
            os.environ["TZERO_MCP_TOOL_MODE"] = cls._old
        else:
            os.environ.pop("TZERO_MCP_TOOL_MODE", None)

    def _schema(self, name):
        return self.tools[name].input_schema

    def test_no_old_template_sections_or_marketing_claims(self):
        forbidden = (
            "Mutability:", "Idempotency:", "Privacy & Network:", "Auth & Rate Limits:",
            "Return Structure:", "80-95%", "sub-8ms", "10,000+", "100% offline", "-95%",
        )
        for name, tool in self.tools.items():
            desc = tool.description or ""
            for phrase in forbidden:
                self.assertNotIn(phrase, desc, f"{name} still contains {phrase!r}")

    def test_single_structured_sections_in_every_description(self):
        for name, tool in self.tools.items():
            desc = tool.description or ""
            self.assertEqual(desc.count("Parameters:"), 1, name)
            self.assertEqual(desc.count("Behavior:"), 1, name)
            self.assertEqual(desc.count("Returns:"), 1, name)
            self.assertEqual(desc.count("When to use:"), 1, name)
            self.assertEqual(desc.count("When NOT to use:"), 1, name)

    def test_diagnose_and_heal_system_defaults_and_annotations(self):
        props = self._schema("diagnose_and_heal_system")["properties"]
        self.assertIs(props["dry_run"]["default"], True)
        self.assertIs(props["auto_repair"]["default"], True)
        ann = self.tools["diagnose_and_heal_system"].annotations
        self.assertIs(ann.idempotent_hint, False)
        self.assertIs(ann.read_only_hint, False)
        desc = self.tools["diagnose_and_heal_system"].description
        self.assertIn("`dry_run` defaults to True", desc)
        self.assertNotIn("Idempotency", desc)
        self.assertIn("TZERO_MCP_ALLOW_WRITES", desc)

    def test_prove_zero_hallucination_export_default_false(self):
        props = self._schema("prove_zero_hallucination")["properties"]
        self.assertIs(props["export_docs"]["default"], False)
        desc = self.tools["prove_zero_hallucination"].description
        self.assertIn("`export_docs` defaults to False", desc)

    def test_manage_memory_store_operation_enum_matches_description(self):
        prop = self._schema("manage_memory_store")["properties"]["operation"]
        self.assertIn("decompress", prop["enum"])
        self.assertIn("decompress", prop["description"])
        desc = self.tools["manage_memory_store"].description
        self.assertIn("decompress", desc)
        self.assertIn("`operation` accepts", desc)

    def test_query_memory_store_mode_enum_and_fallback(self):
        prop = self._schema("query_memory_store")["properties"]["query_mode"]
        self.assertEqual(prop["enum"], ["semantic", "causal_chain", "minhash"])
        desc = self.tools["query_memory_store"].description
        self.assertIn("falls back to 'semantic'", desc)

    def test_orchestrate_agent_swarm_modes_match_enum(self):
        prop = self._schema("orchestrate_agent_swarm")["properties"]["orchestration_mode"]
        self.assertEqual(
            prop["enum"],
            ["goal_execute", "swarm_consensus", "self_healing", "dynamic_subagents"],
        )
        desc = self.tools["orchestrate_agent_swarm"].description
        for mode in prop["enum"]:
            self.assertIn(mode, desc)

    def test_execute_codebase_workflow_action_enum_and_prose_examples(self):
        prop = self._schema("execute_codebase_workflow")["properties"]["action"]
        enum = set(prop["enum"])
        for canonical in (
            "auto", "context", "audit", "security", "blueprint", "prune", "search",
            "rules", "memory", "heal", "swarm", "agency", "hypervisor", "env_inspect",
        ):
            self.assertIn(canonical, enum)
        desc = self.tools["execute_codebase_workflow"].description
        self.assertIn("schema enum", desc)
        for example in ("auto", "blueprint", "merge_heal", "generate_architecture_tests", "commit_mutation"):
            self.assertIn(example, desc)
        self.assertLess(len(desc), 2000)
        ann = self.tools["execute_codebase_workflow"].annotations
        self.assertIs(ann.open_world_hint, True)
        self.assertIn("network", desc.lower())
        self.assertNotIn("100% offline", desc.lower())

    def test_estimate_token_cost_writes_when_exporting_agent_rules(self):
        ann = self.tools["estimate_token_cost"].annotations
        self.assertIs(ann.read_only_hint, False)
        desc = self.tools["estimate_token_cost"].description
        self.assertIn("`export_agent_rules`", desc)
        self.assertIn("writes files", desc)

    def test_mode_parameters_expose_schema_enums(self):
        expected = {
            ("build_project_context", "context_type"): ["tree", "repo_map", "skeleton", "zero_waste_prompt", "incremental_diff"],
            ("build_project_context", "reduction_mode"): ["ultra", "balanced", "none"],
            ("prune_code_snippet", "reduction_mode"): ["ultra", "balanced", "micro_patch"],
            ("manage_architecture_rules", "action"): ["query", "update", "delete", "reset"],
            ("analyze_code_dependencies", "analysis_type"): ["dependencies", "call_chain", "pagerank", "dead_code"],
            ("audit_code_quality", "check_type"): ["all", "smells", "duplicity", "hallucinations", "debt"],
            ("verify_security_guard", "action"): ["scan"],
            ("transpile_model_bridge", "target_lang"): ["ts", "rust", "go", "all"],
            ("search_tools", "category"): ["all", "context", "security", "ast", "memory", "swarm", "design"],
        }
        for (tool, param), enum in expected.items():
            self.assertEqual(self._schema(tool)["properties"][param]["enum"], enum, f"{tool}.{param}")

    def test_estimate_token_cost_prefers_explicit_token_count(self):
        res = asyncio.run(self.server.call_tool(
            "estimate_token_cost",
            {"tokens": 1234, "text": "this text should be ignored"},
        ))
        text = res[0].text if isinstance(res, list) else res.content[0].text
        self.assertIn("1,234 tokens", text)
        self.assertIn("Provided token count", text)


if __name__ == "__main__":
    unittest.main()
