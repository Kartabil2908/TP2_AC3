#!/usr/bin/env python3
import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path
from typing import Dict, Iterable, Optional


BEGIN_STATS = "---------- Begin Simulation Statistics ----------"
END_STATS = "---------- End Simulation Statistics ----------"


def parse_stats(path: Path) -> Dict[str, float]:
    text = path.read_text(encoding="utf-8", errors="replace")
    blocks = re.findall(
        re.escape(BEGIN_STATS) + r"(.*?)" + re.escape(END_STATS),
        text,
        flags=re.DOTALL,
    )
    if not blocks:
        raise RuntimeError(f"No complete statistics block found in {path}")
    values = {}
    for line in blocks[-1].splitlines():
        fields = line.split()
        if len(fields) < 2:
            continue
        try:
            value = float(fields[1])
        except ValueError:
            continue
        if math.isfinite(value):
            values[fields[0]] = value
    return values


def find_ipcs(stats: Dict[str, float]) -> float:
    values = [value for key, value in stats.items() if key.startswith("system.cpu")
              and key.endswith(".ipc")]
    if not values:
        raise RuntimeError("No CPU IPC statistics found")
    return sum(values) / len(values)


def measurements(stats: Dict[str, float]) -> Dict[str, float]:
    required = (
        "simSeconds",
        "system.l2.overallAccesses::total",
        "system.l2.overallMisses::total",
    )
    missing = [key for key in required if key not in stats]
    if missing:
        raise RuntimeError("Missing gem5 statistics: " + ", ".join(missing))
    accesses = stats["system.l2.overallAccesses::total"]
    misses = stats["system.l2.overallMisses::total"]
    if accesses == 0:
        raise RuntimeError("L2 access count is zero")
    return {
        "sim_seconds": stats["simSeconds"],
        "ipc": find_ipcs(stats),
        "l2_accesses": accesses,
        "l2_misses": misses,
        "l2_miss_rate": misses / accesses,
    }


def percent_change(baseline: float, measured: float) -> Optional[float]:
    if baseline == 0:
        return None
    return (measured - baseline) * 100.0 / baseline


def pair_runs(runs: Iterable[Dict[str, str]]) -> list:
    pairs = {}
    for run in runs:
        key = (run["suite"], run["name"], run["profile"], str(run["threads"]))
        pairs.setdefault(key, {})[run["policy"]] = run
    return list(pairs.items())


def markdown_table(rows: Iterable[Dict[str, object]]) -> str:
    lines = [
        "| Suite | Workload | Perfil | Threads | "
        "IPC LRU | IPC Treasure | Δ IPC % | "
        "Miss rate LRU | Miss rate Treasure | Δ misses % | "
        "Tempo LRU (s) | Tempo Treasure (s) | Δ tempo % |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            "| {suite} | {name} | {profile} | {threads} | "
            "{lru_ipc:.6f} | {treasure_ipc:.6f} | {ipc_delta:.2f} | "
            "{lru_miss_rate:.6f} | {treasure_miss_rate:.6f} | "
            "{miss_delta:.2f} | {lru_seconds:.6f} | "
            "{treasure_seconds:.6f} | {time_delta:.2f} |".format(**row)
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Aggregate real gem5 TP2 runs into CSV and Markdown."
    )
    parser.add_argument("--runs-json", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    runs_data = json.loads(args.runs_json.read_text(encoding="utf-8"))
    runs = runs_data["runs"]
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)

    measured_rows = []
    raw_pairs = []
    for key, policies in pair_runs(runs):
        if "lru" not in policies or "treasure_lru" not in policies:
            raise RuntimeError(f"Missing policy pair for {key}")
        lru_stats = parse_stats(Path(policies["lru"]["stats"]))
        treasure_stats = parse_stats(Path(policies["treasure_lru"]["stats"]))
        lru = measurements(lru_stats)
        treasure = measurements(treasure_stats)
        suite, name, profile, threads = key
        row = {
            "suite": suite,
            "name": name,
            "profile": profile,
            "threads": int(threads),
            "lru_ipc": lru["ipc"],
            "treasure_ipc": treasure["ipc"],
            "ipc_delta": percent_change(lru["ipc"], treasure["ipc"]),
            "lru_miss_rate": lru["l2_miss_rate"],
            "treasure_miss_rate": treasure["l2_miss_rate"],
            "miss_delta": percent_change(
                lru["l2_misses"], treasure["l2_misses"]
            ),
            "lru_seconds": lru["sim_seconds"],
            "treasure_seconds": treasure["sim_seconds"],
            "time_delta": percent_change(
                lru["sim_seconds"], treasure["sim_seconds"]
            ),
        }
        measured_rows.append(row)
        raw_pairs.append({
            "suite": suite,
            "name": name,
            "profile": profile,
            "threads": int(threads),
            "lru": lru,
            "treasure_lru": treasure,
        })

    summary = {
        "source_runs": str(args.runs_json.resolve()),
        "formula": "(Treasure-LRU - LRU) / LRU * 100",
        "rows": measured_rows,
        "raw": raw_pairs,
    }
    (output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8",
    )

    fieldnames = [
        "suite", "name", "profile", "threads",
        "lru_ipc", "treasure_ipc", "ipc_delta",
        "lru_miss_rate", "treasure_miss_rate", "miss_delta",
        "lru_seconds", "treasure_seconds", "time_delta",
    ]
    with (output_dir / "results.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(measured_rows)

    (output_dir / "results.md").write_text(
        "# Resultados do TP2\n\n"
        "Os dados abaixo são derivados exclusivamente de estatísticas gem5 "
        "reais. Nenhum valor deste arquivo foi estimado ou sintetizado.\n\n"
        + markdown_table(measured_rows)
        + "\n",
        encoding="utf-8",
    )
    print(output_dir / "summary.json")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1)
