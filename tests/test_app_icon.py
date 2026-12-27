"""The app's icon, and the script that draws it. No Chrome is started."""
import importlib.util
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch
from zlib import decompress

import build_macos


def drawing():
    """The script that draws the icon. It lies beside it, outside the folders the tests import from."""
    spec = importlib.util.spec_from_file_location("draw", build_macos.PICTURE.with_name("draw.py"))
    draw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(draw)
    return draw


def channel(png, which):
    """One of the four channels of a PNG with eight bits each, as its rows. Each is packed on its own, so the others can wait."""
    wide, tall = struct.unpack(">II", png[16:24])
    at, packed = 8, b""
    while at < len(png):
        long = struct.unpack_from(">I", png, at)[0]
        packed += png[at + 8:at + 8 + long] if png[at + 4:at + 8] == b"IDAT" else b""
        at += 12 + long
    data, above, rows = decompress(packed), bytes(wide), []
    for start in range(0, tall * (4 * wide + 1), 4 * wide + 1):
        way, row, left, corner = data[start], bytearray(data[start + 1 + which:start + 1 + 4 * wide:4]), 0, 0
        for x, up in enumerate(above):
            nearest = min((left, up, corner), key=lambda side: abs(left + up - corner - side)) if way == 4 else 0
            left = row[x] = (row[x] + (0, left, up, (left + up) // 2, nearest)[way]) & 255
            corner = up
        rows.append(bytes(row))
        above = rows[-1]
    return rows


class Icon(unittest.TestCase):
    def test_it_was_drawn_from_what_lies_here_now(self):
        draw = drawing()
        self.assertEqual(draw.STAMP.read_text("utf8").strip(), draw.stamp(), "run scripts/macos/image/draw.py and commit what it draws")

    def test_the_icon_is_a_large_square_with_a_see_through_ground(self):
        data = build_macos.PICTURE.read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">IIBB", data[16:26]), (1024, 1024, 8, 6))

    def test_the_figure_stands_on_a_tile_with_the_corners_of_a_macs_icons(self):
        data = build_macos.PICTURE.read_bytes()
        alpha, green = channel(data, 3), channel(data, 1)
        self.assertEqual({alpha[y][x] for x in (0, 1023) for y in (0, 1023)}, {0})
        self.assertEqual({alpha[104][512], alpha[919][512], alpha[512][104], alpha[512][919], alpha[512][512]}, {255})
        # On the way in from the corner a tile with square corners would begin at 100, ours does at 145, and one with plain
        # round corners, as a Chrome that does not know `corner-shape` draws it, at 154.
        self.assertEqual((alpha[135][135], alpha[149][149]), (0, 255))
        self.assertGreater(sum(sum(value > 200 for value in row) for row in green), 20000, "the figure and its lit keys")


class Drawing(unittest.TestCase):
    """What the script does when Chrome fails it."""

    WHOLE = b"\x89PNG\r\n\x1a\n made up \0\0\0\0IEND\xaeB`\x82"

    def setUp(self):
        self.draw = drawing()
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_an_icon_that_was_written_counts_though_chrome_hung_on_its_way_out(self):
        def hang(*_, **options):
            (self.folder / "icon.png").write_bytes(written)
            raise subprocess.TimeoutExpired("chrome", options["timeout"])
        with patch.object(self.draw.subprocess, "run", side_effect=hang):
            written = self.WHOLE
            self.assertEqual(self.draw.icon(self.folder), self.WHOLE)
            written = self.WHOLE[:-9]
            with self.assertRaisesRegex(SystemExit, "no whole picture"):
                self.draw.icon(self.folder)

    def test_the_icon_there_is_stays_when_the_new_one_fails(self):
        for name in ("icon.png", "drawn.sha256"):
            (self.folder / name).write_bytes(b"good")
        with patch.multiple(self.draw, HERE=self.folder, STAMP=self.folder / "drawn.sha256", icon=Mock(side_effect=SystemExit("no whole picture"))):
            with self.assertRaises(SystemExit):
                self.draw.main()
        self.assertEqual({path.read_bytes() for path in self.folder.iterdir()}, {b"good"})


if __name__ == "__main__":
    unittest.main()
