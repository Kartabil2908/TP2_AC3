#!/usr/bin/env python3
"""Paired PARSEC simsmall O3 sampling with validated real clone threads."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import copy
import csv
import json
import math
from pathlib import Path
import subprocess
import sys
import time

from audit_tp2_results import hardware
from stats_metrics import measurements, parse_stats
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "parsec"))
from prepare_parsec import sha256
from validate_native import workloads

COUNTERS = ("crossDomainEvictions", "sameDomainEvictions", "bufferInsertions",
            "bufferOverwrites", "demandMissChecks", "candidateHits", "otherDomainMatches",
            "unknownDomainEvictions", "unknownDomainMissChecks")


def validate_roi(stats, roi):
    if not roi["completed"]:
        raise RuntimeError("Incomplete PARSEC measurement")
    control = roi["control_cpu"]
    actual = roi["roi_insts_actual"]
    if not roi["roi_insts_requested"] <= actual[control] < roi["roi_insts_requested"] + 16:
        raise RuntimeError("Worker instruction target was not reached")
    if sum(x > 0 for x in actual) < 2:
        raise RuntimeError("PARSEC measured only one core")
    for index, expected in enumerate(actual):
        prefix = roi.get("statistics_cpu_prefix", "cpu")
        observed = stats.get(f"system.{prefix}{index}.commitStats0.numInsts", 0)
        if observed != expected:
            raise RuntimeError("Raw instruction statistics differ from ROI metadata")
    seconds = (roi["roi_end_tick"] - roi["roi_start_tick"]) / stats["simFreq"]
    measured = measurements(stats)
    if not math.isclose(seconds, measured["sim_seconds"], abs_tol=1e-15):
        raise RuntimeError("Statistics contain time outside the measured window")
    # Use wall-clock simulated cycles, including idle cores. Avoid averaging
    # IPC counters whose denominators omit idle time or become NaN for idle CPUs.
    measured["ipc_aggregate"] = sum(actual) / (seconds * 2e9)
    measured["ipc_per_provisioned_core"] = measured["ipc_aggregate"] / roi["cores"]
    measured["instructions_per_core"] = actual
    return measured


def audit_runs(root, runs):
    checks = []
    fingerprints = set()
    for name in sorted({r["name"] for r in runs}):
        reps = sorted({r["repetition"] for r in runs if r["name"] == name})
        for repetition in reps:
            pair = {r["policy"]: r for r in runs if r["name"] == name and r["repetition"] == repetition}
            if set(pair) != {"lru", "treasure_lru"}:
                raise RuntimeError("Incomplete PARSEC policy pair")
            configs = {}
            inputs = {}
            metrics = {}
            for policy, run in pair.items():
                folder = root / run["directory"]
                config = json.loads((folder / "config.json").read_text())
                configs[policy] = hardware(config)
                if "switch_cpus" in config["system"]:
                    active_config = copy.deepcopy(config["system"]["switch_cpus"])
                    for cpu in active_config:
                        cpu.pop("workload", None)
                    configs[policy]["switch_cpus"] = active_config
                settings = json.loads((folder / "workload.json").read_text())
                settings.pop("cwd")  # separate output directories, same inputs
                inputs[policy] = settings
                expected = "LRURP" if policy == "lru" else "TreasureLRURP"
                if config["system"]["l2"]["replacement_policy"]["type"] != expected:
                    raise RuntimeError("Actual LLC policy differs from requested policy")
                active_config = config["system"].get("switch_cpus", config["system"]["cpu"])
                if any(cpu["type"] != "BaseO3CPU" for cpu in active_config) or any(
                        isa["type"] != "X86ISA" for cpu in config["system"]["cpu"] for isa in cpu["isa"]):
                    raise RuntimeError("Measurement must use O3")
                if any(cpu["workload"] != ["system.cpu0.workload"] for cpu in config["system"]["cpu"][1:]):
                    raise RuntimeError("PARSEC must use one process shared by all thread contexts")
                roi = json.loads((folder / "roi.json").read_text())
                metrics[policy] = validate_roi(parse_stats(folder / "stats.txt"), roi)
            if configs["lru"] != configs["treasure_lru"] or inputs["lru"] != inputs["treasure_lru"]:
                raise RuntimeError("Paired PARSEC hardware or software settings differ")
            if metrics["lru"] != metrics["treasure_lru"]:
                raise RuntimeError("Observational policy changed effective behavior")
            checks.append({"name": name, "repetition": repetition, "matched": True})
            fingerprints.add(json.dumps(configs["lru"], sort_keys=True))
    if len(fingerprints) != 1:
        raise RuntimeError("Hardware differs between the measured applications")
    return {"runs": len(runs), "matched_pairs": checks,
            "hardware_identical_across_cases": True,
            "actual_hardware_policies_roi_and_threads_verified": True,
            "scope": "short O3 windows from simsmall; tag instrumentation only"}


def summarize(root, runs):
    import statistics
    rows = []
    for name in sorted({r["name"] for r in runs}):
        for policy in ("lru", "treasure_lru"):
            samples = [r["measurements"] for r in runs if r["name"] == name and r["policy"] == policy]
            row = {"workload": name, "policy": policy, "repetitions": len(samples)}
            for field in ("ipc_aggregate", "ipc_per_provisioned_core", "l2_accesses", "l2_misses", "l2_miss_rate", "sim_seconds"):
                values = [sample[field] for sample in samples]
                row[field + "_mean"] = statistics.mean(values)
                row[field + "_stddev"] = statistics.stdev(values) if len(values) > 1 else None
            rows.append(row)
    (root / "summary.json").write_text(json.dumps({"aggregates": rows, "runs": runs}, indent=2) + "\n")
    with (root / "results.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    parser = argparse.ArgumentParser()
    parser.add_argument("--parsec-root", type=Path, required=True)
    parser.add_argument("--gem5-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--native-validation", type=Path, required=True)
    parser.add_argument("--gem5-validation", type=Path, required=True)
    parser.add_argument("--thread-switch-validation", type=Path, required=True)
    parser.add_argument("--wait-for-functional-validation", action="store_true",
                        help="Run samples concurrently, but publish only after full validations pass")
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--warmup-insts", type=int, default=100000)
    parser.add_argument("--roi-insts", type=int, default=300000)
    parser.add_argument("--workloads", nargs="+", choices=("x264", "freqmine"), default=["x264", "freqmine"])
    args = parser.parse_args()
    if args.repetitions < 2 or args.jobs < 1 or min(args.warmup_insts, args.roi_insts) <= 0:
        parser.error("At least two repetitions and one job are required")
    native = json.loads((args.native_validation / "validation.json").read_text())
    validation_path = args.gem5_validation / "validation_summary.json"
    complete = json.loads(validation_path.read_text()) if validation_path.exists() else []
    if {r["name"] for r in native if r["returncode"] == 0} != {"x264", "freqmine"}:
        raise RuntimeError("Both native program validations are required")
    if not args.wait_for_functional_validation and {r["name"] for r in complete if r["matches_native_output"]} != {"x264", "freqmine"}:
        raise RuntimeError("Both complete gem5 functional validations are required")
    project = Path(__file__).resolve().parent.parent
    subprocess.run([sys.executable, str(project / "gem5/apply_gem5_overlay.py"),
                    str(args.gem5_root), "--check"], check=True)
    root = args.output_dir.resolve()
    root.mkdir(parents=True, exist_ok=False)
    binary = args.gem5_root / "build/X86/gem5.opt"
    config = project / "gem5/se_parsec_roi.py"
    snapshot = root / "config_source.py"
    snapshot.write_bytes(config.read_bytes())
    config = snapshot
    installation = json.loads((args.parsec_root / "installation.json").read_text())
    switch_validation = json.loads((args.thread_switch_validation / "check.json").read_text())
    if not switch_validation["passed"] or switch_validation["gem5_binary_sha256"] != sha256(binary):
        raise RuntimeError("The measured binary must pass the thread-transfer integration test")
    for relative, expected in installation["input_files_sha256"].items():
        if sha256(args.parsec_root / "inputs" / relative) != expected:
            raise RuntimeError("PARSEC input changed after installation: " + relative)
    for validation in complete:
        if validation["benchmark_sha256"] != installation["binaries"]["gem5"][validation["name"]]["sha256"]:
            raise RuntimeError("Validated benchmark differs from experiment benchmark")
    provenance = {"gem5_binary_sha256": sha256(binary), "config_sha256": sha256(config),
                  "installation": installation, "native_validation": native,
                  "complete_gem5_validation": complete, "thread_switch_validation": switch_validation,
                  "functional_validation_binary_same_as_measurement":
                      all(v["gem5_binary_sha256"] == sha256(binary) for v in complete) if complete else None,
                  "status": "running"}
    (root / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    tasks = []
    for repetition in range(1, args.repetitions + 1):
        for workload in workloads(args.parsec_root.resolve(), root):
            if workload["name"] not in args.workloads:
                continue
            workload["warmup_insts"] = args.warmup_insts
            workload["roi_insts"] = args.roi_insts
            for policy in ("lru", "treasure_lru"):
                tasks.append((repetition, copy.deepcopy(workload), policy))

    def execute(task):
        repetition, settings, policy = task
        folder = root / settings["name"] / f"rep{repetition}" / policy
        folder.mkdir(parents=True, exist_ok=False)
        settings["cwd"] = str(folder)
        path = folder / "workload.json"
        path.write_text(json.dumps(settings, indent=2) + "\n")
        if sha256(Path(settings["executable"])) != installation["binaries"]["gem5"][settings["name"]]["sha256"]:
            raise RuntimeError("PARSEC executable changed after installation")
        command = [str(binary), "--outdir=" + str(folder), str(config), "--fast-forward-workers", "--workload-json=" + str(path)]
        if policy == "treasure_lru":
            command.append("--treasure-lru")
        with (folder / "run.log").open("w") as stream:
            stream.write("COMMAND " + json.dumps(command) + "\n")
            stream.flush()
            subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=1800)
        stats = parse_stats(folder / "stats.txt")
        roi = json.loads((folder / "roi.json").read_text())
        measured = validate_roi(stats, roi)
        if policy == "treasure_lru":
            counters = {field: stats["system.l2.replacement_policy." + field] for field in COUNTERS}
            if counters["unknownDomainMissChecks"] != 0:
                raise RuntimeError("Unknown demand requestor in PARSEC run")
            if not counters["bufferOverwrites"] <= counters["bufferInsertions"] <= counters["crossDomainEvictions"]:
                raise RuntimeError("Inconsistent buffer counters")
            measured["treasure_counters"] = counters
        return {"suite": "PARSEC 3.0", "name": settings["name"], "input_size": settings["input_size"],
                "threads": settings["threads"], "cores": settings["cores"], "repetition": repetition,
                "policy": policy, "directory": folder.relative_to(root).as_posix(),
                "measurements": measured}

    runs = []
    with ThreadPoolExecutor(max_workers=args.jobs) as executor:
        futures = [executor.submit(execute, task) for task in tasks]
        for future in as_completed(futures):
            run = future.result()
            runs.append(run)
            runs.sort(key=lambda r: (r["name"], r["repetition"], r["policy"]))
            (root / "runs.json").write_text(json.dumps({"runs": runs}, indent=2) + "\n")
            print(f'COMPLETE {len(runs)}/{len(tasks)} {run["name"]} rep{run["repetition"]} {run["policy"]}', flush=True)
    if args.wait_for_functional_validation:
        deadline = time.monotonic() + 1800
        while True:
            if validation_path.exists():
                try:
                    candidate = json.loads(validation_path.read_text())
                    if {r["name"] for r in candidate if r.get("matches_native_output") and r.get("gem5_binary_sha256") and r.get("benchmark_sha256")} == {"x264", "freqmine"}:
                        complete = candidate
                        break
                except json.JSONDecodeError:
                    pass
            if time.monotonic() > deadline:
                raise RuntimeError("Samples remain provisional: complete functional validation unavailable")
            time.sleep(10)
    for validation in complete:
        if validation["benchmark_sha256"] != installation["binaries"]["gem5"][validation["name"]]["sha256"]:
            raise RuntimeError("Final functional validation used another benchmark")
    provenance["complete_gem5_validation"] = complete
    provenance["functional_validation_binary_same_as_measurement"] = all(v["gem5_binary_sha256"] == provenance["gem5_binary_sha256"] for v in complete)
    # Counter-only differences are expected; audit effective metrics separately.
    audit_input = copy.deepcopy(runs)
    for run in audit_input:
        run["measurements"].pop("treasure_counters", None)
    audit = audit_runs(root, audit_input)
    (root / "audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    summarize(root, runs)
    provenance["status"] = "complete"
    (root / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print("PARSEC EXPERIMENT COMPLETE " + str(root), flush=True)


if __name__ == "__main__":
    main()
