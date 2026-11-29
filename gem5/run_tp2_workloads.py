#!/usr/bin/env python3
import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Iterable


def load_manifest(path: Path) -> Dict[str, Any]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    required = (
        "gem5_version",
        "cpu_type",
        "simulation_mode",
        "l1i_size",
        "l1d_size",
        "l2_size",
        "l2_assoc",
        "cacheline_size",
        "warmup_insts",
        "roi_insts",
        "workloads",
    )
    missing = [key for key in required if key not in manifest]
    if missing:
        raise RuntimeError("Missing manifest keys: " + ", ".join(missing))
    if manifest["gem5_version"] != "v24.1.0.3":
        raise RuntimeError("Only gem5 v24.1.0.3 is supported.")
    if manifest["simulation_mode"] != "SE":
        raise RuntimeError("This runner requires syscall-emulation (SE) mode.")
    if not isinstance(manifest["workloads"], list):
        raise RuntimeError("manifest workloads must be a list")
    return manifest


def require_files(workloads: Iterable[Dict[str, Any]]) -> None:
    missing = []
    for workload in workloads:
        executable = workload.get("executable")
        if not executable:
            missing.append(f"{workload.get('suite')}/{workload.get('name')}: executable")
            continue
        if executable.startswith("/absolute/path") or not Path(executable).is_file():
            missing.append(f"{workload.get('suite')}/{workload.get('name')}: {executable}")
    if missing:
        raise RuntimeError(
            "Workload executables are unavailable:\n- " + "\n- ".join(missing)
        )


def validate_gem5(gem5_root: Path, gem5_binary: Path) -> None:
    if not gem5_root.is_dir():
        raise RuntimeError(f"gem5 checkout not found: {gem5_root}")
    head = subprocess.run(
        ["git", "-C", str(gem5_root), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    release_commit = subprocess.run(
        ["git", "-C", str(gem5_root), "rev-parse",
         "--verify", "refs/tags/v24.1.0.3^{commit}"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    if head != release_commit:
        raise RuntimeError("gem5 checkout must be exactly at v24.1.0.3")
    if not gem5_binary.is_file():
        raise RuntimeError(f"gem5 binary not found: {gem5_binary}")


def run_policy(
    gem5_root: Path,
    gem5_binary: Path,
    se_config: Path,
    output_dir: Path,
    manifest: Dict[str, Any],
    workload: Dict[str, Any],
    policy: str,
) -> Dict[str, Any]:
    policy_dir = output_dir / policy / workload["suite"].replace(" ", "_") / workload["name"]
    policy_dir.mkdir(parents=True, exist_ok=False)
    command = [
        str(gem5_binary),
        f"--outdir={policy_dir}",
        str(se_config),
        f"--cpu-type={manifest['cpu_type']}",
        f"--num-cpus={workload['threads']}",
        "--caches",
        "--l2cache",
        f"--l1i_size={manifest['l1i_size']}",
        f"--l1d_size={manifest['l1d_size']}",
        f"--l2_size={manifest['l2_size']}",
        f"--l2_assoc={manifest['l2_assoc']}",
        f"--cacheline_size={manifest['cacheline_size']}",
        f"--fast-forward={manifest['warmup_insts']}",
        f"--maxinsts={manifest['warmup_insts'] + manifest['roi_insts']}",
        f"--cmd={workload['executable']}",
    ]
    if workload.get("options"):
        command.append(f"--options={workload['options']}")
    if policy == "treasure_lru":
        command.append("--treasure-lru")

    completed = subprocess.run(
        command,
        cwd=gem5_root,
        capture_output=True,
        text=True,
        check=False,
    )
    (policy_dir / "run.log").write_text(
        "Command: " + json.dumps(command) + "\n\n"
        + completed.stdout + completed.stderr,
        encoding="utf-8",
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"gem5 failed for {workload['suite']}/{workload['name']} "
            f"({policy}); see {policy_dir / 'run.log'}"
        )
    return {
        "suite": workload["suite"],
        "name": workload["name"],
        "profile": workload["profile"],
        "threads": workload["threads"],
        "policy": policy,
        "stats": str(policy_dir / "stats.txt"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run the TP2 workload matrix against LRU and Treasure-LRU."
    )
    parser.add_argument("--gem5-root", type=Path, required=True)
    parser.add_argument("--gem5-bin", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    gem5_root = args.gem5_root.resolve()
    gem5_binary = args.gem5_bin.resolve()
    manifest = load_manifest(args.manifest.resolve())
    validate_gem5(gem5_root, gem5_binary)
    require_files(manifest["workloads"])

    se_config = gem5_root / "configs" / "deprecated" / "example" / "se.py"
    if not se_config.is_file():
        raise RuntimeError(f"gem5 SE configuration not found: {se_config}")

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    runs = []
    for workload in manifest["workloads"]:
        runs.append(run_policy(
            gem5_root, gem5_binary, se_config, output_dir,
            manifest, workload, "lru",
        ))
        runs.append(run_policy(
            gem5_root, gem5_binary, se_config, output_dir,
            manifest, workload, "treasure_lru",
        ))

    (output_dir / "runs.json").write_text(
        json.dumps({"manifest": str(args.manifest.resolve()), "runs": runs},
                   indent=2) + "\n",
        encoding="utf-8",
    )
    print(output_dir / "runs.json")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1)
