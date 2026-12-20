"""The picture for the Dock: that it is there in the right form, and that only a Mac is given it."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import panel_dock


class Picture(unittest.TestCase):
    def test_the_picture_is_a_large_square_with_a_see_through_ground(self):
        data = panel_dock.ICON.read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        width, height, depth, kind = struct.unpack(">IIBB", data[16:26])
        self.assertEqual((width, height), (1024, 1024))
        self.assertEqual((depth, kind), (8, 6), "eight bits a channel, with transparency")

    def test_the_model_it_is_photographed_from_is_kept_beside_it(self):
        model = (panel_dock.ICON.parent / "model.py").read_text("utf8")
        self.assertIn("agent-inbox.png", model)
        for outside in ("http://", "https://", "urllib", "requests", "socket"):
            self.assertNotIn(outside, model)


class Dress(unittest.TestCase):
    def test_a_system_without_a_dock_is_left_alone(self):
        for platform in ("win32", "linux"):
            with self.subTest(platform=platform):
                self.assertIs(panel_dock.dress(platform=platform), False)

    def test_a_missing_picture_changes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertIs(panel_dock.dress(Path(folder) / "none.png", platform="darwin"), False)


if __name__ == "__main__":
    unittest.main()
