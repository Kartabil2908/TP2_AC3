#!/usr/bin/env python3
"""Run complete native simsmall inputs before any gem5 measurement."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from prepare_parsec import sha256


def workloads(root, output):
    environment = ["OMP_NUM_THREADS=2", "OMP_DYNAMIC=FALSE", "OMP_WAIT_POLICY=PASSIVE",
                   "GOMP_SPINCOUNT=0", "GLIBC_TUNABLES=glibc.pthread.rseq=0", "LC_ALL=C", "TP2_GEM5_RUN=1"]
    common = {"threads": 2, "cores": 4, "control_cpu": 1,
              "warmup_insts": 100000, "roi_insts": 300000,
              "environment": environment, "input_size": "simsmall"}
    x264_args = ["--quiet", "--qp", "0", "--frames", "2", "--partitions", "b8x8,i4x4", "--ref", "5",
                 "--direct", "auto", "--b-pyramid", "--weightb", "--mixed-refs",
                 "--no-fast-pskip", "--me", "umh", "--subme", "7", "--analyse",
                 "b8x8,i4x4", "--threads", "2", "-o", "eledream.264",
                 str(root / "inputs/x264/simsmall/eledream_640x360_8.y4m")]
    return [{**common, "name": name, "executable": str(root / "build/gem5" / name / name),
             "input_size": "simsmall, first 2 frames, lossless QP=0" if name == "x264" else "simsmall",
             "preparation_cpu": 2 if name == "x264" else 1,
             "preparation_worker_insts": 1000000 if name == "x264" else 1000,
             "arguments": arguments, "cwd": str(output / name)}
            for name, arguments in (("x264", x264_args), ("freqmine", [
                str(root / "inputs/freqmine/simsmall/kosarak_250k.dat"), "220"]))]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    root, output = args.root.resolve(), args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    settings = workloads(root, output)
    validation = []
    for workload in settings:
        folder = Path(workload["cwd"])
        folder.mkdir()
        env = os.environ.copy()
        env.update(item.split("=", 1) for item in workload["environment"] if not item.startswith("TP2_GEM5_RUN="))
        env.pop("TP2_GEM5_RUN", None)
        command = [str(root / "build/native" / workload["name"] / workload["name"])] + workload["arguments"]
        start = time.monotonic()
        completed = subprocess.run(command, cwd=folder, env=env, capture_output=True,
                                   text=True, timeout=300)
        (folder / "run.log").write_text("COMMAND " + json.dumps(command) + "\n" + completed.stdout + completed.stderr)
        if completed.returncode != 0 or "[TP2 PARSEC] ROI end" not in completed.stdout:
            raise RuntimeError("Native validation failed: " + workload["name"])
        info = {"name": workload["name"], "returncode": completed.returncode,
                "wall_seconds": time.monotonic()-start, "command": command,
                "binary_sha256": sha256(command[0]),
                "roi_begin_and_end": True, "requested_workers": 2}
        bitstream = folder / "eledream.264"
        if bitstream.exists():
            info["output_bytes"] = bitstream.stat().st_size
            info["output_sha256"] = hashlib.sha256(bitstream.read_bytes()).hexdigest()
        validation.append(info)
        print("NATIVE PASS " + workload["name"], flush=True)
        # Pilot only: use its own output directory to avoid native file reuse.
        workload["cwd"] = str(folder / "gem5-pilot")
        Path(workload["cwd"]).mkdir()
        (folder / "workload.json").write_text(json.dumps(workload, indent=2) + "\n")
    (output / "validation.json").write_text(json.dumps(validation, indent=2) + "\n")


if __name__ == "__main__":
    main()
