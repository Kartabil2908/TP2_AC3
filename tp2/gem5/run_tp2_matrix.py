#!/usr/bin/env python3
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional
from stats_metrics import core_ipcs, measurements, parse_stats, percent_change


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract_measurements(stats: Dict[str, float]) -> Dict[str, float]:
    result = measurements(stats)
    ipcs = core_ipcs(stats)
    if len(ipcs) != 2:
        raise RuntimeError("Expected exactly two active CPU IPC statistics")
    prefix = "switch_cpus" if any("switch_cpus" in key for key in ipcs) else "cpu"
    return {
        "sim_seconds": result["sim_seconds"],
        "ipc_cpu0": ipcs[f"system.{prefix}0.ipc"],
        "ipc_cpu1": ipcs[f"system.{prefix}1.ipc"],
        "ipc_average": result["ipc"],
        "l2_accesses": result["l2_accesses"],
        "l2_misses": result["l2_misses"],
        "l2_miss_rate": result["l2_miss_rate"],
    }


def run_configuration(
    gem5_root: Path,
    gem5_binary: Path,
    benchmark: Path,
    output_dir: Path,
    treasure_lru: bool,
    args: argparse.Namespace,
) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=False)
    se_config = Path(__file__).with_name("se_matrix_roi.py")
    if not se_config.is_file():
        raise RuntimeError(f"gem5 SE configuration not found: {se_config}")

    command = [
        str(gem5_binary),
        f"--outdir={output_dir}",
        str(se_config),
        f"--benchmark={benchmark}",
        f"--l2-size={args.l2_size}",
        f"--l2-assoc={args.l2_assoc}",
        f"--cacheline-size={args.cacheline_size}",
        f"--warmup-insts={args.warmup_insts}",
        f"--roi-insts={args.roi_insts}",
        f"--rows={args.rows}",
        f"--columns={args.columns}",
        f"--stride={args.stride}",
        f"--interferer-stride={args.interferer_stride}",
        f"--repeats={args.repeats}",
    ]
    if treasure_lru:
        command.append("--treasure-lru")
    if args.work_markers:
        command.append("--work-markers")

    completed = subprocess.run(
        command,
        cwd=gem5_root,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path = output_dir / "run.log"
    log_contents = (
        "Command: "
        + json.dumps(command)
        + "\n\n"
        + completed.stdout
        + completed.stderr
    )
    log_path.write_text(
        log_contents,
        encoding="utf-8",
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"gem5 exited with code {completed.returncode}; see {log_path}."
        )

    roi = json.loads((output_dir / "roi.json").read_text(encoding="utf-8"))
    if not roi.get("completed"):
        raise RuntimeError("gem5 did not complete the requested ROI")
    actual = roi["roi_insts_actual"][0]
    if not args.roi_insts <= actual < args.roi_insts + 16:
        raise RuntimeError("Unexpected CPU0 ROI instruction count")
    stats = parse_stats(output_dir / "stats.txt")
    measurements = extract_measurements(stats)
    measurements["roi"] = roi
    if treasure_lru:
        policy_stats = {
            "cross_domain_evictions":
                "system.l2.replacement_policy.crossDomainEvictions",
            "same_domain_evictions":
                "system.l2.replacement_policy.sameDomainEvictions",
            "buffer_insertions":
                "system.l2.replacement_policy.bufferInsertions",
            "buffer_overwrites":
                "system.l2.replacement_policy.bufferOverwrites",
            "demand_miss_checks":
                "system.l2.replacement_policy.demandMissChecks",
            "candidate_hits":
                "system.l2.replacement_policy.candidateHits",
            "other_domain_matches":
                "system.l2.replacement_policy.otherDomainMatches",
            "unknown_domain_evictions":
                "system.l2.replacement_policy.unknownDomainEvictions",
            "unknown_domain_miss_checks":
                "system.l2.replacement_policy.unknownDomainMissChecks",
        }
        missing = [key for key in policy_stats.values() if key not in stats]
        if missing:
            raise RuntimeError(
                "Missing Treasure-LRU statistics: " + ", ".join(missing)
            )
        measurements["treasure_lru"] = {
            name: stats[key] for name, key in policy_stats.items()
        }
        counters = measurements["treasure_lru"]
        if counters["unknown_domain_miss_checks"] != 0:
            raise RuntimeError("Unclassified demand requestors; verify the CPU domain prefixes")
        if counters["buffer_insertions"] > counters["cross_domain_evictions"]:
            raise RuntimeError("Buffer insertions exceed cross-domain evictions")
        if counters["buffer_overwrites"] > counters["buffer_insertions"]:
            raise RuntimeError("FIFO overwrites exceed insertions")
        if sum(counters[key] for key in ("candidate_hits", "other_domain_matches", "unknown_domain_miss_checks")) > counters["demand_miss_checks"]:
            raise RuntimeError("Buffer miss-check counts are inconsistent")
    return measurements


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Compare LRU with the instrumented Treasure-LRU gem5 overlay "
            "using two concurrent matrix/stride workloads."
        )
    )
    parser.add_argument("--gem5-root", type=Path, required=True)
    parser.add_argument("--gem5-bin", type=Path, required=True)
    parser.add_argument("--benchmark", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--rows", type=int, default=1024)
    parser.add_argument("--columns", type=int, default=2048)
    parser.add_argument("--stride", type=int, default=1)
    parser.add_argument("--interferer-stride", type=int, default=16)
    parser.add_argument("--repeats", type=int, default=4)
    parser.add_argument("--warmup-insts", type=int, default=1_000_000)
    parser.add_argument("--l2-size", default="2MiB")
    parser.add_argument("--l2-assoc", type=int, default=16)
    parser.add_argument("--cacheline-size", type=int, default=64)
    parser.add_argument("--maxinsts", type=int)
    parser.add_argument("--roi-insts", type=int, default=1_000_000)
    parser.add_argument("--work-markers", action="store_true")
    args = parser.parse_args()

    for name in (
        "rows",
        "columns",
        "stride",
        "interferer_stride",
        "repeats",
        "warmup_insts",
        "roi_insts",
    ):
        if getattr(args, name) <= 0:
            parser.error(f"--{name.replace('_', '-')} must be positive")
    if args.maxinsts is not None and args.maxinsts <= 0:
        parser.error("--maxinsts must be positive")
    if args.maxinsts is not None and args.maxinsts <= args.warmup_insts:
        parser.error("--maxinsts must exceed --warmup-insts")
    if args.maxinsts is not None:
        args.roi_insts = args.maxinsts - args.warmup_insts

    gem5_root = args.gem5_root.resolve()
    gem5_binary = args.gem5_bin.resolve()
    benchmark = args.benchmark.resolve()
    output_dir = args.output_dir.resolve()
    if not (gem5_root / ".git").exists():
        parser.error(f"--gem5-root is not a gem5 Git checkout: {gem5_root}")
    head = subprocess.run(
        ["git", "-C", str(gem5_root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    release_commit = subprocess.run(
        [
            "git",
            "-C",
            str(gem5_root),
            "rev-parse",
            "--verify",
            "refs/tags/v24.1.0.3^{commit}",
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if head != release_commit:
        parser.error("--gem5-root must be checked out at tag v24.1.0.3")
    if not gem5_binary.is_file():
        parser.error(f"gem5 binary not found: {gem5_binary}")
    if not benchmark.is_file():
        parser.error(f"benchmark binary not found: {benchmark}")
    if not (
        gem5_root
        / "src"
        / "mem"
        / "cache"
        / "replacement_policies"
        / "treasure_lru_rp.cc"
    ).is_file():
        parser.error(
            "Treasure-LRU overlay is missing; apply tp2/gem5/apply_gem5_overlay.py first."
        )

    output_dir.mkdir(parents=True, exist_ok=False)
    lru = run_configuration(
        gem5_root,
        gem5_binary,
        benchmark,
        output_dir / "lru",
        False,
        args,
    )
    treasure = run_configuration(
        gem5_root,
        gem5_binary,
        benchmark,
        output_dir / "treasure_lru",
        True,
        args,
    )

    summary = {
        "configuration": {
            "cpu": "O3CPU",
            "cpu_count": 2,
            "l1_caches": "private",
            "shared_l2": {
                "size": args.l2_size,
                "associativity": args.l2_assoc,
                "cacheline_size": args.cacheline_size,
            },
            "matrix": {
                "rows": args.rows,
                "columns": args.columns,
                "stride_cpu0": args.stride,
                "stride_cpu1": args.interferer_stride,
                "repeats": args.repeats,
                "warmup_insts": args.warmup_insts,
                "roi_insts": args.roi_insts,
                "initialization_markers": args.work_markers,
            },
            "warmup_roi": (
                "O3CPU throughout; both cores warm at least warmup_insts "
                "after optional initialization markers. Statistics reset "
                "before a fixed CPU0 instruction-count ROI. CPU1 runs "
                "concurrently; both actual counts are recorded in roi.json."
            ),
            "policy_limitation": (
                "candidate_hits are tag matches only; the buffer does not "
                "serve data or alter latency."
            ),
        },
        "lru": lru,
        "treasure_lru": treasure,
        "provenance": {
            "gem5_revision": head,
            "benchmark_sha256": file_sha256(benchmark),
            "gem5_binary_sha256": file_sha256(gem5_binary),
            "config_sha256": file_sha256(Path(__file__).with_name("se_matrix_roi.py")),
        },
        "percent_change_treasure_vs_lru": {
            metric: percent_change(lru[metric], treasure[metric])
            for metric in ("sim_seconds", "ipc_average", "l2_misses", "l2_miss_rate")
        },
    }
    summary_path = output_dir / "summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8",
    )
    print(summary_path)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1)
