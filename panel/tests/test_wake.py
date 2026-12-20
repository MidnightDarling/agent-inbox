"""Finding a piece for the wake screen, sizing its window, and giving way to the panel."""
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app
import panel_closing
import panel_wake as wake

SCREEN = Mock(x=0, y=0, width=1440, height=900)
PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "howl-ascii" / "skills" / "howl-ascii" / "scripts"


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
        return [piece["id"] for piece in wake.gallery(self.own, self.added)]


class Reading(Folder):
    def test_a_piece_keeps_its_art_exactly_and_its_authors_name(self):
        self.write(self.own, "moon.howl.txt", text(body="  ░▒▓\n\n ▓ ", extra="# wake: grow\n# palette: amber\n"))
        piece = wake.gallery(self.own)[0]
        self.assertEqual(piece["frames"], [{"lines": ["  ░▒▓", "", " ▓"], "hold": None}])
        self.assertEqual([piece[key] for key in ("title", "author", "wake", "palette", "cols", "rows")],
                         ["Moon", "Gemini", "grow", "amber", 5, 3])

    def test_frames_and_how_long_each_is_held(self):
        self.write(self.own, "cat.howl.txt", text(body="=== FRAME 1.4s ===\nA\n=== FRAME 300ms ===\nB\n=== FRAME ===\nC"))
        self.assertEqual(wake.gallery(self.own)[0]["frames"],
                         [{"lines": ["A"], "hold": 1400}, {"lines": ["B"], "hold": 300}, {"lines": ["C"], "hold": None}])

    def test_a_piece_can_say_how_fast_its_frames_go(self):
        body = "=== FRAME 1s ===\nA\n=== FRAME ===\nB"
        for fps, hold in (("2", 500), ("0.5", 2000), ("fast", None), ("0", None), ("900", None), ("nan", None)):
            self.write(self.own, "a.howl.txt", text(body=body, extra=f"# fps: {fps}\n"))
            self.assertEqual([frame["hold"] for frame in wake.gallery(self.own)[0]["frames"]], [1000, hold], fps)

    def test_a_frame_left_blank_on_purpose_is_kept(self):
        self.write(self.own, "blink.howl.txt", text(body="=== FRAME ===\nX\n=== FRAME ===\n   "))
        self.assertEqual([frame["lines"] for frame in wake.gallery(self.own)[0]["frames"]], [["X"], []])
        self.write(self.own, "blink.howl.txt", text(body="=== FRAME ===\n  \n=== FRAME ===\n   "))
        with self.assertLogs(level="WARNING"):
            self.assertEqual(wake.gallery(self.own), [])

    def test_a_remark_in_the_header_is_not_part_of_the_art(self):
        self.write(self.own, "a.howl.txt", "# name: Moon\n# drawn at night\n#\n# author: Gemini\n---\n▓\n")
        piece = wake.gallery(self.own)[0]
        self.assertEqual((piece["title"], piece["author"], piece["frames"][0]["lines"]), ("Moon", "Gemini", ["▓"]))

    def test_a_long_crooked_frame_mark_is_read_in_no_time(self):
        self.write(self.own, "a.howl.txt", text(body="=== FRAME" + " " * 200_000 + "x"))
        start = time.monotonic()
        with self.assertLogs(level="WARNING"):
            wake.gallery(self.own)
        self.assertLess(time.monotonic() - start, 1)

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
        piece = wake.gallery(self.own)[0]
        self.assertEqual((sorted(piece["wide"]), piece["cols"]), (sorted("じ✨"), 7))
        self.assertEqual(wake.columns("e\u0301☁\ufe0f"), 2, "a sign that only changes the one before it takes no room")

    def test_wide_characters_take_two_columns(self):
        self.write(self.own, "cat.howl.txt", text(body="じし"))
        self.assertEqual(wake.gallery(self.own)[0]["cols"], 4)

    def test_art_without_a_header_is_shown_and_named_after_its_file(self):
        self.write(self.added, "void_scarab.txt", "# # #\n ▓\n")
        piece = wake.gallery(self.added)[0]
        self.assertEqual((piece["title"], piece["author"], piece["frames"][0]["lines"]), ("void scarab", "", ["# # #", " ▓"]))

    def test_a_crooked_edge_is_no_reason_to_leave_a_piece_out(self):
        self.write(self.own, "a.howl.txt", text(body="╔══╗\n║  ║ \n╚═══╝"))
        self.assertEqual(self.ids(), ["a"])

    def test_what_cannot_be_drawn_is_left_out_and_the_rest_is_shown(self):
        self.write(self.added, "esc.howl.txt", text(body="\x1b[31mred"))
        self.write(self.added, "empty.howl.txt", text(body=" \n"))
        self.write(self.added, "vast.howl.txt", text(body="█" * (wake.WIDEST + 1)))
        self.write(self.added, "tall.howl.txt", text(body="█\n" * (wake.TALLEST + 1)))
        (self.added / "bytes.txt").write_bytes(b"\xff\xfe\x00")
        (self.added / "huge.txt").write_bytes(b"a" * (wake.LARGEST + 1))
        (self.added / "folder.txt").mkdir()
        self.write(self.added, "endless.howl.txt", text(body="=== FRAME " + "9" * 400 + "ms ===\nA"))
        self.write(self.added, "good.HOWL.TXT", text())
        with self.assertLogs(level="WARNING"):
            self.assertEqual(self.ids(), ["good"])
        self.assertEqual(wake.gallery(self.own / "missing"), [])

    def test_grand_pieces_fit(self):
        self.write(self.own, "grand.howl.txt", text(body="\n".join(["█" * 150] * 110)))
        self.assertEqual(self.ids(), ["grand"])


class Moving(Folder):
    def test_a_page_beside_a_piece_of_our_own_is_played_instead_of_the_text(self):
        self.write(self.own, "sun.howl.txt", text())
        page = self.write(self.own, "sun.html", "<p>")
        self.assertEqual(wake.gallery(self.own, self.added)[0]["page"], page.as_uri())

    def test_a_page_that_cannot_say_that_it_rests_is_known_to_be_still(self):
        for name, page in (("moves", "<p><script>go()</script>"), ("still", "<p>")):
            self.write(self.own, name + ".howl.txt", text())
            self.write(self.own, name + ".html", page)
        self.write(self.own, "text.howl.txt", text())
        self.assertEqual({piece["id"]: piece["still"] for piece in wake.gallery(self.own)}, {"moves": False, "still": True, "text": False})

    def test_a_page_someone_added_is_never_run(self):
        self.write(self.added, "sun.howl.txt", text())
        self.write(self.added, "sun.html", "<script>")
        self.write(self.added, "alone.html", "<script>")
        pieces = wake.gallery(self.own, self.added)
        self.assertEqual([(piece["id"], piece["page"]) for piece in pieces], [("sun", None)])

    def test_every_piece_of_our_own_gallery_can_be_shown(self):
        pieces = wake.gallery(wake.OWN)
        self.assertEqual(len(pieces), len(list(wake.OWN.glob("*.howl.txt"))))
        self.assertTrue(all(piece["author"] for piece in pieces))


class Added(Folder):
    def test_where_the_plugin_leaves_pieces_is_where_they_are_looked_for(self):
        share = {"XDG_DATA_HOME": str(self.own)}
        self.assertEqual(wake.added("linux", share), self.own / "Howlbox" / "gallery")
        (self.own / "howlbox" / "gallery").mkdir(parents=True)
        self.assertTrue(wake.added("linux", share).is_dir(), "the plugin's first name for the folder still counts")
        self.assertEqual(wake.added("linux", {"XDG_DATA_HOME": "not/whole"}), Path.home() / ".local" / "share" / "Howlbox" / "gallery")

    def test_the_plugin_and_the_panel_agree_on_the_folder(self):
        with patch.object(sys, "path", [str(PLUGIN), *sys.path]):
            import howl_gallery
        share = {"XDG_DATA_HOME": str(self.own), "LOCALAPPDATA": str(self.own)}
        for made in ((), ("howlbox",), ("howlbox", "Howlbox")):
            for name in made:
                (self.own / name / "gallery").mkdir(parents=True, exist_ok=True)
            for platform in ("linux", "darwin", "win32"):
                for named in ({}, {wake.FOLDER: "/tmp/named"}, {"XDG_DATA_HOME": "not/whole"}):
                    with self.subTest(made=made, platform=platform, named=named), patch.object(sys, "platform", platform), \
                            patch.dict(os.environ, {**share, **named}):
                        if wake.FOLDER not in named:
                            os.environ.pop(wake.FOLDER, None)
                        self.assertEqual(howl_gallery.default_gallery_dir(), wake.added(platform, os.environ))

    def test_the_last_piece_is_kept_in_a_file_of_its_own(self):
        self.assertIsNone(wake.last(self.own))
        wake.keep(self.own, "mond-ü")
        self.assertEqual(wake.last(self.own), "mond-ü")
        self.assertFalse((self.own / "panel.json").exists(), "the settings belong to whoever changes them")


class Turns(unittest.TestCase):
    def test_each_start_shows_the_next_piece(self):
        pieces = [{"id": name} for name in "abc"]
        self.assertEqual([wake.after(pieces, last)["id"] for last in (None, "a", "b", "c", "gone")], list("abcaa"))
        self.assertIsNone(wake.after([], "a"))


class Size(unittest.TestCase):
    def test_a_piece_fills_the_screen_without_leaving_it_and_keeps_its_shape(self):
        for cols, rows in ((104, 74), (200, 40), (20, 140)):
            width, height = wake.size(cols, rows, SCREEN)
            self.assertLessEqual(width, SCREEN.width * wake.SHARE + 1)
            self.assertLessEqual(height, SCREEN.height * wake.SHARE + 1)
            if width > wake.NARROWEST:
                art = (width - 2*wake.PAD) / (height - 2*wake.PAD)
                self.assertAlmostEqual(art, cols * wake.CELL / rows, delta=.02 * art)

    def test_a_small_piece_stays_small(self):
        self.assertLess(wake.size(30, 8, SCREEN)[1], 300)

    def test_even_the_smallest_piece_leaves_room_for_the_line_under_it(self):
        self.assertEqual(wake.size(7, 3, SCREEN)[0], wake.NARROWEST)


class GivingWay(unittest.TestCase):
    def test_the_panel_follows_once_however_the_piece_ends(self):
        shown = []
        bridge = wake.WakeBridge({"id": "a"}, lambda: shown.append(1))
        self.assertEqual(bridge.piece(), {"id": "a"})
        bridge.done()
        bridge.done()
        self.assertEqual(shown, [1])
        self.assertEqual(sorted(name for name in dir(bridge) if not name.startswith("_")), ["done", "piece"])

    def test_the_wake_screen_can_be_switched_off(self):
        self.assertTrue(wake.wanted({}, []))
        self.assertFalse(wake.wanted({"wake": False}, []))
        self.assertFalse(wake.wanted({}, ["--no-wake"]))

    def test_the_panel_waits_for_the_wake_screen_and_only_for_it(self):
        window, bridge = Mock(evaluate_js=Mock(return_value=600)), Mock()
        app.place(window, bridge, SCREEN, False, show=False)
        window.show.assert_not_called()
        window.hide.assert_called_once()
        app.place(window, bridge, SCREEN, False)
        window.show.assert_called_once()


class Event:
    """Stands in for the window library's events: handlers are added with += and run by `happen`."""

    def __init__(self):
        self.handlers = []

    def __iadd__(self, handler):
        self.handlers.append(handler)
        return self

    def happen(self):
        for handler in self.handlers:
            handler()


class Start(unittest.TestCase):
    """Starting the program with the window library and the wake screen's own window replaced."""

    def start(self, arguments=("--mock",), **wakes):
        window = Mock(evaluate_js=Mock(return_value=600))
        window.events.loaded = Event()
        webview = Mock(screens=[SCREEN], settings={}, create_window=Mock(return_value=window))
        with patch.dict(sys.modules, webview=webview), patch.multiple(wake, **wakes):
            app.create(list(arguments))
            return window, webview

    def opened(self):
        over = []
        window, webview = self.start(open_window=lambda piece, screen, then: over.append(then))
        return window, webview, over[0]

    def test_the_panel_follows_a_piece_that_ends_after_the_panel_is_ready(self):
        window, webview, over = self.opened()
        with patch.dict(sys.modules, webview=webview):
            window.events.loaded.happen()
            window.show.assert_not_called()
            over()
        window.show.assert_called_once()

    def test_the_panel_follows_a_piece_that_ends_before_the_panel_is_ready(self):
        window, webview, over = self.opened()
        with patch.dict(sys.modules, webview=webview):
            over()
            window.show.assert_not_called()
            window.events.loaded.happen()
        window.show.assert_called_once()

    def test_a_gallery_that_does_not_answer_does_not_keep_the_panel_waiting(self):
        stuck = threading.Event()
        self.addCleanup(stuck.set)
        start = time.monotonic()
        with self.assertLogs(level="WARNING"):
            window, webview = self.start(SEARCH=.05, open_window=Mock(), gallery=lambda *_: stuck.wait(5))
        self.assertLess(time.monotonic() - start, 2)
        with patch.dict(sys.modules, webview=webview):
            window.events.loaded.happen()
        window.show.assert_called_once()

    def test_made_up_data_leaves_the_users_own_gallery_alone(self):
        for named, folders in (({}, [None]), ({wake.FOLDER: "/tmp/named"}, [Path("/tmp/named")])):
            asked = []
            with patch.dict(os.environ, named):
                if not named:
                    os.environ.pop(wake.FOLDER, None)
                self.start(open_window=Mock(), gallery=lambda own, more=None: asked.append(more) or [])
            self.assertEqual(asked, folders)

    def test_whatever_goes_wrong_with_the_wake_screen_the_panel_is_shown(self):
        for wrong in (RuntimeError("no home"), StopIteration(), UnicodeEncodeError("utf8", "x", 0, 1, "x")):
            for part in ("gallery", "added", "open_window"):
                with self.subTest(part=part, wrong=type(wrong).__name__), self.assertLogs(level="WARNING"), \
                        patch.dict(os.environ, {wake.FOLDER: "/tmp/named"}):
                    window, webview = self.start(**{"open_window": Mock(), part: Mock(side_effect=wrong)})
                    with patch.dict(sys.modules, webview=webview):
                        window.events.loaded.happen()
                    window.show.assert_called_once()


class Closing(unittest.TestCase):
    def test_a_request_is_answered_before_its_window_goes(self):
        gone = threading.Event()
        window = Mock(destroy=Mock(side_effect=gone.set))
        bridge = app.Bridge()
        bridge._attach(window, 900)
        with patch.object(panel_closing, "ANSWERED", .05):
            self.assertTrue(bridge.quit())
            window.destroy.assert_not_called()
            self.assertTrue(gone.wait(2))


if __name__ == "__main__":
    unittest.main()
