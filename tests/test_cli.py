# -*- coding: utf-8 -*-
"""Integration tests for CLI execution."""

import os
import sys
import subprocess
import tomllib
import unittest
from pathlib import Path


with (Path(__file__).resolve().parents[1] / "pyproject.toml").open("rb") as manifest:
    PACKAGE_VERSION = tomllib.load(manifest)["project"]["version"]


class TestCLI(unittest.TestCase):
    def test_version_flag(self):
        res = subprocess.run(
            [sys.executable, "tzero/tzero_v3.py", "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("4.1.0", res.stdout)
        self.assertIn(f"v{PACKAGE_VERSION} ", res.stdout)

    def test_mcp_version_flag(self):
        res = subprocess.run(
            [sys.executable, "tzero/tzero_mcp.py", "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        from tzero import tzero_mcp
        self.assertIn(tzero_mcp.SERVER_VERSION, res.stdout)

    def test_legacy_root_mcp_entrypoint(self):
        res = subprocess.run(
            [sys.executable, "tzero_mcp.py", "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        from tzero import tzero_mcp
        self.assertIn(tzero_mcp.SERVER_VERSION, res.stdout)

    def test_addmcp_version_flag(self):
        res = subprocess.run(
            [sys.executable, "addmcp.py", "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        self.assertEqual(res.returncode, 0)
        import addmcp
        self.assertIn(addmcp.APP_VERSION, res.stdout)

    def test_scan_flag(self):
        res = subprocess.run(
            [sys.executable, "tzero/tzero_v3.py", "--scan", "."],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("T-ZERO CODEBASE SCANNER", res.stdout)
        self.assertIn("Total:", res.stdout)

    def test_audit_flag(self):
        res = subprocess.run(
            [sys.executable, "tzero/tzero_v3.py", "--audit", "."],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("T-ZERO AST STATIC CODE AUDITOR", res.stdout)

    def test_tzero_backward_compatibility_entrypoint(self):
        res = subprocess.run(
            [sys.executable, "tzero.py", "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("4.1.0", res.stdout)
        self.assertIn(f"v{PACKAGE_VERSION} ", res.stdout)

    def test_quickstart_info(self):
        res = subprocess.run(
            [sys.executable, "tzero/tzero_v3.py", "--info"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("QUICKSTART", res.stdout)
        self.assertIn("tzero-add-mcp", res.stdout)

    def test_watch_mode(self):
        from tzero import tzero_v3
        res = tzero_v3.run_watch_mode("tests", once_test=True)
        self.assertTrue(res)

    def test_natural_subcommands_without_dashes(self):
        # 1. 'tzero audit' should map to '--audit'
        res_audit = subprocess.run(
            [sys.executable, "tzero/tzero_v3.py", "audit", "tests/test_cli.py"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        self.assertEqual(res_audit.returncode, 0)
        self.assertIn("T-ZERO AST STATIC CODE AUDITOR", res_audit.stdout)

        # 2. 'tzero doctor' should map to '--doctor'
        res_doc = subprocess.run(
            [sys.executable, "tzero/tzero_v3.py", "doctor"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        self.assertEqual(res_doc.returncode, 0)
        self.assertIn("T-Zero Doctor", res_doc.stdout)

        # 3. 'tzero cost' should map to '--cost'
        res_cost = subprocess.run(
            [sys.executable, "tzero/tzero_v3.py", "cost", "tests"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        self.assertEqual(res_cost.returncode, 0)
        self.assertIn("TOKEN COST & FINANCIAL ROI COCKPIT", res_cost.stdout)

        # 4. 'tzero drift' should map to '--drift'
        res_drift = subprocess.run(
            [sys.executable, "tzero/tzero_v3.py", "drift", "tests"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        self.assertEqual(res_drift.returncode, 0)
        self.assertIn("INSTRUCTION & ARCHITECTURAL DRIFT ANALYZER", res_drift.stdout)

        # 5. 'tzero review' should run autonomous code review gate
        import tempfile
        with tempfile.TemporaryDirectory() as review_dir:
            subprocess.run(["git", "init", "-q", review_dir], check=True)
            res_rev = subprocess.run(
                [sys.executable, "tzero/tzero_v3.py", "review", "--dir", review_dir],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        self.assertEqual(res_rev.returncode, 0)
        self.assertIn("T-ZERO AUTONOMOUS CODE REVIEW & REALITY-LOCK GATE", res_rev.stdout)

        # 6. 'tzero demo' should run live instant demo
        res_demo = subprocess.run(
            [sys.executable, "tzero/tzero_v3.py", "demo"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        self.assertEqual(res_demo.returncode, 0)
        self.assertIn("LIVE INSTANT DEMONSTRATION", res_demo.stdout)
        self.assertIn("AST Token Reduction", res_demo.stdout)

        # 7. 'tzero check-arch' should run architecture live audit
        res_arch = subprocess.run(
            [sys.executable, "tzero/tzero_v3.py", "check-arch"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        self.assertEqual(res_arch.returncode, 0)
        self.assertIn("T-ZERO ARCH-AUDIT PASS", res_arch.stdout)

        # Helper: ephemeral real Ed25519 Pro license env for testing Pro-gated CLI commands
        from tzero.tzero_license import generate_ed25519_keypair, issue_signed_license
        _priv_hex, _pub_hex = generate_ed25519_keypair()
        _pro_token = issue_signed_license(
            {
                "tier": "team",
                "org": "CI Test Suite",
                "seats": 3,
                "expires_at": "2035-01-01T00:00:00Z",
            },
            _priv_hex,
        )
        _pro_env = dict(os.environ)
        _pro_env["TZERO_LICENSE_KEY"] = _pro_token
        _pro_env["TZERO_LICENSE_PUBLIC_KEY"] = _pub_hex

        # 8. 'tzero contracts' should run public API contract guardian
        res_contracts = subprocess.run(
            [sys.executable, "tzero/tzero_v3.py", "contracts", "HEAD"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=_pro_env,
        )
        self.assertEqual(res_contracts.returncode, 0)
        self.assertIn("T-ZERO CONTRACT GUARDIAN", res_contracts.stdout)

        # 9. 'tzero debt' should run code health and technical debt index
        res_debt = subprocess.run(
            [sys.executable, "tzero/tzero_v3.py", "debt", "tests/test_cli.py"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        self.assertEqual(res_debt.returncode, 0)
        self.assertIn("T-Zero Code Health & Technical Debt Index", res_debt.stdout)

        # 10. 'tzero budget' should run context budget optimizer and compression certifier
        res_budget = subprocess.run(
            [sys.executable, "tzero/tzero_v3.py", "budget", "tests/test_cli.py", "--target-tokens", "5000"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=_pro_env,
        )
        self.assertEqual(res_budget.returncode, 0)
        self.assertIn("T-Zero Context Budget & Compression Certificate", res_budget.stdout)

        # 11. 'tzero golden' should generate golden baseline
        res_golden = subprocess.run(
            [sys.executable, "tzero/tzero_v3.py", "golden", "generate"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=_pro_env,
        )
        self.assertEqual(res_golden.returncode, 0)
        self.assertIn("T-ZERO GOLDEN ENGINE", res_golden.stdout)

    def test_export_repomap_stdout_dash(self):
        import tempfile
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "mod.py"), "w", encoding="utf-8") as fh:
                fh.write("def hello_world() -> str:\n    return 'ok'\n")
            res = subprocess.run(
                [sys.executable, os.path.join(root_dir, "tzero", "tzero_v3.py"), "--export-repomap", "-", "--dir", tmp],
                cwd=tmp,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace"
            )
            self.assertEqual(res.returncode, 0)
            self.assertIn("hello_world", res.stdout)
            self.assertFalse(os.path.exists(os.path.join(tmp, "-")))


    def test_offline_context_includes_csharp_properties_and_multiline_methods(self):
        import site
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "workspace"
            workspace.mkdir()
            (workspace / "PanelViewModel.cs").write_text("""namespace Example;
public class PanelViewModel
{
    public string Title { get; set; }
    public void Open(
        string path,
        bool readOnly)
    {
        LoadInternal(path, readOnly);
    }
}
""", encoding="utf-8")
            output = root / "context.md"
            inherited = ("PATH", "SYSTEMROOT", "COMSPEC", "PYTHONPATH", "PYTHONHOME")
            env = {name: os.environ[name] for name in inherited if name in os.environ}
            env.update(HOME=str(root), USERPROFILE=str(root), TEMP=str(root), TMP=str(root),
                       TZERO_NO_AUTO_INSTALL="1")
            if site.ENABLE_USER_SITE:
                paths = [env.get("PYTHONPATH"), site.getusersitepackages()]
                env["PYTHONPATH"] = os.pathsep.join(path for path in paths if path)
            executable = Path(__file__).resolve().parents[1] / "tzero" / "tzero_v3.py"
            result = subprocess.run(
                [sys.executable, str(executable), "--context", str(workspace), "--output", str(output)],
                capture_output=True, text=True, timeout=30, env=env,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            context = output.read_text(encoding="utf-8")
            self.assertIn("public string Title { get; set; }", context)
            self.assertIn("bool readOnly)", context)
            self.assertNotIn("LoadInternal", context)

    def test_scan_json_format(self):
        import json
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "alpha.py"), "w", encoding="utf-8") as fh:
                fh.write(
                    "def process_items(items: list) -> int:\n"
                    "    total = 0\n"
                    "    for x in items:\n"
                    "        total += x * 2\n"
                    "    return total\n"
                )
            with open(os.path.join(tmp, "beta.ts"), "w", encoding="utf-8") as fh:
                fh.write(
                    "export function formatLabel(name: string): string {\n"
                    "    const cleaned = name.trim();\n"
                    "    return cleaned.toUpperCase();\n"
                    "}\n"
                )
            proc = subprocess.run(
                [sys.executable, "tzero/tzero_v3.py", "--scan", tmp, "--format", "json"],
                capture_output=True,
                text=True,
                check=True,
            )
            data = json.loads(proc.stdout)
            self.assertEqual(data["total_files"], 2)
            self.assertIn("tokenizer", data)
            self.assertGreater(data["raw_tokens"], 0)
            self.assertLessEqual(data["pruned_tokens"], data["raw_tokens"])
            self.assertIn("savings_pct", data)
            self.assertIsInstance(data["files"], list)
            self.assertEqual(len(data["files"]), 2)

    def test_tree_context_out_and_headless_radar(self):
        import json
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            sample = os.path.join(tmp, "mod.py")
            with open(sample, "w", encoding="utf-8") as fh:
                fh.write("def greet(name: str) -> str:\n    return 'hi ' + name\n")

            out_tree = os.path.join(tmp, "tree.md")
            r_tree = subprocess.run(
                [sys.executable, "tzero/tzero_v3.py", "--tree", tmp, "--out", out_tree],
                capture_output=True, text=True, check=True, timeout=15,
            )
            self.assertEqual(r_tree.returncode, 0)
            self.assertTrue(os.path.isfile(out_tree))

            out_ctx = os.path.join(tmp, "ctx.md")
            r_ctx = subprocess.run(
                [sys.executable, "tzero/tzero_v3.py", "--context", tmp, "--output", out_ctx],
                capture_output=True, text=True, check=True, timeout=15,
            )
            self.assertEqual(r_ctx.returncode, 0)
            self.assertTrue(os.path.isfile(out_ctx))

            r_radar = subprocess.run(
                [sys.executable, "tzero/tzero_v3.py", "radar", sample],
                capture_output=True, text=True, timeout=10,
            )
            self.assertNotEqual(r_radar.returncode, 0)
            self.assertIn("unrecognized arguments", r_radar.stderr)

            r_telemetry = subprocess.run(
                [sys.executable, "tzero/tzero_v3.py", "--telemetry", tmp, "--format", "json"],
                capture_output=True, text=True, check=True, timeout=15,
            )
            tel_data = json.loads(r_telemetry.stdout)
            self.assertIn("db_path", tel_data)
            self.assertIn("saved_tokens", tel_data)

            cli_help_cmds = [
                [sys.executable, "-m", "tzero.tzero_tui", "--help"],
                [sys.executable, "addmcp.py", "--help"],
                [sys.executable, "pc_fixer_mcp.py", "--help"],
            ]
            if os.path.isfile("tzero_gateway.py"):
                cli_help_cmds.append([sys.executable, "tzero_gateway.py", "--help"])
            for mod_cmd in cli_help_cmds:
                r_help = subprocess.run(mod_cmd, capture_output=True, text=True, check=True, timeout=10)
                self.assertIn("--help", r_help.stdout + r_help.stderr)


if __name__ == "__main__":
    unittest.main()
