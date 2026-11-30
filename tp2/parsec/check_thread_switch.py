#!/usr/bin/env python3
"""Integration regression for cloned process VM/TLS across an Atomic/O3 switch."""
import argparse
import json
from pathlib import Path
import re
import resource
import subprocess
from prepare_parsec import sha256


def main():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    parser = argparse.ArgumentParser()
    parser.add_argument("--gem5-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    root = args.output_dir.resolve()
    root.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).with_name("thread_switch_check.c")
    for variant in ("native", "gem5"):
        command = ["gcc", "-std=c11", "-O2", "-static", "-pthread", str(source), "-o", str(root / variant)]
        if variant == "gem5":
            command += ["-DTP2_GEM5", "-I" + str(args.gem5_root / "include"),
                        str(args.gem5_root / "util/m5/build/x86/out/libm5.a")]
        subprocess.run(command, check=True)
    native = subprocess.check_output([str(root / "native")], text=True)
    settings = {"executable": str(root / "gem5"), "arguments": [], "cwd": str(root),
                "environment": ["GLIBC_TUNABLES=glibc.pthread.rseq=0"],
                "threads": 2, "cores": 4, "control_cpu": 1,
                "warmup_insts": 100000, "roi_insts": 300000}
    path = root / "workload.json"
    path.write_text(json.dumps(settings, indent=2) + "\n")
    config = Path(__file__).resolve().parent.parent / "gem5/se_parsec_roi.py"
    binary = args.gem5_root / "build/X86/gem5.opt"
    command = [str(binary), "--outdir=" + str(root), str(config),
               "--validate-thread-switch", "--workload-json=" + str(path)]
    with (root / "run.log").open("w") as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=180)
    match = re.search(r"^THREAD_TLS_CHECK (\d+) (\d+)$", (root / "run.log").read_text(), re.MULTILINE)
    if not match or match.group(0) != native.strip():
        raise RuntimeError("Thread-local or shared-memory state changed across CPU switches")
    result = {"passed": True, "native_output": native.strip(), "gem5_output": match.group(0),
              "gem5_binary_sha256": sha256(binary), "source_sha256": sha256(source),
              "validated": "two real pthread children, TLS, shared results, barrier, joins, Atomic/O3"}
    (root / "check.json").write_text(json.dumps(result, indent=2) + "\n")
    print("THREAD SWITCH INTEGRATION PASS", flush=True)


if __name__ == "__main__":
    main()
