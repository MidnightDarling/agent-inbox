"""Choosing the piece that wakes, sizing its window, and giving way to the panel."""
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
import panel_gallery
import panel_wake as wake

SCREEN = Mock(x=0, y=0, width=1440, height=900)


class Turns(unittest.TestCase):
    def test_the_last_piece_is_kept_in_a_file_of_its_own(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        self.assertIsNone(wake.last(folder))
        wake.keep(folder, "mond-ü")
        self.assertEqual(wake.last(folder), "mond-ü")
        self.assertFalse((folder / "panel.json").exists(), "the settings belong to whoever changes them")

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
        window.events.loaded, window.events.closed = Event(), Event()
        webview = Mock(screens=[SCREEN], settings={}, create_window=Mock(return_value=window))
        reading = {name: wakes.pop(name, getattr(panel_gallery, name)) for name in ("gallery", "added", "SEARCH")}
        with patch.dict(sys.modules, webview=webview), patch.multiple(wake, **wakes), patch.multiple(panel_gallery, **reading):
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
        for named, folders in (({}, [None]), ({panel_gallery.FOLDER: "/tmp/named"}, [Path("/tmp/named")])):
            asked = []
            with patch.dict(os.environ, named):
                if not named:
                    os.environ.pop(panel_gallery.FOLDER, None)
                self.start(open_window=Mock(), gallery=lambda own, more=None: asked.append(more) or [])
            self.assertEqual(asked, folders)

    def test_whatever_goes_wrong_with_the_wake_screen_the_panel_is_shown(self):
        for wrong in (RuntimeError("no home"), StopIteration(), UnicodeEncodeError("utf8", "x", 0, 1, "x")):
            for part in ("gallery", "added", "open_window"):
                with self.subTest(part=part, wrong=type(wrong).__name__), self.assertLogs(level="WARNING"), \
                        patch.dict(os.environ, {panel_gallery.FOLDER: "/tmp/named"}):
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
