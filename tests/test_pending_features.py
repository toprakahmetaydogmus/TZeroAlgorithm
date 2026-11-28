"""Tests for debt-marker scoping/weighting, the benchmark JSON API, and swarm error isolation."""
import ast
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "benchmark-site"))

from tzero.tzero_debt import (  # noqa: E402
    CodeHealthAnalyzer,
    WorkspaceHealthReport,
    format_debt_markers_markdown,
)
import serve  # noqa: E402  (benchmark-site/serve.py)
from tzero.tzero_jarvis.swarm import SwarmCoordinator, SwarmAgentReport  # noqa: E402


SAMPLE = '''\
# TODO: top level note
class Billing:
    def charge(self):
        # FIXME: rounding bug
        return 1

    def refund(self):
        x = 1  # HACK: temporary workaround
        return x

def helper():
    return 2  # TEMP quick fix
'''


class DebtMarkerTests(unittest.TestCase):
    def test_tag_weights_and_python_markers(self):
        markers = CodeHealthAnalyzer.extract_debt_markers(SAMPLE)
        tags = [m["tag"] for m in markers]
        self.assertEqual(tags, ["TODO", "FIXME", "HACK", "TEMP"])
        weights = {m["tag"]: m["weight_hours"] for m in markers}
        self.assertEqual(weights, {"TODO": 0.5, "FIXME": 1.0, "HACK": 1.5, "TEMP": 0.25})

    def test_c_style_comment_markers(self):
        markers = CodeHealthAnalyzer.extract_debt_markers("x = 1 // TODO later\n")
        self.assertEqual(len(markers), 1)
        self.assertEqual(markers[0]["tag"], "TODO")

    def test_scope_attribution_uses_innermost_definition(self):
        markers = CodeHealthAnalyzer.extract_debt_markers(SAMPLE)
        tree = ast.parse(SAMPLE)
        counts = CodeHealthAnalyzer.attach_marker_scopes(markers, tree)
        scopes = {m["tag"]: m["scope"] for m in markers}
        self.assertEqual(scopes["TODO"], "<module>")
        self.assertEqual(scopes["FIXME"], "Billing.charge")
        self.assertEqual(scopes["HACK"], "Billing.refund")
        self.assertEqual(scopes["TEMP"], "helper")
        self.assertEqual(sum(counts.values()), len(markers))

    def test_file_report_uses_weighted_hours(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sample.py")
            with open(path, "w", encoding="utf-8") as f:
                f.write(SAMPLE)
            report = CodeHealthAnalyzer.analyze_file(path)
        self.assertEqual(report.todo_count, 4)
        self.assertAlmostEqual(report.debt_hours, 0.5 + 1.0 + 1.5 + 0.25)
        self.assertEqual(report.debt_by_scope.get("Billing.charge"), 1)

    def test_markdown_table_renders_and_escapes_pipes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sample.py")
            with open(path, "w", encoding="utf-8") as f:
                f.write("x = 1  # TODO: a | b\n")
            fr = CodeHealthAnalyzer.analyze_file(path)
        report = WorkspaceHealthReport(
            workspace_root=tmp, total_files=1, total_lines_of_code=1,
            average_maintainability_index=50.0, overall_rating="C",
            total_debt_hours=0.5, total_debt_cost_usd=0.0,
            total_todo_markers=1, file_reports=[fr],
        )
        md = format_debt_markers_markdown(report)
        self.assertIn("| Tag | Hours | File | Line | Scope | Text |", md)
        self.assertIn("| TODO | 0.5 |", md)
        self.assertIn("a \\| b", md)

    def test_markdown_empty_report(self):
        report = WorkspaceHealthReport(
            workspace_root=".", total_files=0, total_lines_of_code=0,
            average_maintainability_index=0.0, overall_rating="A",
            total_debt_hours=0.0, total_debt_cost_usd=0.0, total_todo_markers=0,
        )
        self.assertIn("No TODO", format_debt_markers_markdown(report))


class BenchmarkApiTests(unittest.TestCase):
    CAPS = [
        {"name": "Alpha AST", "status": "ACTIVE", "tier": "T-2", "pillar": "A",
         "tags": ["ast", "python"], "description": "parses code"},
        {"name": "Beta Gateway", "status": "PLANNED", "tier": "T-1", "pillar": "B",
         "tags": ["gateway"], "description": "routes requests"},
        {"name": "Gamma Shield", "status": "ACTIVE", "tier": "T-2", "pillar": "B",
         "tags": ["AST"], "description": "guards secrets"},
    ]

    def route(self, path):
        return serve.build_api_response(path, caps=self.CAPS, port=8080)

    def test_health(self):
        status, payload = self.route("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload, {"status": "ok", "port": 8080, "capabilities": 3})

    def test_unfiltered_list(self):
        status, payload = self.route("/api/capabilities")
        self.assertEqual(status, 200)
        self.assertEqual(payload["count"], 3)

    def test_filters_are_and_combined(self):
        _, payload = self.route("/api/capabilities?status=active&tier=t-2")
        self.assertEqual([c["name"] for c in payload["items"]], ["Alpha AST", "Gamma Shield"])
        _, payload = self.route("/api/capabilities?status=ACTIVE&tier=T-1")
        self.assertEqual(payload["count"], 0)

    def test_tag_is_case_insensitive_exact(self):
        _, payload = self.route("/api/capabilities?tag=ast")
        self.assertEqual(payload["count"], 2)
        _, payload = self.route("/api/capabilities?tag=as")
        self.assertEqual(payload["count"], 0)

    def test_text_query_matches_name_or_description(self):
        _, payload = self.route("/api/capabilities?q=routes")
        self.assertEqual([c["name"] for c in payload["items"]], ["Beta Gateway"])
        _, payload = self.route("/api/capabilities?q=alpha")
        self.assertEqual(payload["count"], 1)

    def test_summary_counts(self):
        status, payload = self.route("/api/capabilities/summary")
        self.assertEqual(status, 200)
        self.assertEqual(payload["total"], 3)
        self.assertEqual(payload["by_status"], {"ACTIVE": 2, "PLANNED": 1})
        self.assertEqual(payload["by_tier"], {"T-2": 2, "T-1": 1})
        self.assertEqual(payload["by_pillar"], {"A": 1, "B": 2})

    def test_unknown_api_path_is_404(self):
        status, payload = self.route("/api/nope")
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"], "not_found")

    def test_missing_catalog_loads_as_empty(self):
        self.assertEqual(serve.load_capabilities(os.path.join(tempfile.gettempdir(), "does-not-exist.json")), [])

    def test_real_catalog_is_loadable(self):
        caps = serve.load_capabilities()
        self.assertIsInstance(caps, list)
        self.assertGreater(len(caps), 0)


class SwarmIsolationTests(unittest.TestCase):
    def test_failing_agent_becomes_warning_report(self):
        coordinator = SwarmCoordinator()

        def boom(mission_goal, context=""):
            raise RuntimeError("simulated agent crash")

        coordinator.agents[0].evaluate = boom
        result = coordinator.coordinate_mission("audit the repo", context="")

        failing = [r for r in result["agent_reports"] if r["agent_name"] == coordinator.agents[0].name]
        self.assertEqual(len(failing), 1)
        self.assertEqual(failing[0]["verdict"], "WARNING")
        self.assertEqual(failing[0]["confidence"], 0.0)
        self.assertTrue(any("RuntimeError" in f for f in failing[0]["findings"]))
        self.assertEqual(result["consensus"], "WARNING")
        self.assertIn(coordinator.agents[0].name, result["blocking_agents"])
        self.assertEqual(result["swarm_agent_count"], len(coordinator.agents) + 1)

    def test_consensus_score_and_blocking_agents_present(self):
        result = SwarmCoordinator().coordinate_mission("audit the repo", context="")
        self.assertIn("consensus_score", result)
        self.assertIn("blocking_agents", result)
        self.assertGreaterEqual(result["consensus_score"], 0.0)
        self.assertLessEqual(result["consensus_score"], 1.0)

    def test_consensus_score_weights_approved_confidence(self):
        coordinator = SwarmCoordinator()
        fake = [
            SwarmAgentReport(agent_name="a", role="r", verdict="APPROVED", confidence=0.6,
                             findings=[], recommendations=[]),
            SwarmAgentReport(agent_name="b", role="r", verdict="WARNING", confidence=0.2,
                             findings=[], recommendations=[]),
        ]
        for agent in coordinator.agents:
            agent.evaluate = lambda mission_goal, context="", _f=fake: _f.pop(0) if _f else _f
        # Only two reports are needed; remaining agents raise and become WARNINGs
        # with 0 confidence, so the score is the APPROVED share of total confidence.
        coordinator.agents = coordinator.agents[:2]
        result = coordinator.coordinate_mission("goal", context="")
        self.assertEqual(result["consensus_score"], 0.75)
        self.assertEqual(result["blocking_agents"], ["b"])


if __name__ == "__main__":
    unittest.main()
