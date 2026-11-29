#!/usr/bin/env python3
import argparse
import csv
import json
import statistics
import sys
from pathlib import Path
from typing import Dict, Iterable, Optional
from stats_metrics import core_ipcs, measurements, parse_stats, percent_change


def find_ipcs(stats: Dict[str, float]) -> float:
    values = list(core_ipcs(stats).values())
    return sum(values) / len(values)


def pair_runs(runs: Iterable[Dict[str, str]]) -> list:
    pairs = {}
    for run in runs:
        key = (run["suite"], run["name"], run["profile"], str(run["threads"]), int(run.get("repetition", 1)))
        if run["policy"] not in ("lru", "treasure_lru"):
            raise RuntimeError("Unknown policy: " + run["policy"])
        policies = pairs.setdefault(key, {})
        if run["policy"] in policies:
            raise RuntimeError(f"Duplicate policy run for {key}")
        policies[run["policy"]] = run
    return list(pairs.items())


PROFILE_LABELS_PTBR = {
    "LLC-resident": "Residente na LLC",
    "memory-intensive sequential": "Uso intensivo de memória com acesso sequencial",
    "memory-intensive strided": "Uso intensivo de memória com acesso em saltos",
    "controlled physical LLC-set conflict": "Conflito físico controlado em um conjunto da LLC",
    "Memory-intensive": "Uso intensivo de memória",
    "Compute-intensive": "Uso intensivo de processamento",
}


def markdown_table(rows: Iterable[Dict[str, object]]) -> str:
    lines = [
        '| Suíte | Carga de trabalho | Perfil | Repetição | Núcleos/threads | '
        'IPC LRU | IPC Treasure-LRU | Δ IPC % | '
        'Taxa de falhas LRU | Taxa de falhas Treasure-LRU | Δ taxa de falhas % | '
        'Tempo LRU (s) | Tempo Treasure-LRU (s) | Δ tempo % |',
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        row = dict(row)
        row["profile"] = PROFILE_LABELS_PTBR.get(row["profile"], row["profile"])
        row.setdefault("repetition", 1)
        row.setdefault("miss_rate_delta", percent_change(row["lru_miss_rate"], row["treasure_miss_rate"]))
        for metric in ("ipc_delta", "miss_rate_delta", "time_delta"):
            row[metric] = "N/A" if row[metric] is None else f"{row[metric]:.2f}"
        lines.append(
            "| {suite} | {name} | {profile} | {repetition} | {threads} | "
            "{lru_ipc:.6f} | {treasure_ipc:.6f} | {ipc_delta} | "
            "{lru_miss_rate:.6f} | {treasure_miss_rate:.6f} | "
            "{miss_rate_delta} | {lru_seconds:.9f} | "
            "{treasure_seconds:.9f} | {time_delta} |".format(**row)
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description='Consolida execuções reais do TP2 no gem5 em CSV e Markdown.'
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
        def stats_path(policy):
            path = Path(policies[policy]["stats"])
            return path if path.is_absolute() else args.runs_json.resolve().parent / path
        lru_stats = parse_stats(stats_path("lru"))
        treasure_stats = parse_stats(stats_path("treasure_lru"))
        lru = measurements(lru_stats)
        treasure = measurements(treasure_stats)
        suite, name, profile, threads, repetition = key
        row = {
            "suite": suite,
            "name": name,
            "profile": profile,
            "threads": int(threads),
            "repetition": repetition,
            "lru_ipc": lru["ipc"],
            "treasure_ipc": treasure["ipc"],
            "ipc_delta": percent_change(lru["ipc"], treasure["ipc"]),
            "lru_miss_rate": lru["l2_miss_rate"],
            "treasure_miss_rate": treasure["l2_miss_rate"],
            "miss_delta": percent_change(
                lru["l2_misses"], treasure["l2_misses"]
            ),
            "miss_rate_delta": percent_change(lru["l2_miss_rate"], treasure["l2_miss_rate"]),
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
            "repetition": repetition,
            "lru": lru,
            "treasure_lru": treasure,
        })

    grouped = {}
    for row in measured_rows:
        grouped.setdefault((row["suite"], row["name"], row["profile"], row["threads"]), []).append(row)
    aggregates = []
    for key, group in grouped.items():
        aggregate = dict(zip(("suite", "name", "profile", "threads"), key))
        aggregate["repetitions"] = len(group)
        for metric in ("lru_ipc", "treasure_ipc", "lru_miss_rate", "treasure_miss_rate", "lru_seconds", "treasure_seconds"):
            values = [row[metric] for row in group]
            aggregate[metric + "_mean"] = statistics.mean(values)
            aggregate[metric + "_stdev"] = statistics.stdev(values) if len(values) > 1 else None
        aggregates.append(aggregate)
    summary = {
        "source_runs": str(args.runs_json.resolve()),
        "formula": "(Treasure-LRU - LRU) / LRU * 100",
        "rows": measured_rows,
        "raw": raw_pairs,
        "aggregates": aggregates,
    }
    (output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8",
    )

    fieldnames = [
        "suite", "name", "profile", "threads", "repetition",
        "lru_ipc", "treasure_ipc", "ipc_delta",
        "lru_miss_rate", "treasure_miss_rate", "miss_delta", "miss_rate_delta",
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
        'Cada linha corresponde a uma repetição pareada. N/A indica que a '
        'variação percentual tem denominador zero.\n\n'
        "As taxas de falhas são proporções entre 0 e 1; multiplique por 100 para obter porcentagens. "
        "Os nomes das cargas correspondem aos identificadores dos cenários.\n\n"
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
