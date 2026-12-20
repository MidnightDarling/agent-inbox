"""Choosing the piece that wakes, sizing its window, and giving way to the panel."""
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, Mock, patch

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

    def test_which_pieces_have_woken_is_kept_in_a_file_of_its_own(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        self.assertEqual(wake.woken(folder), frozenset())
        wake.remember(folder, {"mond-ü", "two\nlines"})
        self.assertEqual(wake.woken(folder), {"mond-ü", "two\nlines"})

    def test_a_file_of_woken_pieces_that_cannot_be_read_counts_as_none_woken(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        for broken in ("{", '{"a": 1}', '["a", 3]', "\xff"):
            (folder / wake.SEEN).write_text(broken, "latin-1")
            self.assertEqual(wake.woken(folder), frozenset(), broken)


def ours(*names):
    return [{"id": name, "theirs": False, "at": None, "print": "ours " + name} for name in names]


def theirs(**arrived):
    """Pieces of the user's own, each holding something of its own: its print is its name."""
    return [{"id": name, "theirs": True, "at": at, "print": name} for name, at in arrived.items()]


class Places(unittest.TestCase):
    """Whose pieces wake: ours until the user leaves their own, and then theirs take our places one by one."""

    def ids(self, pieces):
        return [piece["id"] for piece in wake.turns(pieces)]

    def test_someone_who_never_left_a_piece_is_shown_ours(self):
        self.assertEqual(self.ids(ours("a", "b", "c")), ["a", "b", "c"])

    def test_each_piece_of_their_own_takes_the_place_of_one_of_ours(self):
        self.assertEqual(self.ids(ours("a", "b", "c") + theirs(first=10)), ["first", "b", "c"])
        self.assertEqual(self.ids(ours("a", "b", "c") + theirs(first=10, second=20)), ["second", "first", "c"])

    def test_once_they_have_as_many_as_we_do_only_theirs_wake(self):
        self.assertEqual(self.ids(ours("a", "b") + theirs(one=1, two=2)), ["two", "one"])
        self.assertEqual(self.ids(ours("a", "b") + theirs(one=1, two=2, three=3)), ["three", "two", "one"])

    def test_a_piece_whose_time_is_not_known_still_has_its_place(self):
        self.assertEqual(self.ids(ours("a", "b") + [{"id": "undated", "theirs": True, "at": None, "print": "x"}]), ["undated", "b"])

    def test_the_turns_are_a_new_list_and_the_pieces_are_left_as_they_were(self):
        pieces = ours("a") + theirs(mine=1)
        before = [dict(piece) for piece in pieces]
        wake.turns(pieces)
        self.assertEqual(pieces, before)


class Next(unittest.TestCase):
    """Which piece wakes at this start. `seen` names the pieces of theirs that have woken before."""

    def woke(self, pieces, last, seen=()):
        piece = wake.following(pieces, last, frozenset(seen))
        return piece and piece["id"]

    def test_a_piece_of_theirs_that_has_never_woken_wakes_before_anyone_elses_turn(self):
        # Going by turns alone, "c" would follow "old".
        pieces = ours("a", "b", "c") + theirs(old=10, new=30)
        self.assertEqual(self.woke(pieces, "old", {"old"}), "new")

    def test_of_several_that_have_never_woken_the_newest_wakes_and_the_other_follows(self):
        pieces = ours("a", "b", "c", "d") + theirs(seen=10, earlier=30, later=40)
        self.assertEqual(self.woke(pieces, "d", {"seen"}), "later")
        # Going by turns alone, "d" would follow "seen".
        self.assertEqual(self.woke(pieces, "seen", {"seen", "later"}), "earlier")

    def test_a_piece_that_has_woken_waits_for_its_turn(self):
        pieces = ours("a", "b", "c") + theirs(mine=10)
        self.assertEqual([self.woke(pieces, last, {"mine"}) for last in ("mine", "b", "c")], ["b", "c", "mine"])

    def test_when_a_piece_is_dated_does_not_decide_whether_it_has_woken(self):
        # One copied in with last year's date and one dated far ahead: neither is skipped, neither wakes twice.
        pieces = ours("a", "b", "c") + theirs(seen=20, copied=1, ahead=4_000_000_000)
        self.assertEqual(self.woke(pieces, "seen", {"seen"}), "ahead")
        self.assertEqual(self.woke(pieces, "ahead", {"seen", "ahead"}), "copied")
        self.assertEqual(self.woke(pieces, "copied", {"seen", "ahead", "copied"}), "ahead")
        self.assertEqual(self.woke(pieces, "ahead", {"seen", "ahead", "copied"}), "seen")

    def test_a_piece_changed_under_the_same_name_wakes_again(self):
        changed = [{"id": "mine", "theirs": True, "at": 10, "print": "second drawing"}]
        self.assertEqual(self.woke(ours("a", "b", "c") + changed, "b", {"first drawing"}), "mine")
        self.assertEqual(self.woke(ours("a", "b", "c") + changed, "b", {"first drawing", "second drawing"}), "c")

    def test_a_new_piece_under_a_name_that_was_used_before_is_still_new(self):
        # "mine" woke once, was deleted, and another piece was left under that name.
        again = [{"id": "mine", "theirs": True, "at": 50, "print": "another piece"}]
        self.assertEqual(self.woke(ours("a", "b", "c") + again, "b", {"mine"}), "mine")

    def test_the_same_piece_left_twice_wakes_as_new_only_once(self):
        twice = [{"id": name, "theirs": True, "at": at, "print": "one drawing"} for name, at in (("mine", 10), ("mine-copy", 20))]
        self.assertEqual(self.woke(ours("a", "b", "c") + twice, "c", {"one drawing"}), "mine-copy")
        self.assertEqual(self.woke(ours("a", "b", "c") + twice, "mine-copy", {"one drawing"}), "mine")

    def test_our_pieces_never_count_as_new(self):
        self.assertEqual(self.woke(ours("a", "b", "c"), "a"), "b")

    def test_the_very_first_start_shows_their_newest_or_else_our_first(self):
        self.assertEqual(self.woke(ours("a", "b") + theirs(old=10, new=30), None), "new")
        self.assertEqual(self.woke(ours("a", "b"), None), "a")

    def test_a_piece_of_ours_that_lost_its_place_is_not_waited_for(self):
        self.assertEqual(self.woke(ours("a", "b") + theirs(mine=10), "a", {"mine"}), "mine")

    def test_with_nothing_to_show_nothing_wakes(self):
        self.assertIsNone(self.woke([], "a"))


class Chosen(unittest.TestCase):
    """Start after start, with what the panel keeps in its folder."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def starts(self, pieces, times):
        woke = []
        for _ in range(times):
            piece = wake.choose(pieces, self.folder)
            wake.record(self.folder, piece)
            woke.append(piece["id"])
        return woke

    def test_ours_take_turns_until_a_piece_of_theirs_arrives_and_then_it_wakes_at_once(self):
        self.assertEqual(self.starts(ours("a", "b", "c"), 2), ["a", "b"])
        # "mine" stands first in the line now and "b" woke last: by turns alone "c" would be next.
        self.assertEqual(self.starts(ours("a", "b", "c") + theirs(mine=10), 4), ["mine", "b", "c", "mine"])

    def test_each_piece_of_theirs_wakes_once_before_the_turns_go_on(self):
        self.assertEqual(self.starts(ours("a", "b", "c") + theirs(one=1, two=2), 5), ["two", "one", "c", "two", "one"])

    def test_what_woke_is_remembered_in_the_folder_by_what_the_piece_holds(self):
        pieces = ours("a", "b") + [{"id": "mine", "theirs": True, "at": 10, "print": "a drawing"}]
        self.starts(pieces, 2)
        self.assertEqual((wake.last(self.folder), wake.woken(self.folder)), ("b", {"a drawing"}))

    def test_choosing_writes_nothing_so_a_piece_that_was_never_shown_is_chosen_again(self):
        pieces = ours("a", "b") + theirs(mine=10)
        self.assertEqual([wake.choose(pieces, self.folder)["id"] for _ in range(2)], ["mine", "mine"])
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_without_a_folder_nothing_is_written_and_the_first_in_line_wakes(self):
        pieces = ours("a", "b") + theirs(mine=10)
        for _ in range(2):
            piece = wake.choose(pieces, None)
            wake.record(None, piece)
            self.assertEqual(piece["id"], "mine")
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_with_nothing_to_show_nothing_is_chosen(self):
        self.assertIsNone(wake.choose([], self.folder))
        self.assertEqual(list(self.folder.iterdir()), [])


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
    def test_the_wake_screen_keeps_to_the_size_of_its_piece(self):
        webview = Mock(create_window=Mock(return_value=MagicMock()))
        with patch.dict(sys.modules, webview=webview), patch.object(threading, "Timer"):
            wake.open_window({"id": "a", "cols": 40, "rows": 20}, SCREEN, lambda: None)
        asked = webview.create_window.call_args.kwargs
        self.assertEqual((asked["fullscreen"], asked["resizable"]), (False, False))
        self.assertLess(asked["height"], SCREEN.height)

    def test_the_page_asking_for_its_piece_is_passed_on_once(self):
        asked = []
        bridge = wake.WakeBridge({"id": "a"}, lambda: None, lambda: asked.append(1))
        self.assertEqual((bridge.piece(), bridge.piece()), ({"id": "a"}, {"id": "a"}))
        self.assertEqual(asked, [1])

    def test_the_panel_follows_once_however_the_piece_ends(self):
        shown = []
        bridge = wake.WakeBridge({"id": "a"}, lambda: shown.append(1))
        self.assertEqual(bridge.piece(), {"id": "a"})
        bridge.done()
        bridge.done()
        self.assertEqual(shown, [1])
        self.assertEqual(sorted(name for name in dir(bridge) if not name.startswith("_")), ["done", "piece"])

    def test_the_wake_window_passes_on_that_its_page_asked_for_the_piece(self):
        asked, made = [], []
        with patch.object(wake.panel_guest, "open_window", lambda page, bridge, *rest: made.append(bridge(lambda: None))):
            wake.open_window({"id": "a", "cols": 3, "rows": 2}, SCREEN, lambda: None, lambda: asked.append(1))
        self.assertEqual(asked, [], "making the window is not yet showing the piece")
        made[0].piece()
        self.assertEqual(asked, [1])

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
        window, webview = self.start(open_window=lambda piece, screen, then, asked: over.append(then))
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

    def test_a_piece_of_their_own_wakes_in_place_of_ours(self):
        woke = []
        found = ours("a", "b") + theirs(mine=10)
        with patch.dict(os.environ, {panel_gallery.FOLDER: "/tmp/named"}):
            self.start(open_window=lambda piece, screen, then, asked: woke.append(piece["id"]), gallery=lambda own, more=None: found)
        self.assertEqual(woke, ["mine"])

    def waking(self, found, open_window):
        return (patch.dict(sys.modules, webview=Mock(screens=[SCREEN])), patch.object(panel_gallery, "search", lambda theirs: found),
                patch.object(wake, "open_window", open_window))

    def folder(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def test_what_woke_is_kept_with_the_panels_own_files_once_the_page_asks_for_its_piece(self):
        live, woke = Mock(folder=self.folder(), prefs=Mock(return_value={})), []
        modules, search, drawn = self.waking(ours("a", "b") + theirs(mine=10), lambda piece, screen, then, asked: (woke.append(piece["id"]), asked()))
        with modules, search, drawn:
            for _ in range(3):
                self.assertTrue(app.wake([], live, Mock()))
        self.assertEqual(woke, ["mine", "b", "mine"])
        self.assertEqual((wake.last(live.folder), wake.woken(live.folder)), ("mine", {"mine"}))

    def test_a_piece_whose_window_could_not_be_opened_has_not_woken(self):
        live, woke = Mock(folder=self.folder(), prefs=Mock(return_value={})), []
        found = ours("a", "b") + theirs(mine=10)
        modules, search, broken = self.waking(found, Mock(side_effect=RuntimeError("no window")))
        with modules, search, broken, self.assertLogs(level="WARNING"):
            self.assertFalse(app.wake([], live, Mock()))
        self.assertEqual(list(live.folder.iterdir()), [], "nothing was shown, so nothing has woken")
        modules, search, drawn = self.waking(found, lambda piece, screen, then, asked: (woke.append(piece["id"]), asked()))
        with modules, search, drawn:
            self.assertTrue(app.wake([], live, Mock()))
        self.assertEqual(woke, ["mine"], "the piece that was never seen still wakes first")

    def test_a_piece_whose_page_never_asked_for_it_has_not_woken(self):
        # A window was made, but nothing ever drew in it: the program ended first, or the page failed.
        live, woke = Mock(folder=self.folder(), prefs=Mock(return_value={})), []
        modules, search, blank = self.waking(ours("a", "b") + theirs(mine=10), lambda piece, screen, then, asked: woke.append(piece["id"]))
        with modules, search, blank:
            for _ in range(2):
                self.assertTrue(app.wake([], live, Mock()))
        self.assertEqual(woke, ["mine", "mine"])
        self.assertEqual(list(live.folder.iterdir()), [])

    def test_a_wake_that_could_not_be_written_down_is_still_a_wake(self):
        live, woke = Mock(folder=self.folder() / "gone", prefs=Mock(return_value={})), []
        modules, search, drawn = self.waking(ours("a") + theirs(mine=10), lambda piece, screen, then, asked: (woke.append(piece["id"]), asked()))
        with modules, search, drawn, self.assertLogs(level="WARNING"):
            self.assertTrue(app.wake([], live, Mock()), "the window is open: the panel must wait for it")
        self.assertEqual(woke, ["mine"])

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
