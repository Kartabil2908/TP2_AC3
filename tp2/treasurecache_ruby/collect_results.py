#!/usr/bin/env python3
"""Collect already-executed Stage A-D outputs into portable JSON artifacts."""
import hashlib
import json
import re
import statistics
import subprocess
from pathlib import Path

from run_experiments import extract_treasure_stats, parse_stats

RES_ROOT = Path.home() / "treasure_results"
OUT_ROOT = Path("/mnt/d/TpAC3-trab2/TP2_AC3/tp2/documentacao/resultados_treasurecache_ruby")


def load_run(rel: str) -> dict:
    d = RES_ROOT / rel
    return {
        "stdout": (d / "stdout.txt").read_text(errors="replace"),
        "roi": json.loads((d / "roi.json").read_text()) if (d / "roi.json").exists() else {},
        "stats": parse_stats(d / "stats.txt"),
    }


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    summary = {"A_correctness": {}, "B_timing": {}, "C_mitigation": {}, "D_cost": {}}

    for name in ("baseline_lru", "treasure_enabled"):
        r = load_run(f"A_correctness/{name}")
        m = re.search(
            r"CPU0_ROUNDTRIP errs=(\d+) reload1_cycles=(\d+) reload2_cycles=(\d+) cold_cycles=(\d+)",
            r["stdout"],
        )
        summary["A_correctness"][name] = {
            "parsed": {
                "errs": int(m.group(1)),
                "reload1_cycles": int(m.group(2)),
                "reload2_cycles": int(m.group(3)),
                "cold_cycles": int(m.group(4)),
            } if m else {},
            "roi": r["roi"],
            "treasure_stats": extract_treasure_stats(r["stats"]),
        }

    for name in ("baseline_lru", "treasure_lat2", "treasure_lat0"):
        r = load_run(f"B_timing/{name}")
        m = re.search(
            r"TIMING_RESULT ok=(\d+) llc_cycles=(\d+) buf_cycles=(\d+) mem_cycles=(\d+)",
            r["stdout"],
        )
        summary["B_timing"][name] = {
            "parsed": {
                "ok": int(m.group(1)),
                "llc_cycles": int(m.group(2)),
                "buf_cycles": int(m.group(3)),
                "mem_cycles": int(m.group(4)),
            } if m else {},
            "roi": r["roi"],
            "treasure_stats": extract_treasure_stats(r["stats"]),
        }

    for cname in ("baseline_lru", "treasure_lat2", "treasure_lat0"):
        summary["C_mitigation"][cname] = {}
        for mode in ("no_conflict", "cross_conflict", "same_domain"):
            r = load_run(f"C_mitigation/{cname}/{mode}")
            trials = [
                int(m.group(1))
                for m in re.finditer(r"TRIAL mode=\S+ idx=\d+ cycles=(\d+)", r["stdout"])
            ]
            summary["C_mitigation"][cname][mode] = {
                "trials": trials,
                "mean_cycles": statistics.mean(trials),
                "stdev_cycles": statistics.stdev(trials) if len(trials) > 1 else 0.0,
                "min_cycles": min(trials),
                "max_cycles": max(trials),
                "roi": r["roi"],
                "treasure_stats": extract_treasure_stats(r["stats"]),
            }
        nocf = summary["C_mitigation"][cname]["no_conflict"]["trials"]
        cross = summary["C_mitigation"][cname]["cross_conflict"]["trials"]
        dram_thr = 28.0
        dram_acc = (sum(x < dram_thr for x in nocf) + sum(x >= dram_thr for x in cross)) / (
            len(nocf) + len(cross)
        )
        best_acc, best_thr = 0.0, 0.0
        for thr in sorted(set(nocf + cross)):
            acc = (sum(x < thr for x in nocf) + sum(x >= thr for x in cross)) / (
                len(nocf) + len(cross)
            )
            if acc > best_acc:
                best_acc, best_thr = acc, thr
        summary["C_mitigation"][cname]["classification"] = {
            "dram_threshold_cycles": dram_thr,
            "dram_threshold_accuracy": dram_acc,
            "oracle_threshold_cycles": best_thr,
            "oracle_threshold_accuracy": best_acc,
        }

    for wname in ("controlled_collision", "matrix_strided"):
        summary["D_cost"][wname] = {}
        for pname in ("baseline_lru", "treasure_enabled"):
            r = load_run(f"D_cost/{wname}/{pname}")
            st = r["stats"]
            ipc0 = st.get("system.cpu0.ipc", 0.0)
            ipc1 = st.get("system.cpu1.ipc", 0.0)
            summary["D_cost"][wname][pname] = {
                "roi": r["roi"],
                "ipc_cpu0": ipc0,
                "ipc_cpu1": ipc1,
                "ipc_mean": (ipc0 + ipc1) / 2.0,
                "l2_demand_accesses": st.get("system.ruby.l2_cntrl0.L2cache.m_demand_accesses", 0.0),
                "l2_demand_misses": st.get("system.ruby.l2_cntrl0.L2cache.m_demand_misses", 0.0),
                "treasure_stats": extract_treasure_stats(st),
            }

    (OUT_ROOT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    gem5_root = Path.home() / "gem5-treasure-demo"
    env = {
        "gem5_describe": subprocess.check_output(
            ["git", "-C", str(gem5_root), "describe", "--tags"], text=True
        ).strip(),
        "protocol": "MESI_Two_Level",
        "gem5_treasure_opt_sha256": sha256_file(gem5_root / "build/X86/gem5.opt"),
        "gem5_base_opt_sha256": sha256_file(Path.home() / "gem5.base.opt"),
        "benchmarks_sha256": {
            p.name: sha256_file(p)
            for p in sorted((Path.home() / "treasure_bins").glob("*_gem5"))
        },
    }
    (OUT_ROOT / "environment.json").write_text(json.dumps(env, indent=2) + "\n")
    print("Wrote summary.json and environment.json")


if __name__ == "__main__":
    main()
