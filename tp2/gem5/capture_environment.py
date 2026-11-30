#!/usr/bin/env python3
"""Record the tools and source identities used for an actual TP2 experiment."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys


def command(arguments, cwd=None):
    result = subprocess.run(arguments, cwd=cwd, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return result.stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gem5-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    gem5_diff = command(["git", "diff", "--binary", "HEAD"], args.gem5_root)
    versioned_project = (repo / ".git").exists()
    repo_diff = command(["git", "diff", "--binary", "HEAD"], repo) if versioned_project else None
    source_hashes = {}
    for folder in (repo / "tp2/gem5", repo / "tp2/benchmarks", repo / "tp2/tests", repo / "tp2/parsec"):
        for path in sorted(folder.rglob("*")):
            if path.suffix in (".py", ".sh", ".cc", ".hh", ".c") or path.name == "Makefile":
                source_hashes[str(path.relative_to(repo))] = hashlib.sha256(path.read_bytes()).hexdigest()
    overlay_hashes = {}
    for name in ("treasure_buffer.hh", "treasure_domain.hh", "treasure_lru_rp.hh", "treasure_lru_rp.cc"):
        relative = "src/mem/cache/replacement_policies/" + name
        installed = hashlib.sha256((args.gem5_root / relative).read_bytes()).hexdigest()
        original = source_hashes["tp2/gem5/" + relative]
        if installed != original:
            raise RuntimeError("Installed overlay differs from the project source: " + name)
        overlay_hashes[relative] = installed
    evidence = {
        "kernel": platform.platform(), "python": sys.version,
        "gcc": command(["gcc", "--version"]).splitlines()[0],
        "gxx": command(["g++", "--version"]).splitlines()[0],
        "scons": command(["scons", "--version"]).splitlines()[0],
        "gem5_revision": command(["git", "rev-parse", "HEAD"], args.gem5_root),
        "gem5_tag": "v24.1.0.3",
        "project_base_revision": command(["git", "rev-parse", "HEAD"], repo) if versioned_project else None,
        "gem5_tracked_diff_sha256": hashlib.sha256(gem5_diff.encode()).hexdigest(),
        "project_tracked_diff_sha256": hashlib.sha256(repo_diff.encode()).hexdigest() if repo_diff is not None else None,
        "source_sha256": source_hashes,
        "installed_overlay_sha256": overlay_hashes,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    args.output.with_suffix(".gem5.patch").write_text(gem5_diff + "\n", encoding="utf-8")
    print(args.output)


if __name__ == "__main__":
    main()
