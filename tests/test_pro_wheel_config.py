# -*- coding: utf-8 -*-
"""Regression guard for the tzero-pro wheel build (PyPI `pip install tzero-pro`).

Issue: tzero-pro 12.4.5 was published as CPython-3.12-only wheels, so
`pip install tzero-pro` failed on Python 3.13/3.14 with
"Could not find a version that satisfies the requirement tzero-pro".
The fix builds one abi3 (3.11+) wheel per platform and publishes on `v*` tags.
"""

import pathlib
import re
import tomllib
import unittest

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
GUARD_CARGO = ROOT / "crates" / "tzero-guard" / "Cargo.toml"
GUARD_PYPROJECT = ROOT / "crates" / "tzero-guard" / "pyproject.toml"
RELEASE_PRO = ROOT / ".github" / "workflows" / "release-pro.yml"


class TestProWheelConfig(unittest.TestCase):
    def test_guard_crate_enables_abi3_for_python_311_plus(self):
        cargo = tomllib.loads(GUARD_CARGO.read_text(encoding="utf-8"))
        pyo3 = cargo["dependencies"]["pyo3"]
        features = pyo3.get("features", [])
        self.assertIn("extension-module", features)
        self.assertIn("abi3-py311", features)

    def test_guard_versions_match_canonical_core_version(self):
        import tzero

        cargo = tomllib.loads(GUARD_CARGO.read_text(encoding="utf-8"))
        pyproject = tomllib.loads(GUARD_PYPROJECT.read_text(encoding="utf-8"))
        self.assertEqual(cargo["package"]["version"], tzero.__version__)
        self.assertEqual(pyproject["project"]["version"], tzero.__version__)

    def test_guard_requires_python_311_plus(self):
        pyproject = tomllib.loads(GUARD_PYPROJECT.read_text(encoding="utf-8"))
        self.assertEqual(pyproject["project"]["requires-python"], ">=3.11")
        self.assertEqual(pyproject["project"]["name"], "tzero-pro")

    def test_release_pro_triggers_on_version_tags(self):
        text = RELEASE_PRO.read_text(encoding="utf-8")
        if yaml:
            data = yaml.safe_load(text)
            # PyYAML parses the bare key "on" as boolean True.
            triggers = data.get("on", data.get(True, {}))
            tags = triggers.get("push", {}).get("tags", [])
            self.assertIn("v*", tags)
            self.assertIn("pro-v*", tags)
        else:
            self.assertIn("- 'v*'", text)

    def test_npm_pro_version_is_not_hardcoded(self):
        text = RELEASE_PRO.read_text(encoding="utf-8")
        self.assertNotIn('"version": "12.4.4"', text)
        self.assertIn("tzero-guard/pyproject.toml", text)

    def test_build_step_uses_maturin_with_python_feature(self):
        text = RELEASE_PRO.read_text(encoding="utf-8")
        self.assertIn("maturin build --release --features python --strip", text)

    def test_sync_metadata_includes_guard_crates(self):
        source = (ROOT / "scripts" / "sync_release_metadata.py").read_text(encoding="utf-8")
        for needle in ("crates/tzero-guard/Cargo.toml", "crates/tzero-guard/pyproject.toml"):
            self.assertIn(needle, source)
        self.assertTrue(re.search(r"guard_cargo", source))


if __name__ == "__main__":
    unittest.main()
