"""The real-video diagnostic writes images through Unicode-safe paths and reports bad input cleanly."""
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import auswerten_echt  # noqa: E402


class AuswertenEchtTest(unittest.TestCase):
    def test_images_are_written_in_a_unicode_output_folder(self):
        class Capture:
            def set(self, *_args):
                pass

            def get(self, _property):
                return 30

            def read(self):
                return True, np.zeros((24, 32, 3), dtype=np.uint8)

            def release(self):
                pass

        result = {
            "maske": np.ones((24, 32), dtype=bool),
            "karte": np.zeros((24, 32), dtype=np.uint8),
            "zuverlaessigkeit": 0.9,
            "karte_bild": np.zeros((24, 32), dtype=np.uint8),
            "kontrast": 1.2,
            "kandidaten": [("test", np.zeros((24, 32), dtype=np.uint8), 0.9, 1.2)],
            "versteckt": True,
            "grund": "test",
            "sicht_z": 1,
            "sicht_kante": 1,
        }
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "Prüfung"
            argv = ["auswerten_echt.py", "clip.mp4", str(folder), "0.1", "1.5"]
            with (
                patch.object(auswerten_echt, "versteckt", return_value=result),
                patch.object(auswerten_echt.T, "als_bild", return_value=np.zeros((24, 32, 3), dtype=np.uint8)),
                patch.object(auswerten_echt.cv2, "VideoCapture", return_value=Capture()),
                patch.object(auswerten_echt.cv2, "imwrite", side_effect=AssertionError("native path write")),
                patch.object(sys, "argv", argv),
                redirect_stdout(StringIO()),
            ):
                auswerten_echt.main()

            self.assertTrue((folder / "karten.png").is_file())
            self.assertTrue((folder / "echt.png").is_file())

    def _run_main(self, argv):
        out, err = StringIO(), StringIO()
        with patch.object(sys, "argv", argv), redirect_stdout(out), redirect_stderr(err):
            try:
                auswerten_echt.main()
            except SystemExit as exc:
                return exc.code, out.getvalue(), err.getvalue()
            except Exception as exc:
                return exc, out.getvalue(), err.getvalue()
        return 0, out.getvalue(), err.getvalue()

    def test_missing_arguments_print_usage_and_exit(self):
        code, out, err = self._run_main(["auswerten_echt.py", "clip.mp4", "out"])
        text = out + err
        self.assertNotIsInstance(code, BaseException)
        self.assertNotEqual(code, 0)
        self.assertNotIn("Traceback", text)
        self.assertIn("Aufruf:", text)
        self.assertIn("<video>", text)
        self.assertIn("<ausgabeordner>", text)
        self.assertIn("<von>", text)
        self.assertIn("<bis>", text)

    def test_invalid_arguments_print_usage_and_exit(self):
        code, out, err = self._run_main(["auswerten_echt.py", "clip.mp4", "out", "start", "2"])
        text = out + err
        self.assertNotIsInstance(code, BaseException)
        self.assertNotEqual(code, 0)
        self.assertNotIn("Traceback", text)
        self.assertIn("Aufruf:", text)

    def test_unreadable_video_prints_message_and_exits(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = str(Path(tmp) / "missing.mp4")
            code, out, err = self._run_main(["auswerten_echt.py", missing, str(Path(tmp) / "out"), "0", "2"])
            text = out + err
            self.assertNotIsInstance(code, BaseException)
            self.assertNotEqual(code, 0)
            self.assertNotIn("Traceback", text)
            self.assertTrue(
                "nicht gelesen" in text or "cannot be read" in text or "could not read" in text,
                text,
            )
            self.assertIn("missing.mp4", text)

    def test_optional_crop_and_verlauf_are_still_accepted(self):
        class Capture:
            def set(self, *_args):
                pass

            def get(self, _property):
                return 30

            def read(self):
                return True, np.zeros((24, 32, 3), dtype=np.uint8)

            def release(self):
                pass

        result = {
            "maske": np.ones((24, 32), dtype=bool),
            "karte": np.zeros((24, 32), dtype=np.uint8),
            "zuverlaessigkeit": 0.9,
            "karte_bild": np.zeros((24, 32), dtype=np.uint8),
            "kontrast": 1.2,
            "kandidaten": [("test", np.zeros((24, 32), dtype=np.uint8), 0.9, 1.2)],
            "versteckt": True,
            "grund": "test",
            "sicht_z": 1,
            "sicht_kante": 1,
        }
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "out"
            argv = ["auswerten_echt.py", "clip.mp4", str(folder), "0.1", "1.5", "4,5,16,12", "--verlauf"]
            with (
                patch.object(auswerten_echt, "versteckt", return_value=result) as hidden,
                patch.object(auswerten_echt, "verlauf", return_value="ok") as course,
                patch.object(auswerten_echt.T, "als_bild", return_value=np.zeros((24, 32, 3), dtype=np.uint8)),
                patch.object(auswerten_echt.cv2, "VideoCapture", return_value=Capture()),
                patch.object(sys, "argv", argv),
                redirect_stdout(StringIO()),
            ):
                auswerten_echt.main()

            hidden.assert_called_once()
            self.assertEqual(hidden.call_args.args[4], [4, 5, 16, 12])
            course.assert_called_once()
            self.assertEqual(course.call_args.kwargs["ausschnitt"], [4, 5, 16, 12])
            self.assertTrue((folder / "karten.png").is_file())
            self.assertTrue((folder / "echt.png").is_file())


if __name__ == "__main__":
    unittest.main()
