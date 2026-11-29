#!/usr/bin/env python3
"""Download pinned PARSEC sources/inputs and build only x264 and freqmine."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import urllib.request

REVISION = "153367d3056567e0f1ea56d72f80dda7337a0dad"
SOURCE_URL = "https://github.com/darchr/parsec-benchmark.git"
INPUT_URL = "https://github.com/cirosantilli/parsec-benchmark/releases/download/3.0/parsec-3.0-input-sim.tar.gz"
INPUT_SHA256 = "378b3653d8597cad29476b20ff520bdb25b8e90269a3f044e262ff660899fed2"


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def run(command, cwd, log):
    with Path(log).open("a", encoding="utf-8") as stream:
        stream.write("\nCOMMAND " + json.dumps([str(x) for x in command]) + "\n")
        stream.flush()
        subprocess.run([str(x) for x in command], cwd=cwd, stdout=stream,
                       stderr=subprocess.STDOUT, check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--gem5-root", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--workloads", nargs="+", choices=("x264", "freqmine"), default=["x264", "freqmine"])
    args = parser.parse_args()
    root = args.root.resolve()
    source = root / "parsec-benchmark"
    root.mkdir(parents=True, exist_ok=True)
    (root / "logs").mkdir(exist_ok=True)
    if not source.exists():
        subprocess.run(["git", "clone", SOURCE_URL, str(source)], check=True)
        subprocess.run(["git", "-C", str(source), "checkout", REVISION], check=True)
    head = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    if head != REVISION:
        raise RuntimeError("Unexpected PARSEC source revision")
    if subprocess.check_output(["git", "-C", str(source), "status", "--porcelain", "--untracked-files=no"], text=True):
        raise RuntimeError("PARSEC tracked sources must remain unmodified")
    downloads = root / "downloads"
    downloads.mkdir(exist_ok=True)
    archive = downloads / "parsec-3.0-input-sim.tar.gz"
    if not archive.exists():
        temporary = archive.with_suffix(".part")
        urllib.request.urlretrieve(INPUT_URL, temporary)
        temporary.replace(archive)
    if sha256(archive) != INPUT_SHA256:
        raise RuntimeError("PARSEC simulation input archive checksum mismatch")
    inputs = root / "inputs"
    inputs.mkdir(exist_ok=True)
    # Extract only the two required input archives, with no path supplied by tar.
    with tarfile.open(archive, "r:gz") as bundle:
        for name in ("x264", "freqmine"):
            payload = bundle.extractfile(f"parsec-3.0/pkgs/apps/{name}/inputs/input_simsmall.tar")
            destination = inputs / name / "simsmall"
            destination.mkdir(parents=True, exist_ok=True)
            with tarfile.open(fileobj=payload, mode="r|") as inner:
                inner.extractall(destination, filter="data")
    hooks = Path(__file__).with_name("roi_hooks.c").resolve()
    hook_include = source / "pkgs/libs/hooks/src/include"
    previous = json.loads((root / "installation.json").read_text()) if (root / "installation.json").exists() else {}
    binaries = previous.get("binaries", {})
    for variant in ("native", "gem5"):
        variant_dir = root / "build" / variant
        variant_dir.mkdir(parents=True, exist_ok=True)
        hook_object = variant_dir / "roi_hooks.o"
        log = root / "logs" / f"build-{variant}.log"
        hook_command = ["gcc", "-std=c11", "-O2", "-fno-pie", "-I" + str(hook_include)]
        if variant == "gem5":
            hook_command += ["-DTP2_GEM5", "-I" + str(args.gem5_root / "include")]
        run(hook_command + ["-c", hooks, "-o", hook_object], variant_dir, log)
        link = [str(hook_object)]
        if variant == "gem5":
            link += [str(args.gem5_root / "util/m5/build/x86/out/libm5.a")]
        cflags = f"-O2 -g -fno-pie -fno-strict-aliasing -fno-aggressive-loop-optimizations -DENABLE_PARSEC_HOOKS -DPARSEC_VERSION=3.0-beta-20150206 -I{hook_include}"
        ldflags = "-static -no-pie " + " ".join(link)
        if "x264" in args.workloads and variant == "gem5":
            x264 = variant_dir / "x264"
            if not x264.exists():
                shutil.copytree(source / "pkgs/apps/x264/src", x264)
            # Keep portable strict FP. Correctness is independently checked
            # against the original pixels in the selected lossless workload.
            x264_flags = cflags + " -fno-fast-math -ffp-contract=off"
            dual_object = variant_dir / "roi_hooks_x264.o"
            run(hook_command + ["-c", Path(__file__).with_name("roi_hooks_dual_mode.c"), "-o", dual_object], variant_dir, log)
            x264_ldflags = "-static -no-pie " + str(dual_object) + " " + str(args.gem5_root / "util/m5/build/x86/out/libm5.a")
            run(["bash", "configure", "--disable-asm", "--disable-mp4-output", "--enable-pthread",
                 "--extra-cflags=" + x264_flags, "--extra-ldflags=" + x264_ldflags], x264, log)
            run(["make", "-B", f"-j{args.jobs}", "RANLIB=ranlib", "AR=ar"], x264, log)
        if "freqmine" in args.workloads:
            freqmine = variant_dir / "freqmine"
            if not freqmine.exists():
                shutil.copytree(source / "pkgs/apps/freqmine/src", freqmine)
            # C++03 matches the age of this release; use the original OpenMP code.
            run(["make", "-B", f"-j{args.jobs}", "CXXFLAGS=" + cflags + " -std=gnu++03 -fopenmp -fpermissive",
                 "LDFLAGS=-static -no-pie", "LIBS=" + " ".join(link)], freqmine, log)
        binaries.setdefault(variant, {}).update({name: {"path": str(variant_dir / name / name),
                                   "sha256": sha256(variant_dir / name / name)}
                             for name in args.workloads if not (name == "x264" and variant == "native")})
        print("BUILT " + variant, flush=True)
    if "x264" in args.workloads:
        native_x264 = root / "build/native/x264/x264"
        native_x264.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / "build/gem5/x264/x264", native_x264)
        binaries["native"]["x264"] = {"path": str(native_x264), "sha256": sha256(native_x264)}
    input_files = {str(p.relative_to(inputs)): sha256(p) for p in inputs.rglob("*") if p.is_file()}
    metadata = {"source_url": SOURCE_URL, "source_revision": REVISION,
                "version": (source / "version").read_text().strip(),
                "input_url": INPUT_URL, "input_archive_sha256": INPUT_SHA256,
                "input_files_sha256": input_files, "binaries": binaries,
                "hook_source_sha256": sha256(hooks), "x264_assembly": False,
                "linkage": "static", "compiler_flags": cflags, "freqmine_parallelism": "OpenMP",
                "x264_extra_flags": "-fno-fast-math -ffp-contract=off",
                "x264_native_and_gem5_same_binary": True,
                "x264_hook_sha256": sha256(Path(__file__).with_name("roi_hooks_dual_mode.c")),
                "x264_parallelism": "pthreads", "input_size": "simsmall"}
    (root / "installation.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(root / "installation.json")


if __name__ == "__main__":
    main()
