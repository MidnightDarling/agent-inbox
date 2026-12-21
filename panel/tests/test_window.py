"""The parts of the window that can be checked without opening one."""
import math
from contextlib import ExitStack
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app
import panel_closing
import panel_guest


class Standing:
    """A window that knows where it stands: sized from its top left or its top right corner, as the real one is."""

    def __init__(self, x, width):
        self.x, self.y, self.width, self.sized = x, 34, width, []

    def resize(self, width, height, corner="west"):
        if corner == "east":
            self.x += self.width - width
        self.width = width
        self.sized.append((width, height, corner))

    def show(self):
        pass

    def hide(self):
        pass

    def move(self, x, y):
        self.x, self.y = x, y


def on(platform, screens=None, pressed=lambda: False):
    """As on `platform`, with one screen 1710 wide unless others are given, and the window's corners called by their sides.

    `pressed()` says whether the pointer's button is down.
    """
    stack = ExitStack()
    stack.enter_context(patch.object(app, "pressed", lambda system: system == "darwin" and pressed()))
    stack.enter_context(patch.object(app.sys, "platform", platform))
    stack.enter_context(patch.object(app, "corner", lambda system: "east" if system == "darwin" else "west"))
    stack.enter_context(patch.object(app, "left_corner", lambda: "west"))
    stack.enter_context(patch.object(app, "screens", lambda: screens or [Mock(x=0, width=1710)]))
    return stack


class AddressTest(unittest.TestCase):
    def test_the_page_is_always_told_it_is_in_its_window(self):
        self.assertEqual(app.address([]), app.PAGE.as_uri() + "#hosted")

    def test_options_are_passed_on_and_unknown_ones_are_not(self):
        self.assertEqual(app.address(["--rich", "--demo", "--nonsense"]), app.PAGE.as_uri() + "#hosted&demo&motion=rich")
        self.assertEqual(app.address(["--mock", "--data=/tmp/x"]), app.PAGE.as_uri() + "#hosted&mock")

    def test_no_address_says_anything_after_a_question_mark(self):
        # On Windows the window is handed its address through .NET, which takes whatever follows a `?` in the
        # address of a file for part of the file's name, and then finds no such file: the window shows an error
        # page where the panel should be. What a page is told therefore follows a `#`, which names no file anywhere.
        self.assertNotIn("?", app.address([*app.OPTIONS, "--language=de"]))

    def test_a_window_that_stands_in_for_the_panel_gets_the_plain_address_of_its_page(self):
        webview = Mock(create_window=Mock(return_value=MagicMock()))
        with patch.dict(sys.modules, webview=webview), patch.object(panel_guest.threading, "Timer"):
            panel_guest.open_window(app.PAGE, lambda end: None, (10, 10), None, lambda: None, 60)
        self.assertEqual(webview.create_window.call_args.kwargs["url"], app.PAGE.as_uri())

    def test_the_made_up_data_can_be_asked_for_in_a_language_the_panel_speaks(self):
        self.assertEqual(app.address(["--mock", "--language=de"]), app.PAGE.as_uri() + "#hosted&mock&lang=de")
        self.assertEqual(app.address(["--mock", "--language=zh-CN"]), app.PAGE.as_uri() + "#hosted&mock&lang=zh-CN")
        for unknown in ("--language=fr", "--language=", "--language=en&demo", "--language"):
            self.assertEqual(app.address(["--mock", unknown]), app.PAGE.as_uri() + "#hosted&mock", unknown)
        self.assertEqual(app.address(["--language=en", "--language=de"]), app.PAGE.as_uri() + "#hosted&lang=de")

    def test_a_folder_can_be_named_for_trying_the_panel_out(self):
        self.assertEqual(app.data_folder(["--rich", "--data=/tmp/a", "--data=/tmp/b"]), "/tmp/b")
        self.assertIsNone(app.data_folder(["--rich"]))
        self.assertIsNone(app.data_folder(["--data="]))


class RequirementsTest(unittest.TestCase):
    def test_the_panel_installs_what_the_shared_modules_use_on_windows(self):
        folder = app.PAGE.parent
        pins = {line.partition("==")[0]: line.partition(";")[0].strip() for line in (folder.parent / "requirements.txt").read_text("utf8").splitlines()}
        ours = [[part.strip() for part in line.partition(";")[::2]] for line in (folder / "requirements.txt").read_text("utf8").splitlines()]
        for name in ("psutil", "pywin32"):
            self.assertIn([pins[name], 'sys_platform == "win32"'], ours)


class WindowHeightTest(unittest.TestCase):
    def test_a_sensible_height_is_rounded_and_kept(self):
        self.assertEqual(app.window_height(650.4, 900), 650)

    def test_the_window_is_never_shorter_than_the_compact_panel_or_taller_than_the_screen(self):
        self.assertEqual(app.window_height(0, 900), app.LOWEST)
        self.assertEqual(app.window_height(5000, 900), 900)

    def test_the_lowest_window_is_as_high_as_the_compact_row_the_page_draws(self):
        sheet = (app.PAGE.parent / "styles" / "fold.css").read_text("utf8")
        row = re.search(r"\.shell\.small \.rail \{[^}]*?\bheight: (\d+)px;[^}]*?border-bottom-width: 0;", sheet)
        self.assertIsNotNone(row, "the compact row's height is no longer written where it was")
        above = re.search(r"\.stage:has\(\.shell\.small\) \{[^}]*?\bpadding-top: (\d+)px;", sheet)
        self.assertIsNotNone(above, "the room above the folded panel is no longer written where it was")
        self.assertEqual(app.FOLDED_TOP, int(above[1]))
        self.assertEqual(app.LOWEST, app.FOLDED_TOP + int(row[1]) + app.MARGIN)

    def test_what_is_not_a_finite_number_is_refused(self):
        for value in (None, "700", True, math.nan, math.inf, [700]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                app.window_height(value, 900)


class WindowWidthTest(unittest.TestCase):
    def test_on_a_mac_the_window_is_cropped_to_the_folded_panel_between_its_shortest_and_the_full_panel(self):
        self.assertEqual(app.window_width(357.4, "darwin"), 357)
        self.assertEqual(app.window_width(0, "darwin"), app.NARROWEST)
        self.assertEqual(app.window_width(5000, "darwin"), app.WIDTH)

    def test_a_page_that_asks_for_no_width_gets_the_full_one(self):
        self.assertEqual(app.window_width(None, "darwin"), app.WIDTH)

    def test_elsewhere_the_window_keeps_its_full_width_whatever_is_asked(self):
        for platform in ("win32", "linux"):
            self.assertEqual(app.window_width(200, platform), app.WIDTH, platform)

    def test_what_is_not_a_finite_number_is_refused(self):
        for value in ("300", True, math.nan, math.inf, [300]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                app.window_width(value, "darwin")

    def test_the_narrowest_window_holds_the_shortest_row_the_page_draws(self):
        sheet = (app.PAGE.parent / "styles" / "fold.css").read_text("utf8")
        row = re.search(r"\.shell\.small \{[^}]*?\bmin-width: (\d+)px;", sheet)
        self.assertIsNotNone(row, "the folded panel's shortest width is no longer written where it was")
        self.assertEqual(app.NARROWEST, 2 * app.MARGIN + int(row[1]))


class BridgeTest(unittest.TestCase):
    def test_only_these_requests_can_be_made_from_the_page(self):
        public = sorted(name for name in dir(app.Bridge) if not name.startswith("_"))
        self.assertEqual(public, ["allow", "fit", "hall", "open", "pin", "put_away", "quit", "read", "refresh", "save", "snapshot"])

    def test_without_real_records_the_page_is_told_to_use_made_up_data(self):
        bridge = app.Bridge()
        self.assertEqual((bridge.snapshot(), bridge.read("c:x"), bridge.open("c:x"), bridge.refresh("ag"), bridge.save({})),
                         (None, None, None, None, None))

    def test_a_pin_that_cannot_be_kept_leaves_the_window_as_it_was(self):
        kept = Mock()
        kept.remember.side_effect = OSError("full")
        bridge, window = app.Bridge(kept), Mock(on_top=True)
        bridge._attach(window, 900)
        with self.assertRaises(OSError):
            bridge.pin(False)
        self.assertIs(window.on_top, True)

    def test_a_request_to_fit_before_the_window_is_in_place_is_declined(self):
        self.assertIs(app.Bridge().fit(700), False)
        self.assertIs(app.Bridge().fit(700, 300), False)

    def fitted(self, platform, *asked):
        bridge, window = app.Bridge(), Standing(1238, 472)
        bridge._attach(window, 900)
        with on(platform):
            self.assertIs(bridge.fit(*asked), True)
        return window.sized[-1]

    def test_on_a_mac_the_window_takes_the_width_asked_for_and_keeps_its_top_right_corner(self):
        self.assertEqual(self.fitted("darwin", 124, 357), (357, 124, "east"))
        self.assertEqual(self.fitted("darwin", 700), (app.WIDTH, 700, "east"))

    def test_on_windows_the_window_keeps_its_width(self):
        self.assertEqual(self.fitted("win32", 124, 357), (app.WIDTH, 124, "west"))

    def test_while_the_pointers_button_is_down_the_window_gives_no_new_width_and_says_so(self):
        # A widening sent just before the pointer took hold arrives while it holds: the window is being dragged by
        # where the pointer was, counted from its left edge, and that edge must not move.
        down = [True]
        bridge, window = app.Bridge(), Standing(1376, 334)
        bridge._attach(window, 900)
        with on("darwin", pressed=lambda: down[0]):
            down[0] = False
            self.assertIs(bridge.fit(90, 334, 254), True)
            down[0] = True
            self.assertIs(bridge.fit(90, app.WIDTH, 254), False)
            self.assertEqual((window.x, window.width), (1376, 334), "neither wider nor anywhere else")
            self.assertIs(bridge.fit(124, app.WIDTH, 254), False)
            self.assertEqual((window.x, window.width, window.sized[-1]), (1376, 334, (334, 124, "east")), "taller it may become")
            self.assertIs(bridge.fit(124, 334, 392), False, "a panel that would have to be moved on its screen waits too")
            down[0] = False
            self.assertIs(bridge.fit(124, app.WIDTH, 254), True)
            self.assertEqual((window.x, window.width), (1376 + 334 - app.WIDTH, app.WIDTH), "let go: asked again, it widens")

    def test_a_height_alone_is_given_whatever_the_pointer_does(self):
        bridge, window = app.Bridge(), Standing(1238, 472)
        bridge._attach(window, 900)
        with on("darwin", pressed=lambda: True):
            bridge._place((app.WIDTH, 700))
            bridge._size = (app.WIDTH, 700, app.PANEL_WIDTH)
            self.assertIs(bridge.fit(650, app.WIDTH, app.PANEL_WIDTH), True)
            self.assertEqual(window.sized[-1], (app.WIDTH, 650, "east"))

    def test_elsewhere_the_pointer_is_never_asked_about(self):
        self.assertIs(app.pressed("win32"), False)
        self.assertIs(app.pressed("linux"), False)

    def test_a_size_the_window_already_has_is_not_given_again(self):
        # Where the window is never cropped, the page still asks for its whole and its cropped width in turn.
        bridge, window = app.Bridge(), Standing(1238, 472)
        bridge._attach(window, 900)
        with on("win32"):
            for width in (472, 320, 472, 320):
                self.assertIs(bridge.fit(124, width), True)
            self.assertEqual(len(window.sized), 1)
            bridge.fit(700, 472)
        self.assertEqual(window.sized, [(app.WIDTH, 124, "west"), (app.WIDTH, 700, "west")])

    def test_a_window_placed_anew_gets_the_size_its_page_had_before_when_the_page_asks_for_it_again(self):
        # After the first run the panel's page is loaded again and its window placed while the page is still
        # empty, so by a small measure. The page then asks for the height it had before it was loaded again.
        bridge, window = app.Bridge(), Standing(1238, 472)
        window.evaluate_js = lambda script: 195 if script == app.MEASURE else None
        bridge._attach(window, 900)
        with on("darwin"):
            bridge.fit(700, 472)
            app.place(window, bridge, Mock(width=1440, height=924), left=False)
            self.assertEqual(window.sized[-1], (app.WIDTH, 195, "west"))
            bridge.fit(700, 472)
        self.assertEqual(window.sized[-1], (app.WIDTH, 700, "east"))
        self.assertEqual(len(window.sized), 3)

    def test_the_corner_that_stays_is_the_right_one_only_where_the_window_is_cropped(self):
        point = Mock(NORTH=1, WEST=2, EAST=4)
        with patch.dict(sys.modules, {"webview": Mock(), "webview.window": Mock(FixPoint=point)}):
            self.assertEqual((app.corner("darwin"), app.corner("win32")), (1 | 4, 1 | 2))

    def test_a_size_asked_for_while_the_panel_stepped_aside_is_given_when_it_comes_back(self):
        bridge, window = app.Bridge(), Standing(1238, 472)
        bridge._attach(window, 900)
        with on("darwin"):
            bridge._step_aside()
            bridge.fit(124, 357)
            self.assertEqual(window.sized, [])
            bridge._come_back()
        self.assertEqual(window.sized, [(357, 124, "east")])


class OnScreenTest(unittest.TestCase):
    """A panel that has no room to grow to its left stays on its screen. Widths are the panel's own; the window has a margin of 40 on either side."""

    def panel(self, window, width):
        """Where a panel `width` wide lies on the screen, its left and right edge: it hangs from the window's right end."""
        right = window.x + window.width - app.MARGIN
        return right - width, right

    def folded_at(self, left, row):
        """A folded panel `row` wide whose left edge the user has dragged to `left`, with its window cropped to it."""
        bridge, window = app.Bridge(), Standing(left - app.MARGIN, row + 2 * app.MARGIN)
        bridge._attach(window, 900)
        bridge.fit(90, row + 2 * app.MARGIN, row)
        self.assertEqual(self.panel(window, row), (left, left + row))
        return bridge, window

    def test_a_row_near_the_left_of_the_screen_opens_into_a_panel_that_is_all_on_the_screen(self):
        # One app: the row is 114 wide. Five apps: 254. Before, the open panel's left edge came to lie at -254 and -114.
        for row in (114, 254):
            with self.subTest(row=row), on("darwin"):
                bridge, window = self.folded_at(24, row)
                bridge.fit(873, app.WIDTH, app.PANEL_WIDTH)
                self.assertEqual(self.panel(window, app.PANEL_WIDTH), (0, app.PANEL_WIDTH))

    def test_it_stays_on_the_screen_all_the_way_while_it_opens(self):
        with on("darwin"):
            bridge, window = self.folded_at(24, 114)
            for width in (150, 230, 310, 392):
                bridge.fit(873, app.WIDTH, width)
                self.assertGreaterEqual(self.panel(window, width)[0], 0, width)
                self.assertGreaterEqual(self.panel(window, width)[1], 138, "never left of where the row ended")

    def test_folded_again_the_row_is_back_where_the_user_had_put_it(self):
        with on("darwin"):
            bridge, window = self.folded_at(24, 114)
            bridge.fit(873, app.WIDTH, app.PANEL_WIDTH)
            bridge.fit(90, app.WIDTH, 114)
            bridge.fit(90, 114 + 2 * app.MARGIN, 114)
            self.assertEqual(self.panel(window, 114), (24, 138))

    def test_a_panel_the_user_has_dragged_meanwhile_stays_where_it_was_dragged_to(self):
        with on("darwin"):
            bridge, window = self.folded_at(24, 114)
            bridge.fit(873, app.WIDTH, app.PANEL_WIDTH)
            window.x += 500
            bridge.fit(90, 114 + 2 * app.MARGIN, 114)
            right = 500 + app.PANEL_WIDTH
            self.assertEqual(self.panel(window, 114), (right - 114, right))

    def test_with_room_to_its_left_a_panel_opens_as_before_from_its_right_edge(self):
        with on("darwin"):
            bridge, window = self.folded_at(1400, 254)
            bridge.fit(873, app.WIDTH, app.PANEL_WIDTH)
            self.assertEqual(self.panel(window, app.PANEL_WIDTH), (1654 - app.PANEL_WIDTH, 1654))
            self.assertEqual([corner for *_, corner in window.sized], ["east", "east"], "only ever sized from its right edge")

    def test_a_folded_row_whose_window_is_whole_for_the_pointer_does_not_move(self):
        # The window widens for the pointer; the row itself is no wider, and is on the screen already.
        with on("darwin"):
            bridge, window = self.folded_at(24, 114)
            bridge.fit(90, app.WIDTH, 114)
            self.assertEqual(self.panel(window, 114), (24, 138))

    def test_on_a_second_screen_the_panel_stops_at_that_screens_left_edge(self):
        with on("darwin", screens=[Mock(x=0, width=1710), Mock(x=1710, width=1920)]):
            bridge, window = self.folded_at(1730, 114)
            bridge.fit(873, app.WIDTH, app.PANEL_WIDTH)
            self.assertEqual(self.panel(window, app.PANEL_WIDTH), (1710, 1710 + app.PANEL_WIDTH))

    def test_elsewhere_the_window_is_never_moved(self):
        with on("win32"):
            bridge, window = app.Bridge(), Standing(-16, 472)
            bridge._attach(window, 900)
            bridge.fit(873, app.WIDTH, app.PANEL_WIDTH)
            self.assertEqual((window.x, window.sized), (-16, [(app.WIDTH, 873, "west")]))

    def test_a_panel_width_that_makes_no_sense_is_refused_or_kept_within_the_panels_own(self):
        self.assertEqual([app.panel_width(asked) for asked in (None, 0, 5000, 240.4)], [app.PANEL_WIDTH, app.NARROWEST - 2 * app.MARGIN, app.PANEL_WIDTH, 240])
        for value in ("300", True, math.nan, math.inf):
            with self.subTest(value=value), self.assertRaises(ValueError):
                app.panel_width(value)


class OnceTest(unittest.TestCase):
    def test_the_watch_is_started_once_however_often_the_page_loads(self):
        calls = []
        start = panel_closing.once(lambda: calls.append(1))
        start()
        start()
        self.assertEqual(calls, [1])


if __name__ == "__main__":
    unittest.main()
