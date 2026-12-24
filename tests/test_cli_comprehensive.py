# -*- coding: utf-8 -*-
"""Comprehensive end-to-end CLI commands and tool verification suite."""

import os
import sys
import unittest
import subprocess
import tempfile
import shutil
import tomllib
from unittest.mock import patch

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
with open(os.path.join(ROOT_DIR, "pyproject.toml"), "rb") as manifest:
    PACKAGE_VERSION = tomllib.load(manifest)["project"]["version"]


class TestComprehensiveCLI(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _run_cli(self, args):
        cmd = [sys.executable, os.path.join(ROOT_DIR, "tzero", "tzero_v3.py")] + args
        return subprocess.run(
            cmd,
            cwd=ROOT_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )

    def test_cli_version(self):
        res = self._run_cli(["--version"])
        self.assertEqual(res.returncode, 0)
        self.assertIn("4.1.0", res.stdout)
        self.assertIn(f"v{PACKAGE_VERSION} ", res.stdout)

    def test_cli_info(self):
        res = self._run_cli(["--info"])
        self.assertEqual(res.returncode, 0)
        self.assertIn("QUICKSTART", res.stdout)

    def test_cli_doctor(self):
        res = self._run_cli(["--doctor"])
        self.assertEqual(res.returncode, 0)
        self.assertIn("Doctor: environment check", res.stdout)
        self.assertIn("All required checks passed", res.stdout)

    def test_cli_scan(self):
        res = self._run_cli(["--scan", "."])
        self.assertEqual(res.returncode, 0)
        self.assertIn("T-ZERO CODEBASE SCANNER", res.stdout)
        self.assertIn("Total:", res.stdout)

    def test_cli_audit(self):
        res = self._run_cli(["--audit", "."])
        self.assertEqual(res.returncode, 0)
        self.assertIn("T-ZERO AST STATIC CODE AUDITOR", res.stdout)

    def test_cli_savings(self):
        res = self._run_cli(["--savings", "--dir", "."])
        self.assertEqual(res.returncode, 0)
        self.assertIn("Token Reduction & Economic ROI Report", res.stdout)

    def test_cli_diff(self):
        res = self._run_cli(["--diff", "HEAD"])
        self.assertEqual(res.returncode, 0)
        self.assertTrue(
            ("T-Zero Incremental PR Context" in res.stdout) or ("No Git Changes Detected" in res.stdout),
            f"Unexpected diff output: {res.stdout}"
        )

    def test_cli_impact(self):
        res = self._run_cli(["--impact", "TokenReducer", "--dir", "."])
        self.assertEqual(res.returncode, 0)
        self.assertIn("Change Impact & Blast Radius", res.stdout)

    def test_cli_search(self):
        res = self._run_cli(["--search", "TokenReducer", "--dir", "."])
        self.assertEqual(res.returncode, 0)
        self.assertIn("Semantic Code Search", res.stdout)

    def test_cli_dry_run(self):
        out_file = os.path.join(self.temp_dir, "offline_readme.md")
        res = self._run_cli(["--dry-run", "--dir", ".", "--output", out_file])
        self.assertEqual(res.returncode, 0)
        self.assertTrue(os.path.exists(out_file))
        with open(out_file, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("T-Zero Context Tree", content)

    def test_cli_dry_run_protects_existing_readme(self):
        readme = os.path.join(self.temp_dir, "README.md")
        with open(readme, "w", encoding="utf-8") as f:
            f.write("project-owned README\n")

        res = self._run_cli(["--dry-run", "--dir", self.temp_dir])

        self.assertEqual(res.returncode, 0)
        with open(readme, encoding="utf-8") as f:
            self.assertEqual(f.read(), "project-owned README\n")
        self.assertTrue(os.path.exists(os.path.join(self.temp_dir, "TZERO_CONTEXT.md")))

    def test_guided_cli_passes_target_dir_and_protects_readme(self):
        readme = os.path.join(self.temp_dir, "README.md")
        with open(readme, "w", encoding="utf-8") as f:
            f.write("project-owned README\n")

        from tzero import tzero_v3

        with patch.object(tzero_v3, "run_dry_run_cli") as dry_run, \
             patch.object(tzero_v3, "_config_mgr") as config, \
             patch.object(tzero_v3, "CodebaseScanner") as scanner, \
             patch("builtins.input", return_value="2"), \
             patch.object(sys, "argv", ["tzero_v3.py", "--cli", "--dir", self.temp_dir]):
            config.get_profile.return_value = {"provider": "NVIDIA NIM"}
            config.get_credential.return_value = None
            scanner.return_value.scan_directory.return_value = ([], {}, {})
            tzero_v3.main()

        dry_run.assert_called_once_with(
            os.path.abspath(self.temp_dir),
            os.path.join(os.path.abspath(self.temp_dir), "TZERO_CONTEXT.md"),
            force=True,
        )

    def test_cli_export_agents(self):
        out_file = os.path.join(self.temp_dir, "agents_test.md")
        res = self._run_cli(["--export-agents", out_file, "--dir", "."])
        self.assertEqual(res.returncode, 0)
        self.assertTrue(os.path.exists(out_file))
        with open(out_file, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("AI ASSISTANT BLUEPRINT", content)

    def test_cli_export_arch(self):
        out_file = os.path.join(self.temp_dir, "arch_test.md")
        res = self._run_cli(["--export-arch", out_file, "--dir", "."])
        self.assertEqual(res.returncode, 0)
        self.assertTrue(os.path.exists(out_file))
        with open(out_file, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("mermaid", content)

    def test_cli_export_repomap(self):
        out_file = os.path.join(self.temp_dir, "repomap_test.txt")
        res = self._run_cli(["--export-repomap", out_file, "--dir", "."])
        self.assertEqual(res.returncode, 0)
        self.assertTrue(os.path.exists(out_file))
        with open(out_file, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("REPO MAP", content)

    def test_cli_export_html(self):
        out_file = os.path.join(self.temp_dir, "preview_test.html")
        res = self._run_cli(["--export-html", out_file, "--dir", "."])
        self.assertEqual(res.returncode, 0)
        self.assertTrue(os.path.exists(out_file))
        with open(out_file, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("<!DOCTYPE html>", content)

    def test_cli_export_agent_rules(self):
        res = self._run_cli(["--export-agent-rules", "--dir", self.temp_dir])
        self.assertEqual(res.returncode, 0)
        self.assertTrue(os.path.exists(os.path.join(self.temp_dir, ".cursorrules")))
        self.assertTrue(os.path.exists(os.path.join(self.temp_dir, ".clinerules")))

    def test_cli_enforce_boundaries(self):
        from tests._pro_test_helper import with_test_pro_env
        rules_path = os.path.join(ROOT_DIR, "tzero.rules.json")
        res = subprocess.run(
            [sys.executable, os.path.join(ROOT_DIR, "tzero", "tzero_v3.py"), "--enforce-boundaries", rules_path, "--dir", "."],
            cwd=ROOT_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=with_test_pro_env(),
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("[ARCH PASS]", res.stdout)

    def test_cli_audit_sarif(self):
        res = self._run_cli(["--audit", ".", "--format", "sarif"])
        self.assertEqual(res.returncode, 0)
        self.assertIn('"version": "2.1.0"', res.stdout)
        self.assertIn("StaticCodeAnalyzer", res.stdout)

    def test_cli_audit_json(self):
        import json
        res = self._run_cli(["--audit", ".", "--format", "json"])
        self.assertEqual(res.returncode, 0)
        data = json.loads(res.stdout)
        self.assertIn("total_issues", data)
        self.assertIn("issues", data)

    def test_cli_pr_report(self):
        res = self._run_cli(["--pr-report", "HEAD"])
        self.assertEqual(res.returncode, 0)
        self.assertIn("T-Zero Autonomous PR Architecture & Security Report", res.stdout)

    def test_cli_neural_cortex(self):
        from tests._pro_test_helper import with_test_pro_env
        res = subprocess.run(
            [sys.executable, os.path.join(ROOT_DIR, "tzero", "tzero_v3.py"), "--neural"],
            cwd=ROOT_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=with_test_pro_env(),
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("T-ZERO NEURAL CORTEX & AGENT-OS", res.stdout)
        self.assertIn("105 modular capabilities registered", res.stdout)
        self.assertIn("12 specialized subagents ready", res.stdout)

    def test_cli_matrix(self):
        res = self._run_cli(["--matrix"])
        self.assertEqual(res.returncode, 0)
        self.assertIn("105 ENTERPRISE AI CAPABILITY MATRIX", res.stdout)
        self.assertIn("CAP-001", res.stdout)

    def test_cli_hallucination_check(self):
        from tests._pro_test_helper import with_test_pro_env
        pro_env = with_test_pro_env()
        res_pass = subprocess.run(
            [sys.executable, os.path.join(ROOT_DIR, "tzero", "tzero_v3.py"), "--hallucination-check", "import math; x = math.sqrt(25)"],
            cwd=ROOT_DIR, capture_output=True, text=True, encoding="utf-8", errors="replace", env=pro_env,
        )
        self.assertEqual(res_pass.returncode, 0)
        self.assertIn("REALITY-LOCK PASS", res_pass.stdout)

        res_fail = subprocess.run(
            [sys.executable, os.path.join(ROOT_DIR, "tzero", "tzero_v3.py"), "--hallucination-check", "import math; x = math.non_existent_fake_method()"],
            cwd=ROOT_DIR, capture_output=True, text=True, encoding="utf-8", errors="replace", env=pro_env,
        )
        self.assertEqual(res_fail.returncode, 1)
        self.assertIn("HALLUCINATION DETECTED", res_fail.stdout)
 
    def test_cli_tutorial(self):
        res = self._run_cli(["--tutorial"])
        self.assertEqual(res.returncode, 0)
        self.assertIn("T-ZERO MASTER TUTORIAL", res.stdout)
        self.assertIn("MODULE 1: THE TOKEN CRISIS", res.stdout)
        self.assertIn("MODULE 3: THE 105 ENTERPRISE CAPABILITY MATRIX", res.stdout)


if __name__ == "__main__":
    unittest.main()

