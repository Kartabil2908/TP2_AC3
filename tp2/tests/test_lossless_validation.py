import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "parsec"))
from validate_gem5 import validate_lossless_video


class LosslessReferenceTests(unittest.TestCase):
    def reject_decodes(self, decodes):
        decoder = SimpleNamespace(get_ffmpeg_exe=lambda: "test-decoder")
        with patch.dict(sys.modules, {"imageio_ffmpeg": decoder}), patch(
                "validate_gem5.subprocess.check_output", side_effect=decodes):
            with self.assertRaisesRegex(RuntimeError, "original input"):
                validate_lossless_video(Path("source.y4m"), Path("native.264"), Path("gem5.264"), 2)

    def test_equal_outputs_cannot_validate_a_shared_error(self):
        original = bytes(691200)
        wrong = b"\1" + original[1:]
        self.reject_decodes([original, wrong, wrong])

    def test_correct_native_does_not_hide_a_simulated_pixel_error(self):
        original = bytes(691200)
        wrong = original[:-1] + b"\1"
        self.reject_decodes([original, original, wrong])

    def test_one_frame_cannot_satisfy_a_two_frame_request(self):
        single_frame = bytes(345600)
        self.reject_decodes([single_frame, single_frame, single_frame])


if __name__ == "__main__":
    unittest.main()
