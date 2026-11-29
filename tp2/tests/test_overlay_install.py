import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path.home() / "arq3-gem5-test/gem5-tp2-v24.1.0.3"
INSTALLER = Path(__file__).resolve().parents[1] / "gem5/apply_gem5_overlay.py"
FILES = (
    "src/sim/futex_map.cc",
    "src/cpu/thread_context.cc",
    "src/mem/cache/replacement_policies/base.hh",
    "src/mem/cache/tags/base_set_assoc.hh",
    "src/mem/cache/replacement_policies/ReplacementPolicies.py",
    "src/mem/cache/replacement_policies/SConscript",
    "configs/common/Options.py", "configs/common/CacheConfig.py",
)


@unittest.skipUnless(SOURCE.is_dir() and shutil.which("git"), "Local pinned gem5 sources required")
class OverlayInstallerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for filename in FILES:
            content = subprocess.check_output(["git", "-C", str(SOURCE), "show", "v24.1.0.3:" + filename])
            destination = self.root / filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
        self.git("init", "--quiet")
        self.git("add", ".")
        self.git("-c", "user.name=TP2 unit test", "-c", "user.email=tp2-test@example.invalid",
                 "commit", "--quiet", "-m", "Isolated test fixture")
        self.git("tag", "v24.1.0.3")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], check=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def apply(self, *args):
        return subprocess.run([sys.executable, str(INSTALLER), str(self.root), *args],
                              capture_output=True, text=True)

    def snapshot(self):
        return {str(path.relative_to(self.root)): path.read_bytes()
                for path in self.root.rglob("*") if path.is_file() and ".git" not in path.parts}

    def test_fresh_apply_and_reapply_preserve_exact_contents(self):
        first = self.apply()
        self.assertEqual(first.returncode, 0, first.stderr)
        before = self.snapshot()
        again = self.apply()
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.apply("--check").returncode, 0)

    def test_check_does_not_apply_missing_overlay(self):
        before = self.snapshot()
        self.assertNotEqual(self.apply("--check").returncode, 0)
        self.assertEqual(self.snapshot(), before)

    def test_previous_domain_classifier_is_upgraded_without_touching_other_files(self):
        self.assertEqual(self.apply().returncode, 0)
        relative = "src/mem/cache/replacement_policies/treasure_domain.hh"
        previous = INSTALLER.parent / "legacy/treasure_domain_v1.hh"
        (self.root / relative).write_bytes(previous.read_bytes())
        before = self.snapshot()
        self.assertNotEqual(self.apply("--check").returncode, 0)
        result = self.apply()
        self.assertEqual(result.returncode, 0, result.stderr)
        after = self.snapshot()
        self.assertNotEqual(before[relative], after[relative])
        self.assertEqual({k:v for k,v in before.items() if k != relative},
                         {k:v for k,v in after.items() if k != relative})

    def test_unrecognized_edit_is_not_overwritten(self):
        target = self.root / FILES[0]
        target.write_bytes(target.read_bytes() + b"\n// User edit outside the overlay\n")
        before = self.snapshot()
        result = self.apply()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Refusing to overwrite", result.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_unrelated_file_is_preserved_without_partial_application(self):
        (self.root / "personal-note.txt").write_text("not part of TP2", encoding="utf-8")
        before = self.snapshot()
        result = self.apply()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unrelated", result.stderr)
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
