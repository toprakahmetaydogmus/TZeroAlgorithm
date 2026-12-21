# -*- coding: utf-8 -*-
"""Comprehensive verification tests for T-Zero Agency (512 READMEs, 28 Skills, 20 Subagents)."""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock
from urllib.request import Request, urlopen

from tzero.tzero_agency import (
    AGENCY_SKILLS,
    AgencyOrchestrator,
    AgencyProjectProfiler,
    AgencyReadmeSynthesizer,
    MISSION_PRESETS,
    README_BLUEPRINTS,
    README_DOMAINS,
    README_STYLES,
    SUBAGENT_TEMPLATES,
    TZeroAgency,
    list_readme_blueprints,
)

ROOT_DIR = Path(__file__).resolve().parents[1]


def _make_sample_python_project(root: Path) -> None:
    (root / "pyproject.toml").write_text(
        '[project]\nname = "SampleForge"\nversion = "2.4.0"\n'
        'description = "Fast local developer workflow engine"\n'
        'license = "MIT"\ndependencies = ["fastapi>=0.110.0", "mcp>=1.0.0"]\n'
        '[project.scripts]\nsampleforge = "sampleforge.cli:main"\n',
        encoding="utf-8",
    )
    pkg = root / "sampleforge"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text('"""SampleForge core package."""\n', encoding="utf-8")
    (pkg / "cli.py").write_text(
        '"""CLI entrypoint."""\n\nclass ForgeRunner:\n    pass\n\ndef main() -> int:\n    return 0\n\n'
        'def get_status():\n    return {"ok": True}\n',
        encoding="utf-8",
    )
    (pkg / "server.py").write_text(
        'def register(app):\n'
        '    @app.get("/api/health")\n'
        '    def health():\n        return {"status": "ok"}\n',
        encoding="utf-8",
    )
    (root / "main.py").write_text("from sampleforge.cli import main\nif __name__ == '__main__':\n    raise SystemExit(main())\n", encoding="utf-8")
    tests_dir = root / "tests"
    tests_dir.mkdir(exist_ok=True)
    (tests_dir / "test_cli.py").write_text("import unittest\nclass T(unittest.TestCase):\n    def test_ok(self):\n        self.assertTrue(True)\n", encoding="utf-8")


class TestTZeroAgencyCatalogAndGeneration(unittest.TestCase):
    def test_catalog_meets_400_plus_blueprints_and_unique_skills_templates(self):
        self.assertEqual(len(README_DOMAINS), 40)
        self.assertEqual(len(README_STYLES), 16)
        self.assertEqual(len(README_BLUEPRINTS), 640)
        self.assertGreaterEqual(len(README_BLUEPRINTS), 400)
        self.assertEqual(len(AGENCY_SKILLS), 32)
        self.assertEqual(len(SUBAGENT_TEMPLATES), 24)
        self.assertEqual(len(MISSION_PRESETS), 8)
        self.assertEqual(len({s.skill_id for s in AGENCY_SKILLS}), 32)
        self.assertEqual(len({t.template_id for t in SUBAGENT_TEMPLATES}), 24)

    def test_all_512_readme_blueprints_render_distinct_repo_grounded_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_sample_python_project(root)
            with mock.patch("urllib.request.urlopen", side_effect=AssertionError("Must stay 100% local")):
                profile = AgencyProjectProfiler.profile_workspace(str(root))
                self.assertEqual(profile.project_name, "SampleForge")
                self.assertEqual(profile.version, "2.4.0")
                self.assertIn("mcp-server", profile.detected_domains)
                self.assertGreaterEqual(len(profile.api_endpoints), 1)
                self.assertGreaterEqual(len(profile.file_hotspots), 1)

                rendered_set = set()
                for bp_id in README_BLUEPRINTS:
                    md, bp = AgencyReadmeSynthesizer.render(profile, blueprint_id=bp_id)
                    self.assertIn("# SampleForge", md)
                    self.assertIn(bp.blueprint_id, md)
                    self.assertTrue(md.strip())
                    rendered_set.add(md)

                self.assertEqual(len(rendered_set), 640, "Every one of the 640 blueprints must emit a distinct README")

    def test_all_20_subagent_templates_produce_concrete_non_generic_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_sample_python_project(root)
            orch = AgencyOrchestrator(str(root))
            plan = orch.plan_mission(preset="full-audit", workspace_dir=str(root))
            prior = []
            for tmpl in SUBAGENT_TEMPLATES:
                rep = orch._run_template_agent(tmpl, plan, prior)
                prior.append(rep)
                self.assertEqual(rep["status"], "COMPLETED")
                self.assertGreaterEqual(len(rep["findings"]), 2)
                joined = " ".join(rep["findings"])
                self.assertNotIn(tmpl.specialty, joined, f"Agent {tmpl.template_id} emitted generic fallback!")

    def test_presets_and_readiness_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_sample_python_project(root)
            report_p = root / "AGENCY_DOSSIER.md"
            res = TZeroAgency.run(
                project_dir=str(root),
                preset="security-fortress",
                apply_readme=True,
                write_report_path=str(report_p),
            )
            self.assertGreaterEqual(res.readiness_score, 1)
            self.assertLessEqual(res.readiness_score, 100)
            self.assertIn(res.readiness_grade, ("A+", "A", "B", "C", "D"))
            self.assertGreaterEqual(len(res.action_roadmap), 1)
            self.assertTrue((root / "README.md").is_file())
            self.assertTrue(report_p.is_file())

    def test_filter_and_search_blueprints_skills_templates(self):
        mcp_bps = list_readme_blueprints(domain="mcp-server")
        self.assertEqual(len(mcp_bps), 16)
        tr_bps = list_readme_blueprints(style="bilingual-tr-en")
        self.assertEqual(len(tr_bps), 40)
        filtered = TZeroAgency.list_readmes(query="fastapi enterprise")
        self.assertTrue(any(b["blueprint_id"] == "fastapi-backend/enterprise-rfc" for b in filtered))
        self.assertGreaterEqual(len(TZeroAgency.list_skills("security")), 1)
        self.assertGreaterEqual(len(TZeroAgency.list_templates("security")), 1)

    def test_task_aware_orchestration_english_and_turkish(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_sample_python_project(root)
            orch = AgencyOrchestrator(str(root))

            plan_tr = orch.plan_mission("güvenlik sızıntı denetimi ve readme oluştur")
            tr_ids = [t.template_id for t in plan_tr.selected_templates]
            self.assertIn("security-zero-leak-sentinel", tr_ids)
            self.assertIn("readme-architect", tr_ids)

            res = TZeroAgency.run(
                goal="Audit security, map API endpoints, and verify tests",
                project_dir=str(root),
                export_pack=True,
            )
            self.assertIn("SampleForge", res.generated_readme)
            self.assertIn("flowchart LR", res.mermaid_dag)
            self.assertGreaterEqual(len(res.agent_reports), 4)
            self.assertGreater(len(res.exported_files), 0)
            self.assertTrue((root / ".tzero" / "agency" / "agency-plan.json").is_file())

    def test_run_skill_and_export_all_skills_and_templates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_sample_python_project(root)
            exp = TZeroAgency.export_pack(project_dir=str(root))
            self.assertEqual(exp["skills_count"], 32)
            self.assertEqual(exp["subagents_count"], 24)
            self.assertEqual(exp["readme_blueprints_count"], 640)
            self.assertTrue((root / ".tzero" / "agency" / "skills" / "readme-448-synthesizer" / "SKILL.md").is_file())
            self.assertTrue((root / ".tzero" / "agency" / "subagents" / "readme-architect" / "agent.json").is_file())

            skill_res = TZeroAgency.run_skill("readme-448-synthesizer", project_dir=str(root))
            self.assertIn("SampleForge", skill_res["markdown"])
            self.assertIn("readme-448-synthesizer", skill_res["markdown"])
            self.assertIn("readiness_score", skill_res)


class TestTZeroAgencyCLIMCPDashboardGUI(unittest.TestCase):
    def test_cli_agency_subcommands_end_to_end(self):
        from tests._pro_test_helper import with_test_pro_env
        pro_env = with_test_pro_env()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_sample_python_project(root)
            out_readme = root / "GENERATED_README.md"

            cat = subprocess.run(
                [sys.executable, "tzero.py", "agency", "catalog", "--json"],
                cwd=ROOT_DIR, capture_output=True, text=True, encoding="utf-8", env=pro_env,
            )
            self.assertEqual(cat.returncode, 0, cat.stderr)
            cat_json = json.loads(cat.stdout)
            self.assertEqual(cat_json["readme_blueprints_count"], 640)
            self.assertEqual(cat_json["skills_count"], 32)
            self.assertEqual(cat_json["subagent_templates_count"], 24)
            self.assertEqual(cat_json["presets_count"], 8)

            gen = subprocess.run(
                [
                    sys.executable, "tzero.py", "agency", "readme",
                    "--dir", str(root),
                    "--style", "bilingual-tr-en",
                    "--out", str(out_readme),
                ],
                cwd=ROOT_DIR, capture_output=True, text=True, encoding="utf-8", env=pro_env,
            )
            self.assertEqual(gen.returncode, 0, gen.stderr)
            self.assertTrue(out_readme.is_file())
            text = out_readme.read_text(encoding="utf-8")
            self.assertIn("SampleForge", text)
            self.assertIn("Yönetici Özeti", text)

            # Verify --with-badge embeds Verified by T-Zero badges
            out_badged = root / "BADGED_README.md"
            gen_badge = subprocess.run(
                [
                    sys.executable, "tzero.py", "agency", "readme",
                    "--dir", str(root),
                    "--with-badge",
                    "--out", str(out_badged),
                ],
                cwd=ROOT_DIR, capture_output=True, text=True, encoding="utf-8", env=pro_env,
            )
            self.assertEqual(gen_badge.returncode, 0, gen_badge.stderr)
            badged_txt = out_badged.read_text(encoding="utf-8")
            self.assertIn("## Verified by T-Zero", badged_txt)
            self.assertIn("Zero--Leak", badged_txt)
            self.assertIn("Readiness", badged_txt)

            # Verify CLI agency fix & agency brag subcommands
            fix_cmd = subprocess.run(
                [sys.executable, "tzero.py", "agency", "fix", "--dir", str(root), "--json"],
                cwd=ROOT_DIR, capture_output=True, text=True, encoding="utf-8", env=pro_env,
            )
            self.assertEqual(fix_cmd.returncode, 0, fix_cmd.stderr)
            fix_json = json.loads(fix_cmd.stdout)
            self.assertFalse(fix_json["applied"])
            self.assertIn("before_score", fix_json)

            brag_cmd = subprocess.run(
                [sys.executable, "tzero.py", "agency", "brag", "--dir", str(root), "--json"],
                cwd=ROOT_DIR, capture_output=True, text=True, encoding="utf-8", env=pro_env,
            )
            self.assertEqual(brag_cmd.returncode, 0, brag_cmd.stderr)
            brag_json = json.loads(brag_cmd.stdout)
            self.assertIn("SampleForge", brag_json["project_name"])
            self.assertIn("Zero--Leak", brag_json["badges_markdown"])

            run_cmd = subprocess.run(
                [sys.executable, "tzero.py", "agency", "run", "security and readme", "--dir", str(root), "--json"],
                cwd=ROOT_DIR, capture_output=True, text=True, encoding="utf-8", env=pro_env,
            )
            self.assertEqual(run_cmd.returncode, 0, run_cmd.stderr)
            run_data = json.loads(run_cmd.stdout)
            self.assertGreaterEqual(len(run_data["agent_reports"]), 4)

    def test_mcp_agency_integration_preserves_tool_counts(self):
        from tzero import tzero_mcp

        with mock.patch.dict(os.environ, {"TZERO_MCP_TOOL_MODE": "all"}):
            server = tzero_mcp.create_mcp_server()
            tools = asyncio.run(server.list_tools())
            self.assertEqual(len(tools), 58)

            res = asyncio.run(server.call_tool(
                "execute_codebase_workflow",
                {"action": "agency_catalog", "target": "."},
            ))
            txt = res[0].text if isinstance(res, list) else res.content[0].text
            data = json.loads(txt)
            self.assertEqual(data["readme_blueprints_count"], 640)
            self.assertEqual(data["skills_count"], 32)
            self.assertEqual(data["subagent_templates_count"], 24)

            res_swarm = asyncio.run(server.call_tool(
                "orchestrate_agent_swarm",
                {"goal": "Analyze repo and generate README", "orchestration_mode": "agency", "project_root": str(ROOT_DIR)},
            ))
            swarm_txt = res_swarm[0].text if isinstance(res_swarm, list) else res_swarm.content[0].text
            self.assertIn("T-Zero Agency Execution Dossier", swarm_txt)

            res_fix = asyncio.run(server.call_tool(
                "execute_codebase_workflow",
                {"action": "agency_fix", "target": str(ROOT_DIR)},
            ))
            fix_txt = res_fix[0].text if isinstance(res_fix, list) else res_fix.content[0].text
            self.assertIn("Auto-Healer", fix_txt)

            res_brag = asyncio.run(server.call_tool(
                "execute_codebase_workflow",
                {"action": "agency_brag", "target": str(ROOT_DIR)},
            ))
            brag_txt = res_brag[0].text if isinstance(res_brag, list) else res_brag.content[0].text
            self.assertIn("Share", brag_txt)

    def test_dashboard_agency_endpoints(self):
        from tzero.tzero_dashboard import start_dashboard_server

        server = start_dashboard_server(port=0, open_browser=False)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        port = server.server_address[1]
        old_no_proxy = os.environ.get("NO_PROXY")
        os.environ["NO_PROXY"] = "127.0.0.1,localhost"
        try:
            with urlopen(f"http://127.0.0.1:{port}/api/agency/catalog", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                cat = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(cat["success"])
                self.assertEqual(cat["readme_blueprints_count"], 640)
                self.assertEqual(cat["skills_count"], 32)
                self.assertEqual(cat["subagent_templates_count"], 24)

            req = Request(
                f"http://127.0.0.1:{port}/api/agency/readme",
                data=json.dumps({"path": ".", "blueprint_id": "mcp-server/launch-viral"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urlopen(req, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                rm = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(rm["success"])
                self.assertEqual(rm["blueprint"]["blueprint_id"], "mcp-server/launch-viral")

            # Verify Agency Auto-Fix preview & Brag Share Kit endpoints
            req_fix = Request(
                f"http://127.0.0.1:{port}/api/agency/run",
                data=json.dumps({"path": "scripts", "action": "fix", "apply": False}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urlopen(req_fix, timeout=25) as resp:
                self.assertEqual(resp.status, 200)
                fix_data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(fix_data["success"])
                self.assertIn("before_score", fix_data)

            req_brag = Request(
                f"http://127.0.0.1:{port}/api/agency/run",
                data=json.dumps({"path": "scripts", "action": "brag"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urlopen(req_brag, timeout=25) as resp:
                self.assertEqual(resp.status, 200)
                brag_data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(brag_data["success"])
                self.assertIn("badges_markdown", brag_data)
        finally:
            if old_no_proxy is None:
                os.environ.pop("NO_PROXY", None)
            else:
                os.environ["NO_PROXY"] = old_no_proxy
            server.shutdown()
            server.server_close()

    def test_gui_agency_studio_and_quick_readme(self):
        try:
            import tkinter as tk
            root = tk.Tk()
            root.withdraw()
        except Exception as exc:
            raise unittest.SkipTest(f"Tkinter display not available: {exc}")

        try:
            from tzero.tzero_v3 import AutoReadmeGUI

            with mock.patch("tzero.tzero_growth.get_live_community_stats"), mock.patch("threading.Thread"):
                app = AutoReadmeGUI(root)
                root.update()

            self.assertTrue(hasattr(app, "agency_header_btn"))
            self.assertTrue(hasattr(app, "open_agency_btn"))
            self.assertTrue(hasattr(app, "agency_readme_btn"))
            self.assertTrue(hasattr(app, "agency_studio_tmpl_btn"))

            # Verify quick README callback updates preview panels cleanly
            res = TZeroAgency.generate_readme(project_dir=str(ROOT_DIR), blueprint_id="mcp-server/minimalist-zen")
            app._on_agency_readme_done(res)
            root.update()
            self.assertIn("mcp-server/minimalist-zen", app.preview_text.get("1.0", "end"))

            # Verify Agency Studio dialog opens without blocking or errors
            app.open_agency_studio_dialog(initial_tab=0)
            root.update()
            top_levels = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
            self.assertGreaterEqual(len(top_levels), 1)
            for tl in top_levels:
                tl.destroy()
            time.sleep(0.05)
        finally:
            try:
                import gc
                app = None
                gc.collect()
                root.destroy()
            except Exception:
                pass


class TestAgencyAutoHealerAndBrag(unittest.TestCase):
    def test_autofix_preview_and_apply_heals_bare_except_and_scaffolds_smoke_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_sample_python_project(root)
            # Inject an untested module with a bare except handler
            buggy = root / "app" / "legacy_worker.py"
            buggy.parent.mkdir(parents=True, exist_ok=True)
            buggy.write_text(
                "def run_job(x):\n"
                "    try:\n"
                "        return int(x)\n"
                "    except:\n"
                "        return 0\n",
                encoding="utf-8",
            )

            preview = TZeroAgency.autofix(project_dir=str(root), apply=False)
            self.assertFalse(preview["applied"])
            kinds = {p["kind"] for p in preview["patches"]}
            self.assertIn("bare_except_to_exception", kinds)
            self.assertIn("scaffold_smoke_tests", kinds)
            self.assertIn("except:", buggy.read_text(encoding="utf-8"))

            applied = TZeroAgency.autofix(project_dir=str(root), apply=True)
            self.assertTrue(applied["applied"])
            self.assertGreaterEqual(applied["after_score"], applied["before_score"])
            healed_src = buggy.read_text(encoding="utf-8")
            self.assertIn("except Exception:", healed_src)
            self.assertNotIn("except:\n", healed_src)
            smoke_test = root / "tests" / "test_agency_smoke.py"
            self.assertTrue(smoke_test.is_file())

            run_smoke = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                cwd=str(root), capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(run_smoke.returncode, 0, run_smoke.stderr)

    def test_pr_review_dossier_returns_changed_files_and_readiness(self):
        pr = TZeroAgency.pr_review(project_dir=str(ROOT_DIR))
        self.assertIn("T-Zero Agency PR Review", pr["markdown"])
        self.assertGreaterEqual(pr["readiness_score"], 1)

    def test_mcp_blocks_agency_apply_readme_export_and_commit_disk_writes(self):
        from tzero import tzero_mcp

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_sample_python_project(root)
            orig_readme = "# Precious Project README\nDo NOT overwrite me via prompt injection.\n"
            (root / "README.md").write_text(orig_readme, encoding="utf-8")
            buggy = root / "app" / "fragile.py"
            buggy.parent.mkdir(parents=True, exist_ok=True)
            buggy_src = "def parse(x):\n    try:\n        return int(x)\n    except:\n        return -1\n"
            buggy.write_text(buggy_src, encoding="utf-8")

            with mock.patch.dict(os.environ, {"TZERO_MCP_TOOL_MODE": "all"}):
                os.environ.pop("TZERO_MCP_ALLOW_WRITES", None)
                server = tzero_mcp.create_mcp_server()

                # 1. agency_fix apply=True must be blocked and remain read-only
                res_fix = asyncio.run(server.call_tool(
                    "execute_codebase_workflow",
                    {"action": "agency_fix", "target": str(root), "options": json.dumps({"apply": True})},
                ))
                fix_txt = res_fix[0].text if isinstance(res_fix, list) else res_fix.content[0].text
                self.assertIn("MCP GUARD", fix_txt)
                self.assertEqual(buggy.read_text(encoding="utf-8"), buggy_src)
                self.assertFalse((root / "tests" / "test_agency_smoke.py").exists())

                # 2. agency_readme apply_readme=True / force=True must NOT clobber README.md
                res_rm = asyncio.run(server.call_tool(
                    "execute_codebase_workflow",
                    {"action": "agency_readme", "target": str(root), "options": json.dumps({"apply_readme": True, "force": True})},
                ))
                rm_txt = res_rm[0].text if isinstance(res_rm, list) else res_rm.content[0].text
                self.assertIn("MCP GUARD", rm_txt)
                self.assertEqual((root / "README.md").read_text(encoding="utf-8"), orig_readme)

                # 3. agency_export must be blocked via MCP by default
                res_exp = asyncio.run(server.call_tool(
                    "execute_codebase_workflow",
                    {"action": "agency_export", "target": str(root)},
                ))
                exp_txt = res_exp[0].text if isinstance(res_exp, list) else res_exp.content[0].text
                self.assertTrue(json.loads(exp_txt)["blocked"])
                self.assertFalse((root / ".tzero" / "agency").exists())

                # 4. commit_mutation write_to_disk=True must be blocked via MCP
                res_cm = asyncio.run(server.call_tool(
                    "execute_codebase_workflow",
                    {"action": "commit_mutation", "target": str(root), "options": json.dumps({"branch_id": "b1", "write_to_disk": True})},
                ))
                cm_txt = res_cm[0].text if isinstance(res_cm, list) else res_cm.content[0].text
                self.assertTrue(json.loads(cm_txt)["blocked"])

    def test_local_cli_autofix_and_readme_create_backups_and_block_dirty_git(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_sample_python_project(root)
            orig_readme = "# Original Hand-Crafted README\n"
            (root / "README.md").write_text(orig_readme, encoding="utf-8")

            rm_res = TZeroAgency.generate_readme(project_dir=str(root), output_path="README.md", force=True)
            self.assertIsNotNone(rm_res["backup_path"])
            self.assertEqual((root / "README.md.tzero-bak").read_text(encoding="utf-8"), orig_readme)

            buggy = root / "app" / "legacy_mod.py"
            buggy.parent.mkdir(parents=True, exist_ok=True)
            buggy_src = "def work(v):\n    try:\n        return int(v)\n    except:\n        return 0\n"
            buggy.write_text(buggy_src, encoding="utf-8")

            # Inside a git repo with an untracked/dirty target, autofix refuses unless force=True
            subprocess.run(["git", "init"], cwd=str(root), capture_output=True, check=True)
            blocked = TZeroAgency.autofix(project_dir=str(root), apply=True, force=False)
            self.assertFalse(blocked["applied"])
            self.assertTrue(blocked["blocked_dirty_files"])
            self.assertEqual(buggy.read_text(encoding="utf-8"), buggy_src)

            forced = TZeroAgency.autofix(project_dir=str(root), apply=True, force=True)
            self.assertTrue(forced["applied"])
            self.assertIn("app/legacy_mod.py.tzero-bak", forced["backup_files"])
            self.assertEqual((root / "app" / "legacy_mod.py.tzero-bak").read_text(encoding="utf-8"), buggy_src)


if __name__ == "__main__":
    unittest.main()
