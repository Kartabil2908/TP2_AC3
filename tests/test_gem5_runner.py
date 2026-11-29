import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gem5"))

from run_tp2_matrix import extract_measurements, parse_stats, percent_change


class Gem5RunnerTests(unittest.TestCase):
    def test_parse_stats_uses_last_complete_block(self):
        contents = (
            "---------- Begin Simulation Statistics ----------\n"
            "simSeconds 1\n"
            "---------- End Simulation Statistics ----------\n"
            "---------- Begin Simulation Statistics ----------\n"
            "simSeconds 2\n"
            "system.l2.overallMisses::total 12 # LLC misses\n"
            "---------- End Simulation Statistics ----------\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            stats_path = Path(directory) / "stats.txt"
            stats_path.write_text(contents, encoding="utf-8")
            stats = parse_stats(stats_path)

        self.assertEqual(stats["simSeconds"], 2.0)
        self.assertEqual(stats["system.l2.overallMisses::total"], 12.0)

    def test_extract_measurements_calculates_llc_miss_rate(self):
        measurements = extract_measurements(
            {
                "simSeconds": 0.25,
                "system.cpu0.ipc": 1.0,
                "system.cpu1.ipc": 3.0,
                "system.l2.overallAccesses::total": 100.0,
                "system.l2.overallMisses::total": 20.0,
            }
        )

        self.assertEqual(measurements["ipc_average"], 2.0)
        self.assertEqual(measurements["l2_miss_rate"], 0.2)

    def test_percent_change_handles_zero_baseline(self):
        self.assertIsNone(percent_change(0.0, 4.0))
        self.assertEqual(percent_change(4.0, 5.0), 25.0)

    def test_extract_measurements_rejects_zero_accesses(self):
        with self.assertRaisesRegex(RuntimeError, "access count is zero"):
            extract_measurements(
                {
                    "simSeconds": 0.25,
                    "system.cpu0.ipc": 1.0,
                    "system.cpu1.ipc": 3.0,
                    "system.l2.overallAccesses::total": 0.0,
                    "system.l2.overallMisses::total": 0.0,
                }
            )


if __name__ == "__main__":
    unittest.main()
