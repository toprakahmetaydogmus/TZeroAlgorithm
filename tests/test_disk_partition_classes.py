# -*- coding: utf-8 -*-
"""Regression tests for the two distinct disk partition data classes."""

import unittest

import tzero.tzero_pc_fixer as fixer


class TestDiskPartitionClasses(unittest.TestCase):
    def test_disk_partition_health_keeps_byte_fields(self):
        self.assertTrue(hasattr(fixer.DiskPartitionHealth, "__dataclass_fields__"))
        fields = set(fixer.DiskPartitionHealth.__dataclass_fields__)
        self.assertTrue({"mount_point", "total_bytes", "used_bytes", "free_bytes", "percent_used"} <= fields)

    def test_disk_partition_status_keeps_gb_fields(self):
        fields = set(fixer.DiskPartitionStatus.__dataclass_fields__)
        self.assertTrue({"mount_point", "total_gb", "free_gb", "used_pct", "is_critical"} <= fields)
        self.assertIsNot(fixer.DiskPartitionHealth, fixer.DiskPartitionStatus)

    def test_inspect_disk_health_constructs_health_instances(self):
        engine = fixer.ExtendedSystemDiagnostics()
        partitions, issues = engine.inspect_disk_health()
        self.assertIsInstance(partitions, list)
        self.assertIsInstance(issues, list)
        for p in partitions:
            self.assertIsInstance(p, fixer.DiskPartitionHealth)

    def test_check_disk_partitions_health_constructs_status_instances(self):
        partitions = fixer.HardwareAndDiskSurgeon.check_disk_partitions_health()
        self.assertIsInstance(partitions, list)
        for p in partitions:
            self.assertIsInstance(p, fixer.DiskPartitionStatus)


if __name__ == "__main__":
    unittest.main()
