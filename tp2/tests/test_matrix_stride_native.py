import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which("gcc"), "A native gcc compiler is required")
class MatrixStrideNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.binary = Path(cls.temporary.name) / "matrix_stride"
        source = Path(__file__).resolve().parents[1] / "benchmarks/matrix_stride.c"
        subprocess.run(["gcc", "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror",
                        "-pedantic", str(source), "-o", str(cls.binary)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def run_case(self, *arguments):
        return subprocess.run([str(self.binary), *map(str, arguments)], capture_output=True, text=True)

    def test_checksum(self):
        result = self.run_case(8, 32, 4, 2)
        self.assertEqual(result.returncode, 0)
        self.assertIn("bytes=2048 checksum=48768", result.stdout)

    def test_sequential_checksum(self):
        result = self.run_case(2, 4, 1, 3)
        self.assertEqual(result.returncode, 0)
        self.assertIn("checksum=112", result.stdout)

    def test_zero_dimensions_rejected(self):
        self.assertNotEqual(self.run_case(0, 32, 4, 2).returncode, 0)

    def test_negative_and_noninteger_arguments_rejected(self):
        for value in ("-1", "abc", "1.5"):
            with self.subTest(value=value):
                self.assertNotEqual(self.run_case(value, 32, 4, 2).returncode, 0)

    def test_allocation_overflow_rejected(self):
        self.assertNotEqual(self.run_case(2 ** 63, 4, 1, 1).returncode, 0)

    def test_excess_arguments_rejected(self):
        self.assertNotEqual(self.run_case(1, 1, 1, 1, 1).returncode, 0)


if __name__ == "__main__":
    unittest.main()
