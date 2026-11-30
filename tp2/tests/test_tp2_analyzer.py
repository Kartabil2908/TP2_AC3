import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gem5"))

from analyze_tp2_runs import find_ipcs, measurements, percent_change, pair_runs, markdown_table, main


class Tp2AnalyzerTests(unittest.TestCase):
    def test_complete_analysis_preserves_repetitions_and_relative_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            runs = []
            for repetition in (1, 2):
                for policy in ("lru", "treasure_lru"):
                    stats = root / f"{policy}-{repetition}.txt"
                    stats.write_text(
                        "---------- Begin Simulation Statistics ----------\n"
                        "simSeconds 0.1\n"
                        f"system.cpu0.ipc {repetition}\n"
                        f"system.cpu1.ipc {repetition}\n"
                        "system.l2.overallAccesses::total 50\n"
                        "system.l2.overallMisses::total 0\n"
                        "---------- End Simulation Statistics ----------\n", encoding="utf-8")
                    runs.append(dict(suite="Test fixture", name="matrix", profile="unit-test",
                                     threads=2, repetition=repetition, policy=policy, stats=stats.name))
            manifest = root / "runs.json"
            manifest.write_text(json.dumps({"runs": runs}), encoding="utf-8")
            output = root / "analysis"
            with patch.object(sys, "argv", ["analyze", "--runs-json", str(manifest), "--output-dir", str(output)]):
                self.assertEqual(main(), 0)
            result = json.loads((output / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(len(result["rows"]), 2)
            self.assertEqual(result["aggregates"][0]["repetitions"], 2)
            self.assertEqual(result["aggregates"][0]["lru_ipc_mean"], 1.5)
            self.assertAlmostEqual(result["aggregates"][0]["lru_ipc_stdev"], 2 ** -0.5)
            self.assertIn("N/A", (output / "results.md").read_text(encoding="utf-8"))

    def test_thread_ipc_is_not_counted_twice(self):
        self.assertEqual(find_ipcs({"system.cpu0.ipc": 1.0,
                                   "system.cpu1.ipc": 3.0,
                                   "system.cpu0.commitStats0.ipc": 99.0}), 2.0)

    def test_repetitions_are_distinct_pairs(self):
        runs = [dict(suite="Autoral", name="matrix", profile="memory", threads=2,
                     repetition=repetition, policy=policy)
                for repetition in (1, 2) for policy in ("lru", "treasure_lru")]
        self.assertEqual(len(pair_runs(runs)), 2)
        with self.assertRaisesRegex(RuntimeError, "Duplicate"):
            pair_runs(runs + [runs[0]])

    def test_zero_denominator_is_formatted_as_not_applicable(self):
        row = dict(suite="Autoral", name="matrix", profile="memory", threads=2,
                   lru_ipc=1, treasure_ipc=1, ipc_delta=0,
                   lru_miss_rate=0, treasure_miss_rate=0, miss_delta=None,
                   lru_seconds=0.1, treasure_seconds=0.1, time_delta=0)
        self.assertIn("N/A", markdown_table([row]))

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
