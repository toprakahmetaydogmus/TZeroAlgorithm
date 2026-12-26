# -*- coding: utf-8 -*-
"""Static audit: default core pipeline modules make no network imports."""

import pathlib
import re
import unittest

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
CORE_OFFLINE_MODULES = (
    "tzero/tzero_sec_ast.py",
    "tzero/tzero_paths.py",
    "tzero/tzero_benchmark.py",
    "tzero/tzero_cost.py",
    "tzero/tzero_packer.py",
    "tzero/tzero_polyglot.py",
    "tzero/tzero_security.py",
    "tzero/tzero_telemetry.py",
)

NETWORK_IMPORT_RE = re.compile(
    r"^\s*(?:import\s+(?:urllib\.request|requests|httpx|http\.client|socket)\b|"
    r"from\s+(?:urllib\.request|requests|httpx|http\.client|socket)\s+import)",
    re.MULTILINE,
)


class TestOfflineTelemetryAudit(unittest.TestCase):
    def test_core_modules_do_not_import_network_clients(self):
        for rel in CORE_OFFLINE_MODULES:
            text = (ROOT_DIR / rel).read_text(encoding="utf-8")
            # Docstrings may mention URLs; only actual import statements matter.
            self.assertIsNone(NETWORK_IMPORT_RE.search(text), f"{rel} imports a network client")

    def test_telemetry_module_contains_no_http_endpoint(self):
        text = (ROOT_DIR / "tzero/tzero_telemetry.py").read_text(encoding="utf-8")
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)
        self.assertIn("TZERO_TELEMETRY", text)

    def test_tzero_telemetry_disable_env_values(self):
        import os
        from unittest import mock
        from tzero import tzero_telemetry

        for value in ("0", "false", "off", "no", "FALSE"):
            with mock.patch.dict(os.environ, {"TZERO_TELEMETRY": value}):
                self.assertTrue(tzero_telemetry._is_telemetry_disabled(), value)
        for value in ("1", "true", ""):
            with mock.patch.dict(os.environ, {"TZERO_TELEMETRY": value}):
                self.assertFalse(tzero_telemetry._is_telemetry_disabled(), value)

    def test_audit_document_exists_and_lists_commands(self):
        doc = (ROOT_DIR / "docs" / "OFFLINE_TELEMETRY_AUDIT.md").read_text(encoding="utf-8")
        for needle in ("TZERO_TELEMETRY=0", "--token-diff", "tzero_benchmark", "measured", "tokenizer"):
            self.assertIn(needle, doc)


if __name__ == "__main__":
    unittest.main()
