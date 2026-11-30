import shutil
from pathlib import Path
import subprocess
import tempfile
import unittest


@unittest.skipUnless(shutil.which("gcc"), "A native gcc compiler is required")
class DomainCollisionNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.binary = Path(cls.temporary.name) / "domain_collision"
        source = Path(__file__).resolve().parents[1] / "benchmarks/domain_collision.c"
        subprocess.run(["gcc", "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic",
                        str(source), "-o", str(cls.binary)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_checksum(self):
        result = subprocess.run([str(self.binary), "2"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("lines=16 iterations=2 checksum=272", result.stdout)

    def test_invalid_iteration_counts_rejected(self):
        for value in ("0", "-1", "abc", "18446744073709551616"):
            with self.subTest(value=value):
                self.assertNotEqual(subprocess.run([str(self.binary), value], capture_output=True).returncode, 0)

    def test_excess_arguments_rejected(self):
        self.assertNotEqual(subprocess.run([str(self.binary), "1", "2"], capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
