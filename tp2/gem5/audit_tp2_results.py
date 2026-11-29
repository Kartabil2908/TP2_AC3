#!/usr/bin/env python3
"""Audit raw ROI statistics and hardware identity before publishing TP2 tables."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path

from analyze_tp2_runs import pair_runs
from stats_metrics import measurements, parse_stats


def hardware(config):
    system = config["system"]
    cpus = copy.deepcopy(system["cpu"])
    for cpu in cpus:
        cpu.pop("workload", None)
    llc = copy.deepcopy(system["l2"])
    llc.pop("replacement_policy", None)
    return {"cpu": cpus, "l2": llc,
            **{key: system[key] for key in ("clk_domain", "cache_line_size", "mem_ranges",
                                           "mem_mode", "mem_ctrl", "membus", "l2bus")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    root = args.results.resolve()
    runs = json.loads((root / "runs_complete.json").read_text(encoding="utf-8"))["runs"]
    pairs = pair_runs(runs)
    expected_cases = {"llc_resident", "sequential", "strided", "controlled_collision"}
    if args.repetitions <= 0 or len(runs) != 8 * args.repetitions or len(pairs) != 4 * args.repetitions:
        raise RuntimeError("Unexpected run count for four cases and the requested repetitions")
    if {key[1] for key, _ in pairs} != expected_cases:
        raise RuntimeError("The required experiment cases are missing")
    for case in expected_cases:
        if {key[-1] for key, _ in pairs if key[1] == case} != set(range(1, args.repetitions + 1)):
            raise RuntimeError("Repetitions are incomplete for " + case)
    hardware_hashes = set()
    binary_hashes = set()
    checked = []
    for key, policies in pairs:
        metrics = {}
        rois = {}
        inputs = {}
        for policy in ("lru", "treasure_lru"):
            run = policies[policy]
            binary_hashes.add(run["provenance"]["gem5_binary_sha256"])
            path = root / run["stats"]
            stats = parse_stats(path)
            metrics[policy] = measurements(stats)
            roi = json.loads((root / run["roi"]).read_text(encoding="utf-8"))
            rois[policy] = roi
            if not roi["completed"] or not roi["initialization_markers"]:
                raise RuntimeError("Incomplete ROI or missing initialization marker")
            if not roi["roi_insts_requested_cpu0"] <= roi["roi_insts_actual"][0] < roi["roi_insts_requested_cpu0"] + 16:
                raise RuntimeError("CPU0 instruction target was not reached")
            expected_seconds = (roi["roi_end_tick"] - roi["roi_start_tick"]) / stats["simFreq"]
            if not math.isclose(expected_seconds, metrics[policy]["sim_seconds"], abs_tol=1e-15):
                raise RuntimeError("Statistics include time outside the ROI")
            for index, actual in enumerate(roi["roi_insts_actual"]):
                if stats[f"system.cpu{index}.commitStats0.numInsts"] != actual:
                    raise RuntimeError("CPU instruction statistics disagree with ROI metadata")
            config = json.loads((path.parent / "config.json").read_text(encoding="utf-8"))
            inputs[policy] = [cpu["workload"] for cpu in config["system"]["cpu"]]
            expected_policy = "LRURP" if policy == "lru" else "TreasureLRURP"
            if config["system"]["l2"]["replacement_policy"]["type"] != expected_policy:
                raise RuntimeError("The recorded cache policy does not match the requested policy")
            fingerprint = hashlib.sha256(json.dumps(hardware(config), sort_keys=True).encode()).hexdigest()
            hardware_hashes.add(fingerprint)
            if policy == "treasure_lru":
                prefix = "system.l2.replacement_policy."
                if stats[prefix + "unknownDomainMissChecks"] != 0:
                    raise RuntimeError("Demand requestor classification is incomplete")
                if run["name"] == "controlled_collision":
                    if roi["llc_set_indices"] != [2016]:
                        raise RuntimeError("Controlled physical mapping is inconsistent")
                    if any(stats[prefix + field] <= 0 for field in
                           ("crossDomainEvictions", "bufferInsertions", "bufferOverwrites", "candidateHits")):
                        raise RuntimeError("Controlled diagnostic coverage is incomplete")
        if rois["lru"]["roi_insts_actual"] != rois["treasure_lru"]["roi_insts_actual"]:
            raise RuntimeError("The policies did not run matching instruction windows")
        if inputs["lru"] != inputs["treasure_lru"]:
            raise RuntimeError("The policies ran different software inputs")
        for item in ("benchmark_sha256", "config_sha256"):
            if policies["lru"]["provenance"][item] != policies["treasure_lru"]["provenance"][item]:
                raise RuntimeError("Paired input/configuration source hashes differ")
        if metrics["lru"] != metrics["treasure_lru"]:
            raise RuntimeError("The observational prototype changed effective simulated performance")
        checked.append({"case": key[1], "repetition": key[-1], "matched": True})
    if len(hardware_hashes) != 1 or len(binary_hashes) != 1:
        raise RuntimeError("Hardware or simulator binary changed between experiments")
    result = {"runs": len(runs), "matched_pairs": len(pairs), "cases": 4,
              "identical_hardware_except_llc_policy": True,
              "roi_times_and_instructions_verified": True,
              "simulator_binary_sha256": next(iter(binary_hashes)),
              "hardware_sha256": next(iter(hardware_hashes)), "pairs": checked,
              "scope": "instrumentation only; unknown-domain evictions remain separately counted"}
    destination = root / "audit.json"
    destination.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("AUDIT PASSED:", destination)


if __name__ == "__main__":
    main()
