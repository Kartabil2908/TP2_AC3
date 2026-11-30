#!/usr/bin/env python3
"""Run and analyze TreasureCache Ruby functional, timing, mitigation, and cost experiments."""
import argparse
import csv
import json
import re
import statistics
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_SCRIPT = BASE_DIR / "configs" / "se_ruby_treasure.py"


def parse_stats(stats_path: Path) -> dict[str, float]:
    out = {}
    if not stats_path.exists():
        return out
    for line in stats_path.read_text(errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("-") or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) >= 2:
            try:
                out[parts[0]] = float(parts[1])
            except ValueError:
                pass
    return out


def run_gem5(gem5_bin: Path, outdir: Path, extra_args: list[str]) -> dict:
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(gem5_bin),
        "--outdir",
        str(outdir),
        str(CONFIG_SCRIPT),
        *extra_args,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    (outdir / "stdout.txt").write_text(proc.stdout)
    (outdir / "stderr.txt").write_text(proc.stderr)
    roi = {}
    roi_path = outdir / "roi.json"
    if roi_path.exists():
        roi = json.loads(roi_path.read_text())
    stats = parse_stats(outdir / "stats.txt")
    return {
        "returncode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
        "roi": roi,
        "stats": stats,
        "outdir": str(outdir),
    }


def extract_treasure_stats(stats: dict[str, float]) -> dict[str, float]:
    keys = [
        "demandLookups",
        "tagMatches",
        "bufferDataHits",
        "bufferDataReturns",
        "memoryAccesses",
        "reloadChecks",
        "reloadTriggeredReplacements",
        "evictionsObserved",
        "evictionsWithSharers",
        "evictionsFiltered",
        "eligibleEvictions",
        "insertions",
        "reinsertions",
        "dirtyEvictions",
        "dirtyOverwrites",
        "dirtyUpdatesOfNonEligible",
        "ownershipInvalidations",
        "secureEvictions",
        "insertionsDropped",
        "functionalWrites",
        "peakOccupancy",
        "llcHitCount",
        "llcHitCycles",
        "bufferHitCount",
        "bufferHitCycles",
        "memoryCount",
        "memoryCycles",
    ]
    res = {}
    for k in keys:
        for sk, sv in stats.items():
            if sk.endswith(f".treasure.{k}"):
                res[k] = sv
                break
    return res


def run_stage_a(gem5_bin: Path, bins_dir: Path, out_root: Path) -> dict:
    """A. Data correctness: roundtrip_test (clean + dirty overwrite + cold)."""
    exe = bins_dir / "roundtrip_test_gem5"
    results = {}
    for name, enabled in [("baseline_lru", 0), ("treasure_enabled", 1)]:
        res = run_gem5(
            gem5_bin,
            out_root / "A_correctness" / name,
            [
                "--cpu-model=timing",
                "--num-cpus=2",
                "--l1d_size=64KiB",
                "--l1d_assoc=8",
                "--l1i_size=32KiB",
                "--l1i_assoc=8",
                "--l2_size=2MiB",
                "--l2_assoc=16",
                "--mem-size=8GiB",
                f"--cpu0-cmd={exe}",
                "--cpu0-args=0",
                f"--cpu1-cmd={exe}",
                "--cpu1-args=1",
                f"--treasure-enabled={enabled}",
                "--treasure-entries=256",
                "--treasure-threshold=128",
                "--treasure-hit-latency=2",
                "--map-collision",
                "--work-roi",
            ],
        )
        tstats = extract_treasure_stats(res["stats"])
        m = re.search(
            r"CPU0_ROUNDTRIP errs=(\d+) reload1_cycles=(\d+) reload2_cycles=(\d+) cold_cycles=(\d+)",
            res["stdout"],
        )
        parsed = (
            {
                "errs": int(m.group(1)),
                "reload1_cycles": int(m.group(2)),
                "reload2_cycles": int(m.group(3)),
                "cold_cycles": int(m.group(4)),
            }
            if m
            else {}
        )
        results[name] = {
            "returncode": res["returncode"],
            "parsed": parsed,
            "treasure_stats": tstats,
        }
    return results


def run_stage_b(gem5_bin: Path, bins_dir: Path, out_root: Path) -> dict:
    """B. Timing: isolate LLC hit, TreasureBuffer hit, and DRAM memory miss."""
    exe = bins_dir / "timing_bench_gem5"
    results = {}
    for name, enabled, hlat in [
        ("baseline_lru", 0, 2),
        ("treasure_lat2", 1, 2),
        ("treasure_lat0", 1, 0),
    ]:
        res = run_gem5(
            gem5_bin,
            out_root / "B_timing" / name,
            [
                "--cpu-model=timing",
                "--num-cpus=2",
                "--l1d_size=64KiB",
                "--l1d_assoc=8",
                "--l1i_size=32KiB",
                "--l1i_assoc=8",
                "--l2_size=2MiB",
                "--l2_assoc=16",
                "--mem-size=8GiB",
                f"--cpu0-cmd={exe}",
                "--cpu0-args=0",
                f"--cpu1-cmd={exe}",
                "--cpu1-args=1",
                f"--treasure-enabled={enabled}",
                "--treasure-entries=256",
                "--treasure-threshold=128",
                f"--treasure-hit-latency={hlat}",
                "--map-collision",
                "--work-roi",
            ],
        )
        tstats = extract_treasure_stats(res["stats"])
        m = re.search(
            r"TIMING_RESULT ok=(\d+) llc_cycles=(\d+) buf_cycles=(\d+) mem_cycles=(\d+)",
            res["stdout"],
        )
        parsed = (
            {
                "ok": int(m.group(1)),
                "llc_cycles": int(m.group(2)),
                "buf_cycles": int(m.group(3)),
                "mem_cycles": int(m.group(4)),
            }
            if m
            else {}
        )
        results[name] = {
            "returncode": res["returncode"],
            "parsed": parsed,
            "treasure_stats": tstats,
        }
    return results


def run_stage_c(gem5_bin: Path, bins_dir: Path, out_root: Path) -> dict:
    """C. Mitigation: cross_conflict vs no_conflict vs same_domain."""
    exe = bins_dir / "mitigation_bench_gem5"
    configs = [
        ("baseline_lru", 0, 2),
        ("treasure_lat2", 1, 2),
        ("treasure_lat0", 1, 0),
    ]
    modes = ["no_conflict", "cross_conflict", "same_domain"]
    results = {}
    for cname, enabled, hlat in configs:
        results[cname] = {}
        for mode in modes:
            res = run_gem5(
                gem5_bin,
                out_root / "C_mitigation" / cname / mode,
                [
                    "--cpu-model=timing",
                    "--num-cpus=2",
                    "--l1d_size=64KiB",
                    "--l1d_assoc=8",
                    "--l1i_size=32KiB",
                    "--l1i_assoc=8",
                    "--l2_size=2MiB",
                    "--l2_assoc=16",
                    "--mem-size=8GiB",
                    f"--cpu0-cmd={exe}",
                    "--cpu0-args",
                    "0",
                    mode,
                    f"--cpu1-cmd={exe}",
                    "--cpu1-args",
                    "1",
                    mode,
                    f"--treasure-enabled={enabled}",
                    "--treasure-entries=256",
                    "--treasure-threshold=128",
                    f"--treasure-hit-latency={hlat}",
                    "--map-collision",
                    "--work-roi",
                ],
            )
            trials = [
                int(m.group(1))
                for m in re.finditer(r"TRIAL mode=\S+ idx=\d+ cycles=(\d+)", res["stdout"])
            ]
            results[cname][mode] = {
                "returncode": res["returncode"],
                "trials": trials,
                "mean_cycles": statistics.mean(trials) if trials else None,
                "stdev_cycles": statistics.stdev(trials) if len(trials) > 1 else 0.0,
                "min_cycles": min(trials) if trials else None,
                "max_cycles": max(trials) if trials else None,
                "treasure_stats": extract_treasure_stats(res["stats"]),
            }

        # Compute observer classification accuracy: cross_conflict (1) vs no_conflict (0)
        nocf = results[cname]["no_conflict"]["trials"]
        cross = results[cname]["cross_conflict"]["trials"]
        if nocf and cross:
            # 1. DRAM-gap threshold (28 cycles: midpoint between LLC ~19 and DRAM ~37)
            dram_thr = 28.0
            dram_correct = sum(1 for x in nocf if x < dram_thr) + sum(
                1 for x in cross if x >= dram_thr
            )
            dram_acc = dram_correct / (len(nocf) + len(cross))

            # 2. Best 1-cycle oracle threshold between no_conflict and cross_conflict
            best_acc = 0.0
            best_thr = 0.0
            for thr in sorted(set(nocf + cross)):
                c = sum(1 for x in nocf if x < thr) + sum(1 for x in cross if x >= thr)
                acc = c / (len(nocf) + len(cross))
                if acc > best_acc:
                    best_acc = acc
                    best_thr = thr
            results[cname]["classification"] = {
                "dram_threshold_cycles": dram_thr,
                "dram_threshold_accuracy": dram_acc,
                "oracle_threshold_cycles": best_thr,
                "oracle_threshold_accuracy": best_acc,
            }
    return results


def run_stage_d(gem5_bin: Path, bins_dir: Path, out_root: Path) -> dict:
    """D. Cost: O3CPU paired runs on controlled_collision and matrix_stride."""
    workloads = [
        (
            "controlled_collision",
            bins_dir / "domain_collision_gem5",
            ["1000000"],
            ["1000000"],
            True,
        ),
        (
            "matrix_strided",
            bins_dir / "matrix_stride_gem5",
            ["256", "2048", "16", "4"],
            ["256", "2048", "1", "4"],
            False,
        ),
    ]
    results = {}
    for wname, exe, a0, a1, map_col in workloads:
        results[wname] = {}
        for pname, enabled in [("baseline_lru", 0), ("treasure_enabled", 1)]:
            args = [
                "--cpu-model=o3",
                "--num-cpus=2",
                "--l1d_size=64KiB",
                "--l1d_assoc=8",
                "--l1i_size=32KiB",
                "--l1i_assoc=8",
                "--l2_size=2MiB",
                "--l2_assoc=16",
                "--mem-size=8GiB",
                f"--cpu0-cmd={exe}",
                "--cpu0-args",
                *a0,
                f"--cpu1-cmd={exe}",
                "--cpu1-args",
                *a1,
                f"--treasure-enabled={enabled}",
                "--treasure-entries=256",
                "--treasure-threshold=128",
                "--treasure-hit-latency=2",
                "--work-roi",
                "--warmup-insts=50000",
                "--roi-insts=200000",
            ]
            if map_col:
                args.append("--map-collision")
            res = run_gem5(gem5_bin, out_root / "D_cost" / wname / pname, args)
            st = res["stats"]
            ipc0 = st.get("system.cpu0.ipc", 0.0)
            ipc1 = st.get("system.cpu1.ipc", 0.0)
            l2_acc = st.get("system.ruby.l2_cntrl0.L2cache.m_demand_accesses", 0.0)
            l2_miss = st.get("system.ruby.l2_cntrl0.L2cache.m_demand_misses", 0.0)
            results[wname][pname] = {
                "returncode": res["returncode"],
                "roi_ticks": res["roi"].get("roi_ticks"),
                "roi_insts": res["roi"].get("roi_insts"),
                "ipc_cpu0": ipc0,
                "ipc_cpu1": ipc1,
                "ipc_mean": (ipc0 + ipc1) / 2.0,
                "l2_demand_accesses": l2_acc,
                "l2_demand_misses": l2_miss,
                "treasure_stats": extract_treasure_stats(st),
            }
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gem5-bin", type=Path, required=True)
    parser.add_argument("--bins-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--stage", choices=["a", "b", "c", "d", "all"], default="all")
    args = parser.parse_args()

    summary = {}
    if args.stage in ("a", "all"):
        summary["A_correctness"] = run_stage_a(args.gem5_bin, args.bins_dir, args.out_dir)
    if args.stage in ("b", "all"):
        summary["B_timing"] = run_stage_b(args.gem5_bin, args.bins_dir, args.out_dir)
    if args.stage in ("c", "all"):
        summary["C_mitigation"] = run_stage_c(args.gem5_bin, args.bins_dir, args.out_dir)
    if args.stage in ("d", "all"):
        summary["D_cost"] = run_stage_d(args.gem5_bin, args.bins_dir, args.out_dir)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
