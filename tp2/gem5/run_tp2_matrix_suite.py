#!/usr/bin/env python3
"""Run the available synthetic TP2 workloads and preserve each matched pair."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

CASES = (
    ("llc_resident", "LLC-resident", 64, 1024, 1, 16, 1024),
    ("sequential", "memory-intensive sequential", 256, 2048, 1, 16, 128),
    ("strided", "memory-intensive strided", 256, 2048, 16, 1, 128),
)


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
    for name in ("repetitions", "warmup_insts", "roi_insts"):
        if getattr(args, name) <= 0:
            parser.error(name + " must be positive")
    if not args.benchmark.is_file() or not args.gem5_bin.is_file():
        parser.error("The benchmark and gem5 executable must exist")
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    runner = Path(__file__).with_name("run_tp2_matrix.py")
    evidence = {
        "evaluation_scope": "instrumentation PoC, not a functional security buffer",
        "roi_definition": "CPU0 fixed instruction window after both O3 cores warm up",
        "execution_model": "two independent single-threaded processes, one per core",
        "external_suites": {"SPEC CPU 2017": "unavailable", "PARSEC 3.0": "unavailable"},
        "runs": [],
    }
    runs_file = output / "runs.json"
    runs_file.write_text(json.dumps(evidence, indent=2) + "\n")
    for name, profile, rows, columns, stride, interferer, loops in CASES:
        for repetition in range(1, args.repetitions + 1):
            destination = output / name / f"rep{repetition}"
            command = [
                sys.executable, str(runner), "--gem5-root", str(args.gem5_root.resolve()),
                "--gem5-bin", str(args.gem5_bin.resolve()), "--benchmark", str(args.benchmark.resolve()),
                "--output-dir", str(destination), "--rows", str(rows), "--columns", str(columns),
                "--stride", str(stride), "--interferer-stride", str(interferer), "--repeats", str(loops),
                "--warmup-insts", str(args.warmup_insts), "--roi-insts", str(args.roi_insts), "--work-markers",
            ]
            print(f"Running {name}, repetition {repetition}/{args.repetitions}", flush=True)
            log = output / f"{name}-rep{repetition}.log"
            with log.open("w", encoding="utf-8") as handle:
                status = subprocess.run(command, stdout=handle, stderr=subprocess.STDOUT).returncode
            if status:
                raise RuntimeError(f"Experiment failed with status {status}. See {log}")
            summary = json.loads((destination / "summary.json").read_text())
            for policy in ("lru", "treasure_lru"):
                evidence["runs"].append({
                    "suite": "Autoral", "name": name, "profile": profile,
                    "threads": 2, "repetition": repetition, "policy": policy,
                    "stats": str((destination / policy / "stats.txt").relative_to(output)),
                    "roi": str((destination / policy / "roi.json").relative_to(output)),
                    "provenance": summary["provenance"],
                })
            runs_file.write_text(json.dumps(evidence, indent=2) + "\n")
            print("Completed:", destination, flush=True)
    analyzer = Path(__file__).with_name("analyze_tp2_runs.py")
    subprocess.run([sys.executable, str(analyzer), "--runs-json", str(runs_file),
                    "--output-dir", str(output / "analysis")], check=True)
    print("EXPERIMENTOS CONCLUIDOS:", output, flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print("error:", error, file=sys.stderr)
        raise SystemExit(1)
