#!/usr/bin/env python3
"""Combine the preserved matrix cohort and controlled diagnostic manifests."""
import argparse
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    root = args.results.resolve()
    matrix = json.loads((root / "runs.json").read_text(encoding="utf-8"))
    diagnostic = json.loads((root / "controlled_collision/runs.json").read_text(encoding="utf-8"))
    runs = list(matrix["runs"])
    for original in diagnostic["runs"]:
        run = dict(original)
        for key in ("stats", "roi"):
            run[key] = str(Path("controlled_collision") / run[key])
        runs.append(run)
    binary_hashes = {run["provenance"]["gem5_binary_sha256"] for run in runs}
    if len(binary_hashes) != 1:
        raise RuntimeError("All cohorts must use the same gem5 binary")
    combined = dict(matrix, runs=runs)
    combined["controlled_diagnostic"] = "Fixed physical inputs collide in one LLC set; hardware remains unchanged."
    destination = root / "runs_complete.json"
    destination.write_text(json.dumps(combined, indent=2) + "\n", encoding="utf-8")
    analyzer = Path(__file__).with_name("analyze_tp2_runs.py")
    subprocess.run([sys.executable, str(analyzer), "--runs-json", str(destination),
                    "--output-dir", str(root / "analysis_complete")], check=True)
    print(destination)


if __name__ == "__main__":
    main()
