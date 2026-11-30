import argparse
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tp2.gem5.run_tp2_spec import load_manifest, run_one, validate_workloads


class SpecRunnerTests(unittest.TestCase):
    def make_manifest(self, root):
        executable_dir = root / "bin"
        executable_dir.mkdir()
        workloads = []
        for name, profile in (
            ("mcf", "Memory-intensive"),
            ("gcc", "Compute-intensive"),
            ("perlbench", "Compute-intensive"),
        ):
            executable = executable_dir / name
            executable.write_bytes(b"\x7fELF" + name.encode("ascii"))
            cwd = root / "data" / name
            cwd.mkdir(parents=True)
            (cwd / "input.dat").write_text(name, encoding="utf-8")
            workloads.append(
                {
                    "name": name,
                    "profile": profile,
                    "executable": str(executable.relative_to(root)),
                    "argv": ["input.dat"],
                    "cwd": str(cwd.relative_to(root)),
                    "inputs": ["input.dat"],
                }
            )
        manifest_path = root / "manifest.json"
        manifest_path.write_text(
            json.dumps({"schema_version": 1, "workloads": workloads}),
            encoding="utf-8",
        )
        return manifest_path

    def test_validates_all_three_workloads_and_records_hashes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest_path = self.make_manifest(root)
            manifest = load_manifest(manifest_path)

            validated = validate_workloads(manifest, root)

        self.assertEqual([item["name"] for item in validated], ["mcf", "gcc", "perlbench"])
        self.assertEqual(len(validated[0]["executable_sha256"]), 64)
        self.assertEqual(len(validated[0]["input_sha256"]["input.dat"]), 64)

    def test_manifest_must_include_all_required_benchmarks(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest_path = self.make_manifest(root)
            manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_data["workloads"].pop()
            manifest_path.write_text(json.dumps(manifest_data), encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "must include mcf, gcc and perlbench"):
                load_manifest(manifest_path)

    def test_rejects_unexpected_workload_profile(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest_path = self.make_manifest(root)
            manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_data["workloads"][0]["profile"] = "Unknown"
            manifest_path.write_text(json.dumps(manifest_data), encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "Unexpected profile"):
                load_manifest(manifest_path)

    def test_rejects_non_linux_executable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest_path = self.make_manifest(root)
            manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            executable = root / manifest_data["workloads"][0]["executable"]
            executable.write_bytes(b"MZ-not-linux")

            with self.assertRaisesRegex(RuntimeError, "Linux ELF"):
                validate_workloads(
                    load_manifest(manifest_path),
                    root,
                )

    def test_rejects_input_outside_working_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest_path = self.make_manifest(root)
            manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_data["workloads"][0]["inputs"] = ["../../bin/mcf"]
            manifest_path.write_text(json.dumps(manifest_data), encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "input must be inside its cwd"):
                validate_workloads(load_manifest(manifest_path), root)

    def test_run_uses_private_copy_of_inputs_for_each_policy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest_path = self.make_manifest(root)
            workload = validate_workloads(load_manifest(manifest_path), root)[0]
            gem5_root = root / "gem5"
            gem5_root.mkdir()
            gem5_binary = root / "gem5.opt"
            gem5_binary.touch()
            config = root / "se_spec_roi.py"
            config.touch()
            output_root = root / "results"
            output_root.mkdir()
            args = argparse.Namespace(
                warmup_insts=10,
                roi_insts=100,
                l1i_size="32KiB",
                l1d_size="64KiB",
                l1_assoc=8,
                l2_size="2MiB",
                l2_assoc=16,
                cacheline_size=64,
                timeout=60,
            )

            def fake_gem5(command, **kwargs):
                self.assertEqual(kwargs["cwd"], gem5_root)
                run_dir = Path(command[1].split("=", 1)[1])
                (run_dir / "stats.txt").write_text("stats", encoding="utf-8")
                (run_dir / "roi.json").write_text(
                    json.dumps({"completed": True, "roi_insts_actual": 100}),
                    encoding="utf-8",
                )
                return type("Completed", (), {
                    "returncode": 0,
                    "stdout": "",
                    "stderr": "",
                })()

            with patch(
                "tp2.gem5.run_tp2_spec.subprocess.run",
                side_effect=fake_gem5,
            ):
                result = run_one(
                    gem5_root,
                    gem5_binary,
                    config,
                    output_root,
                    workload,
                    1,
                    "lru",
                    args,
                )

            run_dir = output_root / "mcf" / "rep1" / "lru"
            self.assertEqual((run_dir / "work" / "input.dat").read_text(), "mcf")
            run_config = json.loads((run_dir / "workload.json").read_text())
            self.assertEqual(run_config["cwd"], str(run_dir / "work"))
            self.assertEqual(result["stats"], "mcf/rep1/lru/stats.txt")


if __name__ == "__main__":
    unittest.main()
