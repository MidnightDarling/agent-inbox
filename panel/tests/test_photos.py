"""The photos of Grok's bots, from made-up files."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import panel_photos  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"made up"


class Photos(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.photos = panel_photos.Photos(self.folder)

    def test_a_photo_is_handed_over_as_an_address_the_page_can_show(self):
        (self.folder / "0a1b").write_bytes(PNG)
        found = self.photos({"grok:0a1b"})
        self.assertEqual(list(found), ["grok:0a1b"])
        self.assertTrue(found["grok:0a1b"]["picture"].startswith("data:image/png;base64,"))

    def test_one_that_is_missing_or_no_picture_is_left_out(self):
        (self.folder / "text").write_text("not a picture")
        self.assertEqual(self.photos({"grok:gone", "grok:text"}), {})

    def test_a_photo_that_changed_is_read_again_and_one_that_did_not_is_not(self):
        path = self.folder / "0a1b"
        path.write_bytes(PNG)
        first = self.photos({"grok:0a1b"})
        self.assertIs(self.photos({"grok:0a1b"})["grok:0a1b"]["picture"], first["grok:0a1b"]["picture"])
        path.write_bytes(PNG + b", another")
        os.utime(path, (1, 1))
        self.assertNotEqual(self.photos({"grok:0a1b"}), first)

    def test_only_a_plain_name_is_taken_for_a_file(self):
        named = lambda key, kind="file": panel_photos.photo_name({"avatarPhoto": {"kind": kind, "key": key}})
        self.assertEqual(named("0a1b"), "0a1b")
        for key in ("../0a1b", "a/b", "", ".", "a" * 129, 7, None):
            self.assertIsNone(named(key))
        self.assertIsNone(named("0a1b", "url"))
        for row in ({}, {"avatarPhoto": None}, {"avatarPhoto": "0a1b"}):
            self.assertIsNone(panel_photos.photo_name(row))


if __name__ == "__main__":
    unittest.main()
