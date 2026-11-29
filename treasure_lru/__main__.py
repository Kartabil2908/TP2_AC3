import argparse
import csv
import sys
from pathlib import Path

from .model import CacheSimulator
from .workloads import get_workloads


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run reproducible synthetic LLC traces against LRU and Treasure-LRU."
    )
    parser.add_argument("--rounds", type=int, default=100)
    parser.add_argument("--sets", type=int, default=8)
    parser.add_argument("--ways", type=int, default=4)
    parser.add_argument("--line-size", type=int, default=64)
    parser.add_argument("--buffer-capacity", type=int, default=16)
    parser.add_argument("--llc-hit-cycles", type=int, default=12)
    parser.add_argument("--memory-cycles", type=int, default=180)
    parser.add_argument("--output", type=Path, help="Optional CSV output path")
    args = parser.parse_args()

    if args.rounds < 1 or args.sets < 1 or args.ways < 1 or args.line_size < 1:
        parser.error("rounds, sets, ways, and line-size must be positive")
    if args.buffer_capacity < 0 or args.llc_hit_cycles < 0:
        parser.error("buffer-capacity and llc-hit-cycles cannot be negative")
    if args.memory_cycles < args.llc_hit_cycles:
        parser.error("memory-cycles must be >= llc-hit-cycles")

    rows = []
    for name, requests in get_workloads(args.rounds, args.sets, args.ways, args.line_size).items():
        trace = tuple(requests)
        for treasure_enabled in (False, True):
            simulator = CacheSimulator(
                sets=args.sets,
                ways=args.ways,
                line_size=args.line_size,
                buffer_capacity=args.buffer_capacity,
                llc_hit_cycles=args.llc_hit_cycles,
                memory_cycles=args.memory_cycles,
                treasure_enabled=treasure_enabled,
            )
            result = simulator.run(trace).to_dict()
            rows.append({"workload": name, **result})

    fieldnames = [
        "workload", "policy", "requests", "llc_hits", "llc_misses",
        "llc_miss_rate", "candidate_hits", "memory_misses",
        "memory_miss_rate", "cross_domain_evictions", "buffer_insertions",
        "buffer_overwrites", "buffer_occupancy", "modeled_cycles",
    ]
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", newline="", encoding="utf-8") as output_file:
            writer = csv.DictWriter(output_file, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    writer = csv.DictWriter(sys.stdout, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
