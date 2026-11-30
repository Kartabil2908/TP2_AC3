import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gem5"))

from run_tp2_matrix import extract_measurements, parse_stats, percent_change
from stats_metrics import core_ipcs, measurements


class Gem5RunnerTests(unittest.TestCase):
    def test_gem5_v24_aligned_end_marker_is_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stats.txt"
            path.write_text("---------- Begin Simulation Statistics ----------\n"
                            "simSeconds 0.1\n"
                            "---------- End Simulation Statistics   ----------\n", encoding="utf-8")
            self.assertEqual(parse_stats(path)["simSeconds"], 0.1)

    def test_single_core_scalar_stat_name_supported(self):
        self.assertEqual(core_ipcs({"system.cpu.ipc": 1.25}), {"system.cpu.ipc": 1.25})

    def test_zero_misses_inferred_only_from_complete_hit_count(self):
        stats = {"simSeconds": 0.1, "system.cpu0.ipc": 1.0,
                 "system.l2.overallAccesses::total": 20.0,
                 "system.l2.overallHits::total": 20.0}
        self.assertEqual(measurements(stats)["l2_misses"], 0.0)
        stats["system.l2.overallHits::total"] = 19.0
        with self.assertRaisesRegex(RuntimeError, "Missing"):
            measurements(stats)

    def test_exact_tick_time_preferred_to_rounded_seconds(self):
        result = measurements({"simSeconds": 0.000001, "simTicks": 1200000,
                               "simFreq": 1000000000000, "system.cpu0.ipc": 1.0,
                               "system.l2.overallAccesses::total": 2.0,
                               "system.l2.overallMisses::total": 1.0})
        self.assertEqual(result["sim_seconds"], 0.0000012)

    def test_active_switched_cpus_selected_without_thread_duplicates(self):
        values = core_ipcs({"system.cpu0.ipc": 0.1,
                            "system.switch_cpus0.ipc": 1.0,
                            "system.switch_cpus1.ipc": 3.0,
                            "system.switch_cpus0.commitStats0.ipc": 99.0})
        self.assertEqual(list(values.values()), [1.0, 3.0])

    def test_impossible_miss_counts_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "between"):
            measurements({"simSeconds": 1, "system.cpu0.ipc": 1,
                          "system.l2.overallAccesses::total": 2,
                          "system.l2.overallMisses::total": 3})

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
