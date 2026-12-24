"""Finding the gallery's pieces and reading them."""
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unicodedata
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import panel_gallery as gallery

PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "howl" / "skills" / "howl" / "scripts"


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

    def test_a_piece_says_who_it_was_made_with_and_on_which_day(self):
        self.write(self.own, "a.howl.txt", text(extra="# with: Ada\n# date: 2026-12-19\n"))
        self.write(self.own, "b.howl.txt", text())
        said = [(piece["with"], piece["date"]) for piece in gallery.gallery(self.own)]
        self.assertEqual(said, [("Ada", "2026-12-19"), ("", "")])

    def test_a_day_that_is_no_day_is_not_passed_on(self):
        days = ("2026-13-40", "2026-02-30", "yesterday", "20261219", "2026-12-19T10:00", "2026-W51-6", "\uff12026-12-19", "19.12.2026")
        for at, day in enumerate(days):
            self.write(self.own, f"{at}.howl.txt", text(extra=f"# date: {day}\n"))
        self.assertEqual({piece["date"] for piece in gallery.gallery(self.own)}, {""})
        self.assertEqual(len(gallery.gallery(self.own)), len(days), "the piece itself still hangs")

    def test_a_folder_that_cannot_be_listed_does_not_cost_the_others(self):
        self.write(self.own, "a.howl.txt", text())
        locked = Mock(is_dir=lambda: True, iterdir=Mock(side_effect=PermissionError))
        with self.assertLogs(level="WARNING"):
            self.assertEqual([piece["id"] for piece in gallery.gallery(self.own, locked)], ["a"])

    def test_frames_and_how_long_each_is_held(self):
        self.write(self.own, "cat.howl.txt", text(body="=== FRAME 1.4s ===\nA\n=== FRAME 300ms ===\nB\n=== FRAME ===\nC"))
        self.assertEqual(gallery.gallery(self.own)[0]["frames"],
                         [{"lines": ["A"], "hold": 1400}, {"lines": ["B"], "hold": 300}, {"lines": ["C"], "hold": None}])

    def test_a_piece_can_say_how_fast_its_frames_go(self):
        body = "=== FRAME 1s ===\nA\n=== FRAME ===\nB"
        for fps, hold in (("2", 500), ("0.5", 2000), ("fast", None), ("0", None), ("900", None), ("nan", None)):
            self.write(self.own, "a.howl.txt", text(body=body, extra=f"# fps: {fps}\n"))
            self.assertEqual([frame["hold"] for frame in gallery.gallery(self.own)[0]["frames"]], [1000, hold], fps)

    def test_a_frame_left_blank_on_purpose_is_kept(self):
        self.write(self.own, "blink.howl.txt", text(body="=== FRAME ===\nX\n=== FRAME ===\n   "))
        self.assertEqual([frame["lines"] for frame in gallery.gallery(self.own)[0]["frames"]], [["X"], []])
        self.write(self.own, "blink.howl.txt", text(body="=== FRAME ===\n  \n=== FRAME ===\n   "))
        with self.assertLogs(level="WARNING"):
            self.assertEqual(gallery.gallery(self.own), [])

    def test_a_remark_in_the_header_is_not_part_of_the_art(self):
        self.write(self.own, "a.howl.txt", "# name: Moon\n# drawn at night\n#\n# author: Gemini\n---\n▓\n")
        piece = gallery.gallery(self.own)[0]
        self.assertEqual((piece["title"], piece["author"], piece["frames"][0]["lines"]), ("Moon", "Gemini", ["▓"]))

    def test_a_long_crooked_frame_mark_is_read_in_no_time(self):
        self.write(self.own, "a.howl.txt", text(body="=== FRAME" + " " * 200_000 + "x"))
        start = time.monotonic()
        self.assertEqual(self.ids(), ["a"])
        self.assertLess(time.monotonic() - start, 1)

    def test_each_kind_of_character_is_looked_up_once_however_large_the_piece(self):
        """The wake screen waits three seconds for the gallery and no longer. A moving piece may hold a million characters."""
        self.write(self.own, "a.howl.txt", text(body="\n".join(["@~. じ░" * 200] * 60)))
        with patch.object(gallery, "unicodedata", Mock(wraps=unicodedata)) as looked:
            self.assertEqual(self.ids(), ["a"])
        kinds = len(set((self.own / "a.howl.txt").read_text("utf8")))
        self.assertLessEqual(looked.category.call_count, 2 * kinds)
        self.assertLessEqual(looked.east_asian_width.call_count, kinds)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "only where there are named pipes")
    def test_what_is_not_a_file_is_never_opened(self):
        os.mkfifo(self.own / "waiting.txt")
        self.write(self.own, "a.howl.txt", text())
        found = []
        threading.Thread(target=lambda: found.extend(self.ids()), daemon=True).start()
        for _ in range(40):
            if found:
                break
            time.sleep(.05)
        self.assertEqual(found, ["a"])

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
        (self.added / "bytes.txt").write_bytes(b"\xff\xfe\x00")
        (self.added / "huge.txt").write_bytes(b"a" * (gallery.LARGEST + 1))
        (self.added / "folder.txt").mkdir()
        self.write(self.added, "endless.howl.txt", text(body="=== FRAME " + "9" * 400 + "ms ===\nA"))
        self.write(self.added, "good.HOWL.TXT", text())
        with self.assertLogs(level="WARNING"):
            self.assertEqual(self.ids(), ["good"])
        self.assertEqual(gallery.gallery(self.own / "missing"), [])

    def test_grand_and_many_framed_pieces_fit_without_dimension_caps(self):
        self.write(self.own, "grand.howl.txt", text(body="\n".join(["█" * 340] * 230)))
        frames_body = "\n".join(f"=== FRAME 80ms ===\n{'░' * 40} {idx}" for idx in range(140))
        self.write(self.own, "kinetic.howl.txt", text(body=frames_body))
        pieces = {piece["id"]: piece for piece in gallery.gallery(self.own)}
        self.assertEqual((pieces["grand"]["cols"], pieces["grand"]["rows"]), (340, 230))
        self.assertEqual(len(pieces["kinetic"]["frames"]), 140)


class Whose(Folder):
    def test_a_piece_says_whether_it_is_theirs_and_when_it_was_left(self):
        self.write(self.own, "sun.howl.txt", text())
        left = self.write(self.added, "moon.howl.txt", text())
        os.utime(left, (700, 700))
        pieces = {piece["id"]: (piece["theirs"], piece["at"]) for piece in gallery.gallery(self.own, self.added)}
        self.assertEqual(pieces, {"sun": (False, None), "moon": (True, 700)})


    def test_a_piece_carries_the_print_of_what_it_holds(self):
        self.write(self.added, "one.howl.txt", text())
        self.write(self.added, "same.howl.txt", text())
        self.write(self.added, "other.howl.txt", text(body="▓"))
        prints = {piece["id"]: piece["print"] for piece in gallery.gallery(self.own, self.added)}
        self.assertEqual(prints["one"], prints["same"])
        self.assertNotEqual(prints["one"], prints["other"])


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


class Added(Folder):
    def test_where_the_plugin_leaves_pieces_is_where_they_are_looked_for(self):
        share = {"XDG_DATA_HOME": str(self.own)}
        self.assertEqual(gallery.added("linux", share), self.own / "Howlbox" / "gallery")
        (self.own / "howlbox" / "gallery").mkdir(parents=True)
        self.assertTrue(gallery.added("linux", share).is_dir(), "the plugin's first name for the folder still counts")
        self.assertEqual(gallery.added("linux", {"XDG_DATA_HOME": "not/whole"}), Path.home() / ".local" / "share" / "Howlbox" / "gallery")

    def test_the_plugin_and_the_panel_agree_on_the_folder(self):
        with patch.object(sys, "path", [str(PLUGIN), *sys.path]):
            import howl_gallery
        share = {"XDG_DATA_HOME": str(self.own), "LOCALAPPDATA": str(self.own)}
        for made in ((), ("howlbox",), ("howlbox", "Howlbox")):
            for name in made:
                (self.own / name / "gallery").mkdir(parents=True, exist_ok=True)
            for platform in ("linux", "darwin", "win32"):
                for named in ({}, {gallery.FOLDER: "/tmp/named"}, {"XDG_DATA_HOME": "not/whole"}):
                    with self.subTest(made=made, platform=platform, named=named), patch.object(sys, "platform", platform), \
                            patch.dict(os.environ, {**share, **named}):
                        if gallery.FOLDER not in named:
                            os.environ.pop(gallery.FOLDER, None)
                        self.assertEqual(howl_gallery.default_gallery_dir(), gallery.added(platform, os.environ))


if __name__ == "__main__":
    unittest.main()
