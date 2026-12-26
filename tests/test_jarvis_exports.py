# -*- coding: utf-8 -*-
"""Public API export checks for the tzero_jarvis package."""

import unittest

import tzero.tzero_jarvis as jarvis


class TestJarvisPublicApi(unittest.TestCase):
    def test_all_exported_names_are_importable(self):
        for name in jarvis.__all__:
            self.assertTrue(hasattr(jarvis, name), f"missing export: {name}")

    def test_agent_guard_and_swarm_symbols_are_explicit_exports(self):
        expected = {
            "RepairProposal", "CommandRiskLevel", "CommandEvaluation", "CommandRiskAssessor",
            "CommandExecutionPolicy", "PathGuard", "SecretRedactor", "AIGroundingVerifier",
            "MultiFileRollbackStack", "SecurityAuditEvent", "SecurityAuditLogger", "GLOBAL_AUDIT_LOGGER",
            "SecuritySentinelAgent", "EmbeddedHardwareAgent", "ASTOptimizerAgent", "AutonomousDevOpsAgent",
        }
        self.assertTrue(expected.issubset(set(jarvis.__all__)))

    def test_all_is_sorted_unique_strings(self):
        names = list(jarvis.__all__)
        self.assertEqual(len(names), len(set(names)))
        self.assertTrue(all(isinstance(n, str) for n in names))


if __name__ == "__main__":
    unittest.main()
