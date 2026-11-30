#!/usr/bin/env python3
"""Validate cross-core evictions, FIFO overwrites and shadow tag matches."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from run_tp2_matrix import extract_measurements, file_sha256, parse_stats
from run_tp2_workloads import validate_gem5


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gem5-root", type=Path, required=True)
    parser.add_argument("--gem5-bin", type=Path, required=True)
    parser.add_argument("--benchmark", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--warmup-insts", type=int, default=100000)
    parser.add_argument("--roi-insts", type=int, default=300000)
    args = parser.parse_args()
    if min(args.repetitions, args.warmup_insts, args.roi_insts) <= 0:
        parser.error("Counts must be positive")
    validate_gem5(args.gem5_root, args.gem5_bin)
    if not args.benchmark.is_file():
        parser.error("The controlled-collision benchmark must be compiled")
    config = Path(__file__).with_name("se_collision_roi.py")
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    provenance = {
        "gem5_revision": subprocess.check_output(["git", "-C", str(args.gem5_root), "rev-parse", "HEAD"], text=True).strip(),
        "gem5_binary_sha256": file_sha256(args.gem5_bin),
        "benchmark_sha256": file_sha256(args.benchmark), "config_sha256": file_sha256(config),
    }
    evidence = {"evaluation_scope": "controlled LLC-set conflict diagnostic, instrumentation only", "runs": []}
    for repetition in range(1, args.repetitions + 1):
        for policy in ("lru", "treasure_lru"):
            print(f"Controlled collision: repetition {repetition}/{args.repetitions}, {policy}", flush=True)
            destination = output / f"rep{repetition}" / policy
            destination.mkdir(parents=True)
            command = [str(args.gem5_bin.resolve()), f"--outdir={destination}", str(config),
                       f"--benchmark={args.benchmark.resolve()}", f"--warmup-insts={args.warmup_insts}",
                       f"--roi-insts={args.roi_insts}"]
            if policy == "treasure_lru":
                command.append("--treasure-lru")
            process = subprocess.run(command, cwd=args.gem5_root, capture_output=True, text=True)
            (destination / "run.log").write_text("Command: " + json.dumps(command) + "\n\n" +
                                                  process.stdout + process.stderr, encoding="utf-8")
            if process.returncode:
                raise RuntimeError(f"gem5 failed with status {process.returncode}: {destination / 'run.log'}")
            roi = json.loads((destination / "roi.json").read_text())
            if not roi["completed"] or not args.roi_insts <= roi["roi_insts_actual"][0] < args.roi_insts + 16:
                raise RuntimeError("Controlled ROI did not complete")
            stats = parse_stats(destination / "stats.txt")
            measured = extract_measurements(stats)
            if policy == "treasure_lru":
                prefix = "system.l2.replacement_policy."
                for name in ("crossDomainEvictions", "bufferInsertions", "bufferOverwrites", "candidateHits"):
                    if stats[prefix + name] <= 0:
                        raise RuntimeError("The controlled diagnostic did not exercise " + name)
                if stats[prefix + "unknownDomainMissChecks"] != 0:
                    raise RuntimeError("Unclassified demand requests in the controlled diagnostic")
            (destination / "measurements.json").write_text(json.dumps(measured, indent=2) + "\n")
            evidence["runs"].append({"suite": "Autoral", "name": "controlled_collision",
                                      "profile": "controlled physical LLC-set conflict", "threads": 2,
                                      "repetition": repetition, "policy": policy,
                                      "stats": str((destination / "stats.txt").relative_to(output)),
                                      "roi": str((destination / "roi.json").relative_to(output)),
                                      "provenance": provenance})
            (output / "runs.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print("CONTROLLED COLLISION PASSED:", output, flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print("error:", error, file=sys.stderr)
        raise SystemExit(1)
