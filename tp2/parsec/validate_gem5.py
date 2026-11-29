#!/usr/bin/env python3
"""Compare complete gem5 functional runs with complete native PARSEC outputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
from prepare_parsec import sha256
from validate_native import workloads


def validate_lossless_video(source, native, simulated, frames):
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    def decode(path, limit=None):
        command = [ffmpeg, "-v", "error", "-threads", "1", "-i", str(path)]
        if limit is not None:
            command += ["-frames:v", str(limit)]
        command += ["-pix_fmt", "yuv420p", "-f", "rawvideo", "-"]
        return subprocess.check_output(command)
    original = decode(source, frames)
    native_pixels, simulated_pixels = decode(native), decode(simulated)
    expected_bytes = 640 * 360 * 3 // 2 * frames
    if len(original) != expected_bytes or native_pixels != original or simulated_pixels != original:
        raise RuntimeError("Lossless x264 decoded pixels differ from the original input")
    import hashlib
    result = {"criterion": "exact decoded YUV420 pixels equal original input; bitstreams need not be identical",
              "frames": frames, "width": 640, "height": 360, "decoded_bytes": len(original),
              "source_pixels_sha256": hashlib.sha256(original).hexdigest(),
              "native_pixels_sha256": hashlib.sha256(native_pixels).hexdigest(),
              "gem5_pixels_sha256": hashlib.sha256(simulated_pixels).hexdigest(),
              "native_bitstream_sha256": sha256(native), "gem5_bitstream_sha256": sha256(simulated),
              "bitstreams_identical": sha256(native) == sha256(simulated),
              "decoder": subprocess.check_output([ffmpeg, "-version"], text=True).splitlines()[0],
              "decoder_binary_sha256": sha256(ffmpeg), "imageio_ffmpeg": imageio_ffmpeg.__version__}
    return result


def main():
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--gem5-bin", type=Path, required=True)
    parser.add_argument("--native-validation", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--timeout-seconds", type=int, default=7200)
    parser.add_argument("--workloads", nargs="+", choices=("x264", "freqmine"), default=["x264", "freqmine"])
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    source_config = Path(__file__).resolve().parent.parent / "gem5/se_parsec_roi.py"
    config = output / "config_source.py"
    config.write_bytes(source_config.read_bytes())

    def run(settings):
        folder = Path(settings["cwd"])
        folder.mkdir()
        settings_path = folder / "workload.json"
        settings_path.write_text(json.dumps(settings, indent=2) + "\n")
        command = [str(args.gem5_bin), "--outdir=" + str(folder), str(config),
                   "--validate-complete", "--workload-json=" + str(settings_path)]
        with (folder / "run.log").open("w") as log:
            log.write("COMMAND " + json.dumps(command) + "\n")
            log.flush()
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=args.timeout_seconds)
        metadata = json.loads((folder / "validation.json").read_text())
        if not metadata["completed"] or sum(x > 0 for x in metadata["retired_instructions_per_core"]) < 2:
            raise RuntimeError("Full gem5 program failed to use multiple contexts")
        native = args.native_validation / settings["name"]
        if settings["name"] == "x264":
            comparison = validate_lossless_video(Path(settings["arguments"][-1]), native / "eledream.264", folder / "eledream.264", 2)
            observed, expected = comparison["gem5_pixels_sha256"], comparison["source_pixels_sha256"]
        else:
            def histogram(log):
                return re.findall(r"^\d+$", log.read_text(), re.MULTILINE)
            observed = histogram(folder / "run.log")
            expected = histogram(native / "run.log")
            if len(expected) != 18:
                raise RuntimeError("Unexpected native frequent-itemset histogram")
            comparison = {"frequent_itemsets_by_length": observed, "native_histogram": expected}
        if observed != expected:
            raise RuntimeError("gem5 output differs from native output: " + settings["name"])
        result = {"name": settings["name"], "complete_gem5_exit": True,
                  "input_size": settings["input_size"],
                  "matches_native_output": True, "comparison": comparison,
                  "benchmark_sha256": sha256(settings["executable"]),
                  "gem5_binary_sha256": sha256(args.gem5_bin),
                  "config_sha256": sha256(config),
                  "mode": "AtomicSimpleCPU functional validation, not a timing measurement"}
        print("GEM5 COMPLETE VALIDATION PASS " + settings["name"], flush=True)
        return result

    with ThreadPoolExecutor(max_workers=2) as executor:
        selected = [w for w in workloads(args.root.resolve(), output) if w["name"] in args.workloads]
        results = list(executor.map(run, selected))
    (output / "validation_summary.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
