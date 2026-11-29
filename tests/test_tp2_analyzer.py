import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gem5"))

from analyze_tp2_runs import find_ipcs, measurements, percent_change


class Tp2AnalyzerTests(unittest.TestCase):
    def test_find_ipcs_uses_all_cpu_stats(self):
        stats = {
            "system.cpu0.ipc": 1.0,
            "system.cpu1.ipc": 3.0,
            "system.cpu0.numCycles": 99.0,
        }
        self.assertEqual(find_ipcs(stats), 2.0)

    def test_measurements_calculates_miss_rate_and_time(self):
        stats = {
            "simSeconds": 0.125,
            "system.cpu0.ipc": 1.0,
            "system.cpu1.ipc": 3.0,
            "system.l2.overallAccesses::total": 50.0,
            "system.l2.overallMisses::total": 10.0,
        }
        result = measurements(stats)
        self.assertEqual(result["ipc"], 2.0)
        self.assertEqual(result["l2_miss_rate"], 0.2)
        self.assertEqual(result["sim_seconds"], 0.125)

    def test_measurements_reject_zero_l2_accesses(self):
        with self.assertRaisesRegex(RuntimeError, "access count is zero"):
            measurements(
                {
                    "simSeconds": 0.125,
                    "system.cpu0.ipc": 1.0,
                    "system.l2.overallAccesses::total": 0.0,
                    "system.l2.overallMisses::total": 0.0,
                }
            )

    def test_percent_change(self):
        self.assertEqual(percent_change(100.0, 80.0), -20.0)
        self.assertIsNone(percent_change(0.0, 1.0))


if __name__ == "__main__":
    unittest.main()
