#!/usr/bin/env python3
"""Run authorized SPEC CPU 2017 binaries as matched gem5 policy pairs."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List


SUPPORTED = {
    "mcf": "Memory-intensive",
    "gcc": "Compute-intensive",
    "perlbench": "Compute-intensive",
}
OVERLAY_FILES = (
    "src/sim/futex_map.cc",
    "src/cpu/thread_context.cc",
    "src/mem/cache/replacement_policies/base.hh",
    "src/mem/cache/tags/base_set_assoc.hh",
    "src/mem/cache/replacement_policies/ReplacementPolicies.py",
    "src/mem/cache/replacement_policies/SConscript",
    "src/mem/cache/replacement_policies/treasure_buffer.hh",
    "src/mem/cache/replacement_policies/treasure_domain.hh",
    "src/mem/cache/replacement_policies/treasure_lru_rp.hh",
    "src/mem/cache/replacement_policies/treasure_lru_rp.cc",
    "configs/common/Options.py",
    "configs/common/CacheConfig.py",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(path: Path) -> Dict[str, Any]:
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Cannot read SPEC manifest {path}: {error}") from error
    if not isinstance(manifest, dict):
        raise RuntimeError("SPEC manifest must be a JSON object")
    if manifest.get("schema_version") != 1:
        raise RuntimeError("SPEC manifest schema_version must be 1")
    workloads = manifest.get("workloads")
    if not isinstance(workloads, list) or not workloads:
        raise RuntimeError("SPEC manifest must contain a non-empty workloads list")

    names = set()
    for workload in workloads:
        if not isinstance(workload, dict):
            raise RuntimeError("Each SPEC workload must be an object")
        name = workload.get("name")
        if name not in SUPPORTED:
            raise RuntimeError(f"Unsupported SPEC workload: {name!r}")
        if name in names:
            raise RuntimeError(f"Duplicate SPEC workload: {name}")
        names.add(name)
        if workload.get("profile") != SUPPORTED[name]:
            raise RuntimeError(f"Unexpected profile for SPEC workload {name}")
        if not isinstance(workload.get("argv"), list) or not all(
            isinstance(arg, str) for arg in workload["argv"]
        ):
            raise RuntimeError(f"{name}: argv must be a list of strings")
        if not workload["argv"]:
            raise RuntimeError(f"{name}: argv must not be empty")
        if not workload.get("cwd"):
            raise RuntimeError(f"{name}: cwd is required")
        if not isinstance(workload.get("executable"), str) or not workload["executable"]:
            raise RuntimeError(f"{name}: executable is required")
        if not isinstance(workload["cwd"], str):
            raise RuntimeError(f"{name}: cwd must be a path string")
        if not isinstance(workload.get("inputs", []), list):
            raise RuntimeError(f"{name}: inputs must be a list")
        if not all(isinstance(item, str) and item for item in workload.get("inputs", [])):
            raise RuntimeError(f"{name}: inputs must contain path strings")
    if names != set(SUPPORTED):
        missing = sorted(set(SUPPORTED) - names)
        raise RuntimeError("SPEC manifest must include mcf, gcc and perlbench; missing: "
                           + ", ".join(missing))
    return manifest


def validate_workloads(
    manifest: Dict[str, Any], manifest_dir: Path
) -> List[Dict[str, Any]]:
    validated = []
    for source in manifest["workloads"]:
        workload = dict(source)
        executable_path = Path(workload["executable"]).expanduser()
        cwd_path = Path(workload["cwd"]).expanduser()
        executable = (
            executable_path if executable_path.is_absolute()
            else manifest_dir / executable_path
        ).resolve()
        cwd = (cwd_path if cwd_path.is_absolute() else manifest_dir / cwd_path).resolve()
        if not executable.is_file():
            raise RuntimeError(f"{workload['name']}: executable not found: {executable}")
        if not cwd.is_dir():
            raise RuntimeError(f"{workload['name']}: working directory not found: {cwd}")
        with executable.open("rb") as stream:
            if stream.read(4) != b"\x7fELF":
                raise RuntimeError(f"{workload['name']}: expected a Linux ELF executable")
        input_hashes = {}
        for item in workload.get("inputs", []):
            input_path = Path(item).expanduser()
            path = (input_path if input_path.is_absolute() else cwd / input_path).resolve()
            try:
                relative_to_cwd = path.relative_to(cwd)
            except ValueError as error:
                raise RuntimeError(
                    f"{workload['name']}: input must be inside its cwd: {path}"
                ) from error
            if not path.is_file():
                raise RuntimeError(f"{workload['name']}: input not found: {path}")
            input_hashes[relative_to_cwd.as_posix()] = sha256(path)
        workload["executable"] = str(executable)
        workload["cwd"] = str(cwd)
        workload["executable_sha256"] = sha256(executable)
        workload["input_sha256"] = input_hashes
        workload.setdefault("profile", SUPPORTED[workload["name"]])
        validated.append(workload)
    return validated


def validate_gem5(root: Path, binary: Path) -> str:
    if not (root / ".git").exists():
        raise RuntimeError(f"gem5 checkout not found: {root}")
    head = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    tag = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "rev-parse",
            "--verify",
            "refs/tags/v24.1.0.3^{commit}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    if head != tag:
        raise RuntimeError("gem5 checkout must be exactly at v24.1.0.3")
    if not binary.is_file():
        raise RuntimeError(f"gem5 binary not found: {binary}")
    if not (root / "src/mem/cache/replacement_policies/treasure_lru_rp.cc").is_file():
        raise RuntimeError("Treasure-LRU overlay is missing from this gem5 checkout")
    for relative in OVERLAY_FILES:
        if not (root / relative).is_file():
            raise RuntimeError(f"gem5 overlay file is missing: {relative}")
    replacement_policies = (
        root / "src/mem/cache/replacement_policies/ReplacementPolicies.py"
    ).read_text(encoding="utf-8")
    if "class TreasureLRURP" not in replacement_policies:
        raise RuntimeError("TreasureLRURP SimObject is missing; apply the overlay")
    if not any(
        "treasure_lru_rp.cc" in line
        for line in (
            root / "src/mem/cache/replacement_policies/SConscript"
        ).read_text(encoding="utf-8").splitlines()
    ):
        raise RuntimeError("Treasure-LRU C++ source is not registered in gem5")
    return head


def run_one(
    gem5_root: Path,
    gem5_binary: Path,
    config: Path,
    output_root: Path,
    workload: Dict[str, Any],
    repetition: int,
    policy: str,
    args: argparse.Namespace,
) -> Dict[str, Any]:
    run_dir = output_root / workload["name"] / f"rep{repetition}" / policy
    run_dir.mkdir(parents=True, exist_ok=False)
    work_dir = run_dir / "work"
    work_dir.mkdir()
    source_cwd = Path(workload["cwd"])
    run_inputs = []
    for relative_path in workload.get("inputs", []):
        input_path = Path(relative_path).expanduser()
        source = (
            input_path if input_path.is_absolute() else source_cwd / input_path
        ).resolve()
        relative = source.relative_to(source_cwd)
        destination = work_dir / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        run_inputs.append(relative.as_posix())
    run_workload = dict(workload)
    run_workload["cwd"] = str(work_dir)
    run_workload["inputs"] = run_inputs
    workload_file = run_dir / "workload.json"
    workload_file.write_text(
        json.dumps(run_workload, indent=2) + "\n",
        encoding="utf-8",
    )
    command = [
        str(gem5_binary),
        f"--outdir={run_dir}",
        str(config),
        f"--workload-json={workload_file}",
        f"--warmup-insts={args.warmup_insts}",
        f"--roi-insts={args.roi_insts}",
        f"--l1i-size={args.l1i_size}",
        f"--l1d-size={args.l1d_size}",
        f"--l1-assoc={args.l1_assoc}",
        f"--l2-size={args.l2_size}",
        f"--l2-assoc={args.l2_assoc}",
        f"--cacheline-size={args.cacheline_size}",
    ]
    if policy == "treasure_lru":
        command.append("--treasure-lru")
    try:
        completed = subprocess.run(
            command,
            cwd=gem5_root,
            capture_output=True,
            text=True,
            check=False,
            timeout=args.timeout,
        )
    except subprocess.TimeoutExpired as error:
        (run_dir / "run.log").write_text(
            "Command: " + json.dumps(command) + "\n"
            f"Timed out after {args.timeout} seconds.\n"
            f"stdout: {error.stdout!r}\nstderr: {error.stderr!r}\n",
            encoding="utf-8",
        )
        raise RuntimeError(
            f"{workload['name']} {policy} repetition {repetition} timed out; "
            f"see {run_dir / 'run.log'}"
        ) from error
    (run_dir / "run.log").write_text(
        "Command: " + json.dumps(command) + "\n\n"
        + completed.stdout + completed.stderr,
        encoding="utf-8",
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"{workload['name']} {policy} repetition {repetition} failed "
            f"with exit code {completed.returncode}; see {run_dir / 'run.log'}"
        )
    stats = run_dir / "stats.txt"
    roi_file = run_dir / "roi.json"
    if not stats.is_file() or not roi_file.is_file():
        raise RuntimeError(
            f"{workload['name']} {policy} did not produce stats.txt and roi.json"
        )
    roi = json.loads(roi_file.read_text(encoding="utf-8"))
    if not roi.get("completed") or roi.get("roi_insts_actual", 0) < args.roi_insts:
        raise RuntimeError(f"{workload['name']} did not complete the requested ROI")
    return {
        "suite": "SPEC CPU 2017",
        "name": workload["name"],
        "profile": workload["profile"],
        "threads": 1,
        "repetition": repetition,
        "policy": policy,
        "stats": stats.relative_to(output_root).as_posix(),
        "roi": roi_file.relative_to(output_root).as_posix(),
        "executable_sha256": workload["executable_sha256"],
        "input_sha256": workload["input_sha256"],
        "gem5_config_sha256": sha256(config),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gem5-root", type=Path, required=True)
    parser.add_argument("--gem5-bin", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--warmup-insts", type=int, default=100000)
    parser.add_argument("--roi-insts", type=int, default=300000)
    parser.add_argument("--l1i-size", default="32KiB")
    parser.add_argument("--l1d-size", default="64KiB")
    parser.add_argument("--l1-assoc", type=int, default=8)
    parser.add_argument("--l2-size", default="2MiB")
    parser.add_argument("--l2-assoc", type=int, default=16)
    parser.add_argument("--cacheline-size", type=int, default=64)
    parser.add_argument("--timeout", type=int, default=3600)
    args = parser.parse_args()
    if args.repetitions < 2:
        parser.error("--repetitions must be at least 2")
    if min(args.warmup_insts, args.roi_insts, args.timeout) <= 0:
        parser.error("warm-up, ROI and timeout must be positive")
    if min(args.l1_assoc, args.l2_assoc, args.cacheline_size) <= 0:
        parser.error("cache parameters must be positive")
    if args.cacheline_size & (args.cacheline_size - 1):
        parser.error("--cacheline-size must be a power of two")

    gem5_root = args.gem5_root.expanduser().resolve()
    gem5_binary = args.gem5_bin.expanduser().resolve()
    manifest_path = args.manifest.expanduser().resolve()
    manifest = load_manifest(manifest_path)
    workloads = validate_workloads(manifest, manifest_path.parent)
    gem5_revision = validate_gem5(gem5_root, gem5_binary)
    output_root = args.output_dir.expanduser().resolve()
    output_root.mkdir(parents=True, exist_ok=False)
    config = Path(__file__).with_name("se_spec_roi.py")
    if not config.is_file():
        raise RuntimeError(f"SPEC SE configuration is missing: {config}")
    (output_root / "manifest.used.json").write_text(
        json.dumps(
            {
                "manifest_source": str(manifest_path),
                "gem5_revision": gem5_revision,
                "warmup_insts": args.warmup_insts,
                "roi_insts": args.roi_insts,
                "repetitions": args.repetitions,
                "gem5_binary_sha256": sha256(gem5_binary),
                "configuration_sha256": sha256(config),
                "overlay_file_sha256": {
                    relative: sha256(gem5_root / relative)
                    for relative in OVERLAY_FILES
                },
                "workloads": workloads,
            },
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )

    runs = []
    for workload in workloads:
        for repetition in range(1, args.repetitions + 1):
            for policy in ("lru", "treasure_lru"):
                run = run_one(
                    gem5_root,
                    gem5_binary,
                    config,
                    output_root,
                    workload,
                    repetition,
                    policy,
                    args,
                )
                runs.append(run)
                (output_root / "runs.json").write_text(
                    json.dumps({"runs": runs}, indent=2) + "\n",
                    encoding="utf-8",
                )
                print(
                    f"COMPLETE {workload['name']} rep{repetition} {policy}",
                    flush=True,
                )

    analyzer = Path(__file__).with_name("analyze_tp2_runs.py")
    subprocess.run(
        [
            sys.executable,
            str(analyzer),
            "--runs-json",
            str(output_root / "runs.json"),
            "--output-dir",
            str(output_root / "analysis"),
        ],
        check=True,
    )
    print(f"SPEC EXPERIMENT COMPLETE: {output_root}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1)
