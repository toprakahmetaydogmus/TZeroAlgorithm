# -*- coding: utf-8 -*-
"""Regression tests for pc_fixer_rollback destructiveHint annotation & pre-rollback backup."""

import os
import tempfile
import unittest

from tzero.tzero_fixer.mcp_server import PCFixerMcpServer
from tzero.tzero_fixer.orchestrator import FixerOrchestrator


class TestPcFixerRollbackSecurity(unittest.TestCase):
    def test_pc_fixer_rollback_marked_destructive(self):
        tools = {t["name"]: t for t in PCFixerMcpServer.TOOLS}
        self.assertIn("pc_fixer_rollback", tools)
        ann = tools["pc_fixer_rollback"].get("annotations", {})
        self.assertIs(ann.get("readOnlyHint"), False)
        self.assertIs(ann.get("destructiveHint"), True)

    def test_rollback_saves_pre_rollback_backup_before_overwriting(self):
        with tempfile.TemporaryDirectory() as ws:
            target = os.path.join(ws, "app.py")
            with open(target, "w", encoding="utf-8") as fh:
                fh.write("v1 = 'original'\n")

            manifest = FixerOrchestrator.create_transaction_backup(ws, {target})
            # Simulate a newer edit made after the fix
            with open(target, "w", encoding="utf-8") as fh:
                fh.write("v2 = 'newer_user_edit'\n")

            ok = FixerOrchestrator.rollback_transaction(ws, manifest.transaction_id)
            self.assertTrue(ok)

            # Original file restored
            with open(target, "r", encoding="utf-8") as fh:
                self.assertEqual(fh.read(), "v1 = 'original'\n")

            # Pre-rollback backup preserves the newer edit
            tx_dir = os.path.join(ws, FixerOrchestrator.BACKUP_ROOT, manifest.transaction_id)
            pre_dirs = [d for d in os.listdir(tx_dir) if d.startswith("pre_rollback_")]
            self.assertEqual(len(pre_dirs), 1)
            saved_files = os.listdir(os.path.join(tx_dir, pre_dirs[0]))
            self.assertEqual(len(saved_files), 1)
            with open(os.path.join(tx_dir, pre_dirs[0], saved_files[0]), "r", encoding="utf-8") as fh:
                self.assertEqual(fh.read(), "v2 = 'newer_user_edit'\n")


if __name__ == "__main__":
    unittest.main()
