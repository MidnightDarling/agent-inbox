"""Finding the gallery's pieces and reading them."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import panel_gallery as gallery


def text(title="Moon", author="Gemini", body="░▒▓\n▓▒░", extra=""):
    return f"# title: {title}\n# author: {author}\n{extra}---\n{body}\n"


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.own, self.added = Path(tmp.name) / "own", Path(tmp.name) / "added"
        self.own.mkdir()
        self.added.mkdir()

    def write(self, folder, name, content):
        path = folder / name
        path.write_text(content, "utf8")
        return path

    def ids(self):
        return [piece["id"] for piece in gallery.gallery(self.own, self.added)]


class Reading(Folder):
    def test_a_piece_keeps_its_art_exactly_and_its_authors_name(self):
        self.write(self.own, "moon.howl.txt", text(body="  ░▒▓\n\n ▓ ", extra="# wake: grow\n# palette: amber\n"))
        piece = gallery.gallery(self.own)[0]
        self.assertEqual(piece["frames"], [{"lines": ["  ░▒▓", "", " ▓"], "hold": None}])
        self.assertEqual([piece[key] for key in ("title", "author", "wake", "palette", "cols", "rows")],
                         ["Moon", "Gemini", "grow", "amber", 5, 3])

    def test_what_the_author_says_about_the_piece_comes_with_it(self):
        self.write(self.own, "a.howl.txt", text(extra="# epigraph: one flame\n# note: I drew the dark first.\n"))
        piece = gallery.gallery(self.own)[0]
        self.assertEqual((piece["epigraph"], piece["note"]), ("one flame", "I drew the dark first."))

    def test_frames_and_how_long_each_is_held(self):
        self.write(self.own, "cat.howl.txt", text(body="=== FRAME 1.4s ===\nA\n=== FRAME 300ms ===\nB\n=== FRAME ===\nC"))
        self.assertEqual(gallery.gallery(self.own)[0]["frames"],
                         [{"lines": ["A"], "hold": 1400}, {"lines": ["B"], "hold": 300}, {"lines": ["C"], "hold": None}])

    def test_the_page_is_told_which_characters_are_wide(self):
        self.write(self.own, "a.howl.txt", text(body="じ✨░じ"))
        piece = gallery.gallery(self.own)[0]
        self.assertEqual((sorted(piece["wide"]), piece["cols"]), (sorted("じ✨"), 7))
        self.assertEqual(gallery.columns("e\u0301☁\ufe0f"), 2, "a sign that only changes the one before it takes no room")

    def test_wide_characters_take_two_columns(self):
        self.write(self.own, "cat.howl.txt", text(body="じし"))
        self.assertEqual(gallery.gallery(self.own)[0]["cols"], 4)

    def test_art_without_a_header_is_shown_and_named_after_its_file(self):
        self.write(self.added, "void_scarab.txt", "# # #\n ▓\n")
        piece = gallery.gallery(self.added)[0]
        self.assertEqual((piece["title"], piece["author"], piece["frames"][0]["lines"]), ("void scarab", "", ["# # #", " ▓"]))

    def test_a_crooked_edge_is_no_reason_to_leave_a_piece_out(self):
        self.write(self.own, "a.howl.txt", text(body="╔══╗\n║  ║ \n╚═══╝"))
        self.assertEqual(self.ids(), ["a"])

    def test_what_cannot_be_drawn_is_left_out_and_the_rest_is_shown(self):
        self.write(self.added, "esc.howl.txt", text(body="\x1b[31mred"))
        self.write(self.added, "empty.howl.txt", text(body=" \n"))
        self.write(self.added, "vast.howl.txt", text(body="█" * (gallery.WIDEST + 1)))
        self.write(self.added, "tall.howl.txt", text(body="█\n" * (gallery.TALLEST + 1)))
        (self.added / "bytes.txt").write_bytes(b"\xff\xfe\x00")
        (self.added / "huge.txt").write_bytes(b"a" * (gallery.LARGEST + 1))
        (self.added / "folder.txt").mkdir()
        self.write(self.added, "endless.howl.txt", text(body="=== FRAME " + "9" * 400 + "ms ===\nA"))
        self.write(self.added, "good.HOWL.TXT", text())
        with self.assertLogs(level="WARNING"):
            self.assertEqual(self.ids(), ["good"])
        self.assertEqual(gallery.gallery(self.own / "missing"), [])

    def test_a_folder_that_cannot_be_listed_does_not_cost_the_others(self):
        self.write(self.own, "a.howl.txt", text())
        locked = Mock(is_dir=lambda: True, iterdir=Mock(side_effect=PermissionError))
        with self.assertLogs(level="WARNING"):
            self.assertEqual([piece["id"] for piece in gallery.gallery(self.own, locked)], ["a"])

    def test_grand_pieces_fit(self):
        self.write(self.own, "grand.howl.txt", text(body="\n".join(["█" * 150] * 110)))
        self.assertEqual(self.ids(), ["grand"])


class Moving(Folder):
    def test_a_page_beside_a_piece_of_our_own_is_played_instead_of_the_text(self):
        self.write(self.own, "sun.howl.txt", text())
        page = self.write(self.own, "sun.html", "<p>")
        self.assertEqual(gallery.gallery(self.own, self.added)[0]["page"], page.as_uri())

    def test_a_page_that_cannot_say_that_it_rests_is_known_to_be_still(self):
        for name, page in (("moves", "<p><script>go()</script>"), ("still", "<p>")):
            self.write(self.own, name + ".howl.txt", text())
            self.write(self.own, name + ".html", page)
        self.write(self.own, "text.howl.txt", text())
        self.assertEqual({piece["id"]: piece["still"] for piece in gallery.gallery(self.own)}, {"moves": False, "still": True, "text": False})

    def test_a_page_someone_added_is_never_run(self):
        self.write(self.added, "sun.howl.txt", text())
        self.write(self.added, "sun.html", "<script>")
        self.write(self.added, "alone.html", "<script>")
        pieces = gallery.gallery(self.own, self.added)
        self.assertEqual([(piece["id"], piece["page"]) for piece in pieces], [("sun", None)])

    def test_every_piece_of_our_own_gallery_can_be_shown(self):
        pieces = gallery.gallery(gallery.OWN)
        self.assertEqual(len(pieces), len(list(gallery.OWN.glob("*.howl.txt"))))
        self.assertTrue(all(piece["author"] for piece in pieces))


if __name__ == "__main__":
    unittest.main()
