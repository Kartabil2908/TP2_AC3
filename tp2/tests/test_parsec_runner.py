import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gem5"))
from run_tp2_parsec import validate_roi


class ParsecWindowTests(unittest.TestCase):
    def setUp(self):
        self.roi = {"completed": True, "control_cpu": 1, "roi_insts_requested": 300000,
                    "roi_insts_actual": [20000, 300003, 0, 0], "cores": 4,
                    "roi_start_tick": 1000000, "roi_end_tick": 101000000}
        self.stats = {"simSeconds": 0.0001, "simTicks": 100000000, "simFreq": 1e12,
                      "system.cpu0.ipc": 0.1, "system.cpu1.ipc": 1.5,
                      "system.l2.overallAccesses::total": 100,
                      "system.l2.overallMisses::total": 25,
                      **{f"system.cpu{i}.commitStats0.numInsts": count
                         for i, count in enumerate(self.roi["roi_insts_actual"])}}

    def test_aggregate_ipc_uses_simulated_time_and_all_retired_instructions(self):
        result = validate_roi(self.stats, self.roi)
        self.assertAlmostEqual(result["ipc_aggregate"], 320003/200000)
        self.assertAlmostEqual(result["ipc_per_provisioned_core"], 320003/800000)
        self.assertEqual(result["l2_miss_rate"], 0.25)

    def test_inactive_context_counters_may_be_omitted(self):
        del self.stats["system.cpu3.commitStats0.numInsts"]
        self.assertEqual(validate_roi(self.stats, self.roi)["instructions_per_core"][3], 0)

    def test_switch_uses_only_active_o3_retired_counters(self):
        self.roi["statistics_cpu_prefix"] = "switch_cpus"
        for index, count in enumerate(self.roi["roi_insts_actual"]):
            self.stats[f"system.switch_cpus{index}.commitStats0.numInsts"] = count
            self.stats[f"system.cpu{index}.commitStats0.numInsts"] = 900000000
        result = validate_roi(self.stats, self.roi)
        self.assertAlmostEqual(result["ipc_aggregate"], 320003/200000)

    def test_refuses_single_active_context(self):
        self.roi["roi_insts_actual"][0] = 0
        self.stats["system.cpu0.commitStats0.numInsts"] = 0
        with self.assertRaisesRegex(RuntimeError, "only one core"):
            validate_roi(self.stats, self.roi)

    def test_refuses_incomplete_window(self):
        self.roi["completed"] = False
        with self.assertRaisesRegex(RuntimeError, "Incomplete"):
            validate_roi(self.stats, self.roi)

    def test_refuses_retired_count_disagreement(self):
        self.stats["system.cpu1.commitStats0.numInsts"] += 1
        with self.assertRaisesRegex(RuntimeError, "differ"):
            validate_roi(self.stats, self.roi)

    def test_refuses_wrong_time_window(self):
        self.stats["simTicks"] += 1000000
        with self.assertRaisesRegex(RuntimeError, "outside"):
            validate_roi(self.stats, self.roi)

    def test_refuses_early_worker_stop(self):
        self.roi["roi_insts_actual"][1] = 299999
        with self.assertRaisesRegex(RuntimeError, "target"):
            validate_roi(self.stats, self.roi)


if __name__ == "__main__":
    unittest.main()
