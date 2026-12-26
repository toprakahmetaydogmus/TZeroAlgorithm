# -*- coding: utf-8 -*-
"""Guard against stale counts, registry metadata and documentation drift."""

import json
import pathlib
import tomllib
import unittest

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent


class TestClaimsConsistency(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")
        cls.server = json.loads((ROOT_DIR / "server.json").read_text(encoding="utf-8"))
        cls.glama = json.loads((ROOT_DIR / "glama.json").read_text(encoding="utf-8"))
        cls.npm = json.loads((ROOT_DIR / "installers" / "npm" / "package.json").read_text(encoding="utf-8"))
        cls.version = tomllib.loads((ROOT_DIR / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]

    def test_readme_uses_current_tool_and_test_counts(self):
        self.assertNotIn("13-tool", self.readme)
        self.assertNotIn("13-Tool", self.readme)
        self.assertNotIn("21 Canonical", self.readme)
        self.assertNotIn("631 automated", self.readme)
        self.assertNotIn("628 test", self.readme)
        self.assertIn("22 Canonical MCP Tools", self.readme)
        self.assertIn("22 canonical MCP tools", self.readme)

    def test_readme_has_no_stale_anchor_or_init_claim(self):
        self.assertNotIn("#the-21-canonical-mcp-tools", self.readme)
        self.assertNotIn("not yet released", self.readme)
        self.assertIn("tzero init --all", self.readme)

    def test_release_notes_exist_for_current_version(self):
        notes = ROOT_DIR / "docs" / "releases" / f"v{self.version}.md"
        self.assertTrue(notes.is_file(), f"Missing {notes}")
        text = notes.read_text(encoding="utf-8")
        self.assertIn("12.4.5", text)
        self.assertIn("pc_fixer_rollback", text)

    def test_server_json_declares_pypi_and_npm_packages(self):
        types = {pkg["registryType"]: pkg for pkg in self.server["packages"]}
        self.assertIn("pypi", types)
        self.assertIn("npm", types)
        self.assertEqual(types["npm"]["identifier"], "tzero-mcp")
        self.assertEqual(types["npm"]["runtimeHint"], "npx")
        for pkg in self.server["packages"]:
            self.assertEqual(pkg["version"], self.version)
            self.assertEqual(pkg["transport"]["type"], "stdio")
        self.assertTrue(self.server.get("websiteUrl", "").startswith("https://"))

    def test_npm_package_mcp_name_matches_server_name(self):
        self.assertEqual(self.npm.get("mcpName"), self.server["name"])

    def test_glama_categories_cover_supported_directory_verticals(self):
        cats = set(self.glama["categories"])
        expected = {"code-analysis", "developer-tools", "rag-systems", "security", "memory", "documentation", "vector-database"}
        self.assertTrue(expected.issubset(cats), f"Missing categories: {expected - cats}")
        self.assertEqual(cats, set(self.glama["categories"]), "Duplicate categories in glama.json")

    def test_readme_documents_category_fit(self):
        self.assertIn("MCP Directory Categories", self.readme)
        for slug in ("Code Analysis", "RAG", "Documentation", "Security", "Memory"):
            self.assertIn(slug, self.readme)

    def test_architecture_doc_exists_and_covers_measurement_rules(self):
        arch = (ROOT_DIR / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
        for needle in ("tzero_paths.py", "measured", "modeled", "tzero_benchmark.py", "tzero_mcp.py"):
            self.assertIn(needle, arch)

    def test_documented_test_counts_agree_across_files(self):
        import re

        def find(pattern, rel):
            text = (ROOT_DIR / rel).read_text(encoding="utf-8")
            m = re.search(pattern, text)
            self.assertIsNotNone(m, f"test count missing in {rel}")
            return m.group(1)

        counts = {
            "README.md": find(r"(\d+) automated tests", "README.md"),
            "llms.txt": find(r"\((\d+) tests", "llms.txt"),
            "AI_INSPECTION.md": find(r"\((\d+) tests", "AI_INSPECTION.md"),
            "GEMINI.md": find(r"\((\d+) Test", "GEMINI.md"),
            "docs/README.ja.md": find(r"tests-(\d+)%20passing", "docs/README.ja.md"),
            "docs/README.zh.md": find(r"tests-(\d+)%20passing", "docs/README.zh.md"),
        }
        self.assertEqual(len(set(counts.values())), 1, counts)


if __name__ == "__main__":
    unittest.main()
