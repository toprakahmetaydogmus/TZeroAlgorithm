# -*- coding: utf-8 -*-
"""Unit tests for SARIF 2.1.0 export, customer-repo LocalCIRunner, telemetry, and Rust bridge routing."""

import concurrent.futures
import json
import os
import pathlib
import tempfile
import unittest
from unittest.mock import MagicMock, patch

try:
    import yaml
except ImportError:
    yaml = None

from tzero.tzero_ci import LocalCIRunner
from tzero.tzero_features import LocalSemanticCodeSearch, RepositoryPageRank
from tzero.tzero_security import ZeroLeakEngine
from tzero.tzero_telemetry import TelemetryLedger, get_summary, record_compression_event

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent


class TestSarifAndSecurityExport(unittest.TestCase):
    def test_zero_leak_to_sarif_and_scan_to_sarif_mask_secrets(self):
        raw_openai = "sk-" + "aB9xK2mP9qR3sTuVwXyZ1234567890"
        raw_aws = "AK" + "IA9988776655443322"

        with tempfile.TemporaryDirectory() as tmp:
            src_dir = os.path.join(tmp, "src")
            os.makedirs(src_dir, exist_ok=True)
            cfg = os.path.join(src_dir, "settings.py")
            with open(cfg, "w", encoding="utf-8") as fh:
                fh.write(
                    f'OPENAI_KEY = "{raw_openai}"\n'
                    f'AWS_ID = "{raw_aws}"\n'
                )

            sarif = ZeroLeakEngine.scan_to_sarif(tmp)
            self.assertEqual(sarif["version"], "2.1.0")
            self.assertIn("sarif-schema-2.1.0.json", sarif["$schema"])
            self.assertEqual(len(sarif["runs"]), 1)

            driver = sarif["runs"][0]["tool"]["driver"]
            self.assertTrue(len(driver["rules"]) >= 2)
            results = sarif["runs"][0]["results"]
            self.assertEqual(len(results), 2)

            serialized = json.dumps(sarif)
            self.assertNotIn(raw_openai, serialized)
            self.assertNotIn(raw_aws, serialized)
            for res in results:
                loc = res["locations"][0]["physicalLocation"]
                self.assertEqual(loc["artifactLocation"]["uri"], "src/settings.py")
                self.assertIn("[ZERO_LEAK_MASKED_", loc["region"]["snippet"]["text"])

            # Direct to_sarif from scan_text SecretFinding list
            findings = ZeroLeakEngine.scan_text(f'key = "{raw_openai}"')
            direct_sarif = ZeroLeakEngine.to_sarif(findings, base_dir=tmp)
            self.assertEqual(direct_sarif["version"], "2.1.0")
            self.assertNotIn(raw_openai, json.dumps(direct_sarif))
            self.assertEqual(len(direct_sarif["runs"][0]["results"]), 1)


class TestCustomerRepoLocalCI(unittest.TestCase):
    def test_customer_repo_passes_m8ven_and_runs_unittest_and_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Customer README without T-Zero M8ven badge
            with open(os.path.join(tmp, "README.md"), "w", encoding="utf-8") as fh:
                fh.write("# Customer Service\n")

            os.makedirs(os.path.join(tmp, "core"), exist_ok=True)
            os.makedirs(os.path.join(tmp, "ui"), exist_ok=True)
            os.makedirs(os.path.join(tmp, "tests"), exist_ok=True)

            with open(os.path.join(tmp, "core", "__init__.py"), "w", encoding="utf-8") as fh:
                fh.write("")
            with open(os.path.join(tmp, "core", "logic.py"), "w", encoding="utf-8") as fh:
                fh.write("def add(a, b):\n    return a + b\n")
            with open(os.path.join(tmp, "ui", "__init__.py"), "w", encoding="utf-8") as fh:
                fh.write("")
            with open(os.path.join(tmp, "ui", "view.py"), "w", encoding="utf-8") as fh:
                fh.write("def render():\n    return 'ok'\n")
            with open(os.path.join(tmp, "tests", "test_logic.py"), "w", encoding="utf-8") as fh:
                fh.write(
                    "import unittest\n"
                    "from core.logic import add\n"
                    "class TestAdd(unittest.TestCase):\n"
                    "    def test_add(self):\n"
                    "        self.assertEqual(add(2, 3), 5)\n"
                )
            with open(os.path.join(tmp, "tzero.rules.json"), "w", encoding="utf-8") as fh:
                json.dump(
                    {
                        "layers": {"core": ["core/*"], "ui": ["ui/*"]},
                        "forbidden_imports": [
                            {"from_layer": "core", "cannot_import": ["ui"], "reason": "Core must stay pure."}
                        ],
                    },
                    fh,
                )

            runner = LocalCIRunner(repo_dir=tmp, quick=True)
            self.assertFalse(runner._is_tzero_self_repo())

            m8 = runner.check_m8ven_compliance()
            self.assertTrue(m8.passed)
            self.assertIn("External repository", m8.output)

            sec = runner.check_zero_leak_security()
            self.assertTrue(sec.passed, sec.error)

            arch = runner.check_ast_and_boundaries()
            self.assertTrue(arch.passed, arch.error)

            tests_res = runner.check_unit_tests()
            self.assertTrue(tests_res.passed, tests_res.error)
            self.assertIn("Ran 1 test", tests_res.output)

            # Now introduce a secret leak and a boundary violation
            raw_stripe = "sk_live_" + "1234567890abcdef1234567890"
            with open(os.path.join(tmp, "core", "logic.py"), "w", encoding="utf-8") as fh:
                fh.write(
                    "from ui import view\n"
                    f'STRIPE = "{raw_stripe}"\n'
                    "def add(a, b):\n    return a + b\n"
                )

            sec_fail = runner.check_zero_leak_security()
            self.assertFalse(sec_fail.passed)
            self.assertNotIn(raw_stripe, sec_fail.error)

            arch_fail = runner.check_ast_and_boundaries()
            self.assertFalse(arch_fail.passed)
            self.assertIn("core", arch_fail.error)

            sarif_out = os.path.join(tmp, "out", "tzero.sarif")
            sarif = runner.export_sarif(output_path=sarif_out)
            self.assertTrue(os.path.isfile(sarif_out))
            self.assertEqual(sarif["version"], "2.1.0")
            rule_ids = {r["ruleId"] for r in sarif["runs"][0]["results"]}
            self.assertIn("SEC-STRIPE-001", rule_ids)
            self.assertIn("ARCH-BOUNDARY-001", rule_ids)
            self.assertNotIn(raw_stripe, json.dumps(sarif))

    def test_action_and_workflow_support_sarif(self):
        action_path = ROOT_DIR / "action.yml"
        wf_path = ROOT_DIR / ".github" / "workflows" / "tzero-audit-action.yml"
        action_text = action_path.read_text(encoding="utf-8")
        wf_text = wf_path.read_text(encoding="utf-8")

        self.assertIn("sarif-file", action_text)
        self.assertIn("github/codeql-action/upload-sarif@v3", action_text)
        self.assertIn("security-events: write", wf_text)
        self.assertIn("sarif-file:", wf_text)

        if yaml:
            action_data = yaml.safe_load(action_text)
            self.assertIn("sarif-file", action_data["inputs"])
            self.assertIn("sarif-file", action_data["outputs"])
            wf_data = yaml.safe_load(wf_text)
            self.assertEqual(wf_data["permissions"]["security-events"], "write")


class TestTelemetryEventRecording(unittest.TestCase):
    def test_record_compression_event_opt_out_and_thread_safety(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"TZERO_TELEMETRY": "0"}, clear=False):
                self.assertFalse(
                    record_compression_event("pack", 1000, 100, project_root=tmp)
                )

            with patch.dict(os.environ, {"TZERO_TELEMETRY": "1"}, clear=False):
                os.environ.pop("TZERO_TELEMETRY_DB", None)

                def _worker(i: int) -> bool:
                    return record_compression_event(
                        tool_name=f"tool_{i % 3}",
                        raw_tokens=1000,
                        compressed_tokens=200,
                        model="claude-sonnet",
                        project_root=tmp,
                        provider="mcp",
                    )

                with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
                    outcomes = list(pool.map(_worker, range(12)))
                self.assertTrue(all(outcomes))

                summary = get_summary(workspace_dir=tmp)
                self.assertEqual(summary["runs"], 12)
                self.assertEqual(summary["saved_tokens"], 9600)
                self.assertGreater(summary["usd_saved"], 0.0)

                ledger = TelemetryLedger(db_path=os.path.join(tmp, "custom.db"))
                self.assertTrue(ledger.record_compression_event("map", 5000, 500, model="gpt-4o"))
                self.assertEqual(ledger.get_summary()["saved_tokens"], 4500)
                self.assertIn("4,500", ledger.render_report())

            # Error-tolerant on unwritable/failing DB path
            with patch("tzero.tzero_telemetry._insert_event", side_effect=PermissionError("read-only")):
                self.assertFalse(record_compression_event("pack", 1000, 100, project_root=tmp))


class TestRustBridgeFeatureRouting(unittest.TestCase):
    def test_search_and_pagerank_use_rust_only_when_native_pyo3_loaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "alpha.py"), "w", encoding="utf-8") as fh:
                fh.write("import beta\ndef alpha_entry():\n    return beta.compute()\n")
            with open(os.path.join(tmp, "beta.py"), "w", encoding="utf-8") as fh:
                fh.write("def compute():\n    \"\"\"Core computation engine.\"\"\"\n    return 42\n")

            fake_bridge = MagicMock()
            fake_bridge.is_native_available.return_value = True
            fake_bridge.backend.return_value = "pyo3"
            fake_bridge.bm25_search.return_value = [
                {"id": "0", "path": "alpha.py", "score": 1.25, "snippet": "alpha"},
                {"id": "2", "path": "beta.py", "score": 3.5, "snippet": "beta"},
            ]
            fake_bridge.compute_pagerank.return_value = [
                {"node": "beta.py", "score": 0.65, "rank": 1, "in_degree": 1, "out_degree": 0},
                {"node": "alpha.py", "score": 0.35, "rank": 2, "in_degree": 0, "out_degree": 1},
            ]

            search_eng = LocalSemanticCodeSearch(tmp)
            pr_eng = RepositoryPageRank(tmp)

            with patch("tzero.tzero_rust_bridge.get_bridge", return_value=fake_bridge):
                s_res = search_eng.search("compute core", top_k=2)
                self.assertTrue(fake_bridge.bm25_search.called)
                self.assertGreaterEqual(len(s_res), 1)
                self.assertEqual(set(s_res[0].keys()), {"file", "start_line", "end_line", "snippet", "relevance_score"})

                pr_res = pr_eng.rank(top_k=5)
                self.assertTrue(fake_bridge.compute_pagerank.called)
                self.assertEqual(len(pr_res), 2)
                self.assertEqual(pr_res[0]["file"], "beta.py")
                self.assertAlmostEqual(pr_res[0]["pagerank_score"], 65.0, places=2)
                self.assertEqual(
                    set(pr_res[0].keys()),
                    {"file", "pagerank_score", "inbound_degree", "outbound_degree", "key_contracts"},
                )

            # When native Rust is NOT loaded (python-fallback), bridge methods are NOT invoked
            fallback_bridge = MagicMock()
            fallback_bridge.is_native_available.return_value = False
            fallback_bridge.backend.return_value = "python-fallback"
            with patch("tzero.tzero_rust_bridge.get_bridge", return_value=fallback_bridge):
                s_py = search_eng.search("compute core", top_k=2)
                pr_py = pr_eng.rank(top_k=5)
                fallback_bridge.bm25_search.assert_not_called()
                fallback_bridge.compute_pagerank.assert_not_called()
                self.assertGreaterEqual(len(s_py), 1)
                self.assertEqual(pr_py[0]["file"], "beta.py")


if __name__ == "__main__":
    unittest.main()
