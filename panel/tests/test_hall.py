"""Going to the hall and coming back: the panel steps aside for it, and is never lost."""
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app
import panel_closing
import panel_gallery
import panel_hall as hall

SCREEN = Mock(x=0, y=0, width=1440, height=900)


class Clock:
    """Stands in for the timer that gives a visit up, so that a test can let the time run out when it chooses."""

    def __init__(self, wait, ring):
        self.wait, self.ring, self.started, self.stopped, self.daemon = wait, ring, False, False, False

    def start(self):
        self.started = True

    def cancel(self):
        self.stopped = True


class Visit(unittest.TestCase):
    def setUp(self):
        self.panel, self.room = Mock(), Mock()
        self.closed = []
        self.room.events.closed.__iadd__ = lambda event, handler: self.closed.append(handler) or event
        self.webview = Mock(screens=[SCREEN], create_window=Mock(return_value=self.room))
        for patched in (patch.dict(sys.modules, webview=self.webview), patch.object(panel_closing, "ANSWERED", 0)):
            patched.start()
            self.addCleanup(patched.stop)
        self.gone = []
        self.panel.events.closed.__iadd__ = lambda event, handler: self.gone.append(handler) or event
        self.bridge = app.Bridge()
        self.bridge._attach(self.panel, 900)
        self.visit = app.visits(self.panel, self.bridge, None)

    def page(self):
        return self.webview.create_window.call_args.kwargs["js_api"]

    def test_the_panel_steps_aside_once_the_hall_is_there_and_comes_back_after(self):
        self.assertTrue(self.visit())
        self.panel.hide.assert_not_called()
        self.assertTrue(self.page().hall()["pieces"])
        self.panel.hide.assert_not_called()
        self.page().here()
        self.panel.hide.assert_called_once()
        self.panel.show.assert_not_called()
        self.page().leave()
        self.page().leave()
        self.panel.show.assert_called_once()

    def test_the_hall_asks_for_the_whole_screen(self):
        self.visit()
        asked = self.webview.create_window.call_args.kwargs
        # macOS gives the whole screen only to a window that may change its size.
        self.assertEqual((asked["fullscreen"], asked["resizable"]), (True, True))

    def test_only_one_hall_is_open_and_it_can_be_visited_again(self):
        self.visit()
        self.assertTrue(self.visit())
        self.assertEqual(self.webview.create_window.call_count, 1)
        self.page().leave()
        self.visit()
        self.assertEqual(self.webview.create_window.call_count, 2)

    def test_closing_the_halls_window_brings_the_panel_back(self):
        self.visit()
        self.page().here()
        self.closed[0]()
        self.panel.show.assert_called_once()

    def test_a_visit_that_has_ended_can_no_longer_hide_the_panel(self):
        self.visit()
        page = self.page()
        page.leave()
        page.here()
        self.panel.hide.assert_not_called()
        self.panel.show.assert_called_once()

    def test_a_height_asked_for_while_the_panel_is_aside_is_kept_until_it_is_back(self):
        self.visit()
        self.page().here()
        self.assertTrue(self.bridge.fit(500))
        self.panel.resize.assert_not_called()
        # The panel stands in its corner, with room to its left: it gets its height and is not moved.
        self.panel.x, self.panel.y = 1238, 24
        with patch.object(app.sys, "platform", "win32"), patch.object(app, "screens", lambda: [Mock(x=0, y=0, width=1710, height=1107)]):
            self.page().leave()
        self.panel.resize.assert_called_once_with(app.WIDTH, 500)
        self.panel.move.assert_not_called()

    def test_quitting_while_the_hall_is_open_closes_the_hall_too(self):
        closed = threading.Event()
        self.room.destroy.side_effect = closed.set
        self.visit()
        self.gone[0]()
        self.assertTrue(closed.wait(2))
        self.closed[0]()
        self.panel.show.assert_not_called()

    def test_a_hall_that_never_appears_is_given_up_and_one_that_did_is_not(self):
        # The clock that gives a hall up is not left to run: reading the gallery can take longer than any short wait
        # on a busy machine. The test holds the clock and lets the time run out itself.
        for there in (False, True):
            clocks = []
            with self.subTest(there=there), patch.object(threading, "Timer", lambda wait, ring: clocks.append(Clock(wait, ring)) or clocks[-1]):
                self.panel.reset_mock()
                self.visit()
                self.assertTrue(self.page().hall()["pieces"])
                if there:
                    self.page().here()
                clock, = clocks
                self.assertEqual((clock.wait, clock.started), (hall.PATIENCE, True))
                clock.ring()
                self.assertEqual(self.panel.show.called, not there)
                self.page().leave()
                self.assertTrue(clock.stopped)

    def test_a_hall_that_cannot_be_opened_leaves_the_panel_where_it_is(self):
        self.webview.create_window.side_effect = RuntimeError
        with self.assertLogs(level="WARNING"):
            self.assertFalse(self.visit())
        self.panel.hide.assert_not_called()
        self.webview.create_window.side_effect = None
        self.assertTrue(self.visit())

    def test_only_these_requests_can_be_made_from_the_page(self):
        self.assertEqual(sorted(name for name in dir(hall.HallBridge) if not name.startswith("_")), ["folder", "hall", "here", "leave"])


class Pieces(unittest.TestCase):
    def test_a_gallery_that_does_not_answer_leaves_our_own_pieces_on_the_walls(self):
        with patch.object(panel_gallery, "search", side_effect=TimeoutError), self.assertLogs(level="WARNING"):
            self.assertTrue(hall.HallBridge("en", True, None, None).hall()["pieces"])

    def test_the_users_own_pieces_hang_there_only_when_they_may(self):
        for theirs in (True, False):
            with patch.object(panel_gallery, "search", return_value=[]) as search:
                hall.HallBridge("en", theirs, None, None).hall()
            search.assert_called_once_with(theirs)


class Folder(unittest.TestCase):
    def test_the_folder_for_new_pieces_is_made_and_shown(self):
        for platform in ("darwin", "win32", "linux"):
            with self.subTest(platform=platform), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(hall.subprocess, "Popen") as run, patch.object(hall.os, "startfile", create=True) as start:
                folder = Path(tmp) / "Howlbox" / "gallery"
                hall.show_folder(folder, platform)
                self.assertTrue(folder.is_dir())
                if platform == "win32":
                    start.assert_called_once_with(folder)
                    run.assert_not_called()
                else:
                    self.assertEqual(run.call_args.args[0][-1], str(folder))
                    start.assert_not_called()

    def test_the_page_can_ask_for_the_folder(self):
        with patch.object(hall, "show_folder") as shown, patch.object(panel_gallery, "added", return_value=Path("gallery")):
            self.assertTrue(hall.HallBridge("en", False, None, None).folder())
        shown.assert_called_once_with(Path("gallery"))


if __name__ == "__main__":
    unittest.main()
