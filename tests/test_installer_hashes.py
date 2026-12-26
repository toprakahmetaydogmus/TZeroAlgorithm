# -*- coding: utf-8 -*-
"""Offline tests for scripts/sync_installer_hashes.py."""

import json
import pathlib
import tempfile
import unittest
from unittest import mock

from scripts import sync_installer_hashes as sync


class TestInstallerHashSync(unittest.TestCase):
    def _make_tree(self, root: pathlib.Path) -> None:
        winget = root / "installers" / "winget" / "manifests" / "s" / "SiberAkademi" / "TZero" / "1.2.3"
        winget.mkdir(parents=True)
        (winget / "SiberAkademi.TZero.installer.yaml").write_text(
            "Installers:\n  - InstallerSha256: " + "A" * 64 + "\n", encoding="utf-8"
        )
        scoop = root / "installers" / "scoop"
        scoop.mkdir(parents=True)
        (scoop / "tzero.json").write_text(
            json.dumps({
                "version": "1.2.3",
                "architecture": {
                    "64bit": {
                        "url": "https://example.invalid/v0.0.1/TZeroAlgorithm.exe",
                        "hash": "0" * 64,
                    }
                },
            }),
            encoding="utf-8",
        )
        (root / "Formula").mkdir()
        (root / "Formula" / "tzero.rb").write_text(
            'class Tzero < Formula\n  sha256 "' + "0" * 64 + '"\nend\n', encoding="utf-8"
        )

    def test_sync_updates_stale_hashes_and_check_passes_afterwards(self):
        digests = {
            "TZero-v1.2.3-Windows-x64.zip": "ab" * 32,
            "TZeroAlgorithm.exe": "cd" * 32,
            "tzero_mcp-1.2.3.tar.gz": "ef" * 32,
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._make_tree(root)

            with mock.patch.object(sync, "ROOT_DIR", root):
                notes = sync.sync_installer_hashes("1.2.3", digests, check_only=False)
            self.assertEqual(len(notes), 3)
            self.assertTrue(all(note.startswith("UPDATED") for note in notes))

            winget_text = (root / "installers/winget/manifests/s/SiberAkademi/TZero/1.2.3/SiberAkademi.TZero.installer.yaml").read_text(encoding="utf-8")
            self.assertIn(("AB" * 32), winget_text)

            scoop = json.loads((root / "installers/scoop/tzero.json").read_text(encoding="utf-8"))
            self.assertEqual(scoop["architecture"]["64bit"]["hash"], "cd" * 32)
            self.assertIn("/v1.2.3/TZeroAlgorithm.exe", scoop["architecture"]["64bit"]["url"])

            formula_text = (root / "Formula/tzero.rb").read_text(encoding="utf-8")
            self.assertIn('sha256 "' + ("ef" * 32) + '"', formula_text)

            with mock.patch.object(sync, "ROOT_DIR", root):
                notes_after = sync.sync_installer_hashes("1.2.3", digests, check_only=True)
            self.assertTrue(all(note.startswith("OK") for note in notes_after))

    def test_scoop_url_is_refreshed_when_hash_matches_but_url_is_stale(self):
        digests = {
            "TZero-v1.2.3-Windows-x64.zip": "ab" * 32,
            "TZeroAlgorithm.exe": "cd" * 32,
            "tzero_mcp-1.2.3.tar.gz": "ef" * 32,
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._make_tree(root)
            scoop = root / "installers/scoop/tzero.json"
            data = json.loads(scoop.read_text(encoding="utf-8"))
            data["architecture"]["64bit"]["hash"] = "cd" * 32  # hash fresh, URL stale
            scoop.write_text(json.dumps(data), encoding="utf-8")

            with mock.patch.object(sync, "ROOT_DIR", root):
                notes = sync.sync_installer_hashes("1.2.3", digests, check_only=False)
            self.assertTrue(any(n.startswith("UPDATED") and "scoop" in n for n in notes))
            updated = json.loads(scoop.read_text(encoding="utf-8"))
            self.assertIn("/v1.2.3/TZeroAlgorithm.exe", updated["architecture"]["64bit"]["url"])

    def test_main_returns_1_when_check_finds_stale_entries(self):
        with mock.patch.object(sync, "fetch_release_digests", return_value={}), \
             mock.patch.object(sync, "sync_installer_hashes", return_value=["UPDATED Formula/tzero.rb"]):
            self.assertEqual(sync.main(["--version", "1.2.3", "--check"]), 1)

    def test_main_returns_0_when_check_is_clean(self):
        with mock.patch.object(sync, "fetch_release_digests", return_value={}), \
             mock.patch.object(sync, "sync_installer_hashes", return_value=["OK      Formula/tzero.rb"]):
            self.assertEqual(sync.main(["--version", "1.2.3", "--check"]), 0)

    def test_main_returns_2_when_github_lookup_fails(self):
        with mock.patch.object(sync, "fetch_release_digests", side_effect=RuntimeError("gh missing")):
            self.assertEqual(sync.main(["--version", "1.2.3"]), 2)


if __name__ == "__main__":
    unittest.main()
