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
    """A window that knows where it stands. It is its own `native`: on macOS the bridge reads and sets its frame itself."""

    def __init__(self, x, width, height=700):
        self.x, self.y, self.width, self.height, self.sized = x, 34, width, height, []
        # How high its top edge lies, as the system counts: upwards from the lower edge of the main screen.
        self.top = 1073
        self.native = self
        # Whether it has been shown yet: the window library waits for that before it says where a window is.
        self.events = Mock()

    def resize(self, width, height):
        """As the window library sizes it elsewhere: from its top left corner."""
        self.width, self.height = width, height
        self.sized.append((width, height))

    def stands(self):
        return self.x, self.width, self.height

    def show(self):
        pass

    def hide(self):
        pass

    def move(self, x, y):
        self.x, self.y = x, y


def screen(x, width, y=0, height=1107):
    """A screen as the window library tells of it: its lower left corner, counted as the system counts, and its size."""
    return Mock(x=x, y=y, width=width, height=height)


def on(platform, screens=None, pressed=lambda: False, between=lambda: None):
    """As on `platform`, with one screen 1710 wide unless others are given.

    `pressed()` says whether the pointer's button is down. `between()` is what happens after a request was handed to
    the thread that draws the windows and before that thread gets to it.
    """
    def put(native, left, width, height):
        native.x, native.width, native.height = left, width, height
        native.sized.append((width, height))

    stack = ExitStack()
    stack.enter_context(patch.object(app.sys, "platform", platform))
    stack.enter_context(patch.object(app, "screens", lambda: screens or [screen(0, 1710)]))
    stack.enter_context(patch.object(app.panel_frame, "on_gui", lambda act: (between(), act())[1]))
    stack.enter_context(patch.object(app.panel_frame, "pressed", pressed))
    stack.enter_context(patch.object(app.panel_frame, "edges", lambda native: (native.x, native.width)))
    stack.enter_context(patch.object(app.panel_frame, "top", lambda native: native.top))
    stack.enter_context(patch.object(app.panel_frame, "put", put))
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
        ours = {line.partition("==")[0].strip(): [part.strip() for part in line.partition(";")[::2]]
                for line in (folder / "requirements.txt").read_text("utf8").splitlines() if line.strip()}
        for name in ("psutil", "pywin32"):
            self.assertIn(name, ours)
            self.assertRegex(ours[name][0], rf"^{name}==\d+(\.\d+)*$")
            self.assertEqual(ours[name][1], 'sys_platform == "win32"')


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
        self.assertEqual(public, ["allow", "download", "fit", "hall", "look", "open", "pin", "put_away", "quit", "read", "reading", "refresh", "save", "skip",
                                  "snapshot", "steps"])

    def test_without_real_records_the_page_is_told_to_use_made_up_data(self):
        bridge = app.Bridge()
        self.assertEqual((bridge.snapshot(), bridge.read("c:x"), bridge.reading("c:x"), bridge.open("c:x"), bridge.refresh("ag"), bridge.save({})),
                         (None, None, None, None, None, None))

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
        return window.stands()

    def test_on_a_mac_the_window_takes_the_width_asked_for_and_keeps_its_right_edge(self):
        self.assertEqual(self.fitted("darwin", 124, 357), (1238 + 472 - 357, 357, 124))
        self.assertEqual(self.fitted("darwin", 700), (1238, app.WIDTH, 700))

    def test_on_windows_the_window_keeps_its_width_and_its_place(self):
        self.assertEqual(self.fitted("win32", 124, 357), (1238, app.WIDTH, 124))

    def test_while_the_pointers_button_is_down_the_window_gives_no_new_width_and_says_so(self):
        # A widening sent just before the pointer took hold arrives while it holds: the window is being dragged by
        # where the pointer was, counted from its left edge, and that edge must not move.
        down = [False]
        bridge, window = app.Bridge(), Standing(1376, 334, 90)
        bridge._attach(window, 900)
        with on("darwin", pressed=lambda: down[0]):
            self.assertIs(bridge.fit(90, 334, 254), True)
            down[0] = True
            self.assertIs(bridge.fit(90, app.WIDTH, 254), False)
            self.assertEqual(window.stands(), (1376, 334, 90), "neither wider nor anywhere else")
            self.assertIs(bridge.fit(124, app.WIDTH, 254), False)
            self.assertEqual(window.stands(), (1376, 334, 124), "taller it may become")
            down[0] = False
            self.assertIs(bridge.fit(124, app.WIDTH, 254), True)
            self.assertEqual(window.stands(), (1376 + 334 - app.WIDTH, app.WIDTH, 124), "let go: asked again, it widens")

    def test_a_size_given_only_in_part_is_not_taken_for_the_size_the_window_had_before(self):
        # Refusing a width the window still takes the height. Asked then for the size it had before, it must be given
        # that size, not be taken to have it still.
        down = [False]
        bridge, window = app.Bridge(), Standing(1238, 472)
        bridge._attach(window, 900)
        with on("darwin", pressed=lambda: down[0]):
            self.assertIs(bridge.fit(700, app.WIDTH, app.PANEL_WIDTH), True)
            down[0] = True
            self.assertIs(bridge.fit(90, 194, 114), False)
            self.assertEqual(window.stands(), (1238, 472, 90))
            down[0] = False
            self.assertIs(bridge.fit(700, app.WIDTH, app.PANEL_WIDTH), True)
            self.assertEqual(window.stands(), (1238, 472, 700))

    def test_a_press_that_comes_after_the_request_was_handed_on_and_before_it_is_carried_out_still_holds_the_window(self):
        # The button is looked at by the thread that draws the windows, in the step that moves the window: a look
        # taken when the request came in would have found the button up.
        down = [False]
        bridge, window = app.Bridge(), Standing(1376, 334, 90)
        bridge._attach(window, 900)
        with on("darwin", pressed=lambda: down[0], between=lambda: down.__setitem__(0, True)):
            self.assertIs(bridge.fit(90, app.WIDTH, 254), False)
            self.assertEqual(window.stands(), (1376, 334, 90))

    def test_a_panel_that_would_have_to_be_moved_on_its_screen_waits_for_the_button_too(self):
        bridge, window = app.Bridge(), Standing(-16, 194, 90)
        bridge._attach(window, 900)
        with on("darwin", pressed=lambda: True):
            self.assertIs(bridge.fit(90, 194, app.PANEL_WIDTH), False)
            self.assertEqual(window.stands(), (-16, 194, 90))

    def test_a_height_alone_is_given_whatever_the_pointer_does(self):
        down = [False]
        bridge, window = app.Bridge(), Standing(1238, 472)
        bridge._attach(window, 900)
        with on("darwin", pressed=lambda: down[0]):
            bridge.fit(700, app.WIDTH, app.PANEL_WIDTH)
            down[0] = True
            self.assertIs(bridge.fit(650, app.WIDTH, app.PANEL_WIDTH), True)
            self.assertEqual(window.stands(), (1238, app.WIDTH, 650))

    def test_elsewhere_the_pointer_is_never_asked_about(self):
        def asked():
            raise AssertionError("the pointer was asked about")

        bridge, window = app.Bridge(), Standing(1238, 472)
        bridge._attach(window, 900)
        with on("win32", pressed=asked):
            self.assertIs(bridge.fit(124, 357, 254), True)

    def test_a_size_the_window_already_has_is_not_given_again(self):
        # Where the window is never cropped, the page still asks for its whole and its cropped width in turn.
        bridge, window = app.Bridge(), Standing(1238, 472)
        bridge._attach(window, 900)
        with on("win32"):
            for width in (472, 320, 472, 320):
                self.assertIs(bridge.fit(124, width), True)
            self.assertEqual(len(window.sized), 1)
            bridge.fit(700, 472)
        self.assertEqual(window.sized, [(app.WIDTH, 124), (app.WIDTH, 700)])

    def test_a_window_placed_anew_gets_the_size_its_page_had_before_when_the_page_asks_for_it_again(self):
        # After the first run the panel's page is loaded again and its window placed while the page is still
        # empty, so by a small measure. The page then asks for the height it had before it was loaded again.
        bridge, window = app.Bridge(), Standing(1238, 472)
        window.evaluate_js = lambda script: 195 if script == app.MEASURE else None
        bridge._attach(window, 900)
        with on("darwin"):
            bridge.fit(700, 472)
            app.place(window, bridge, Mock(width=1440, height=924), left=False)
            self.assertEqual(window.sized[-1], (app.WIDTH, 195))
            bridge.fit(700, 472)
        self.assertEqual(window.sized[-1], (app.WIDTH, 700))
        self.assertEqual(len(window.sized), 3)

    def test_a_size_asked_for_while_the_panel_stepped_aside_is_given_when_it_comes_back(self):
        bridge, window = app.Bridge(), Standing(1238, 472)
        bridge._attach(window, 900)
        with on("darwin"):
            bridge._step_aside()
            bridge.fit(124, 357)
            self.assertEqual(window.sized, [])
            bridge._come_back()
        self.assertEqual(window.stands(), (1238 + 472 - 357, 357, 124))

    def test_coming_back_it_gets_that_size_whatever_the_pointer_does(self):
        # The page was told yes while the panel was aside and will not ask again. A window that is not on screen is
        # held by no pointer: the button that is down is on something else, the hall as likely as not.
        bridge, window = app.Bridge(), Standing(1238, 472)
        bridge._attach(window, 900)
        with on("darwin", pressed=lambda: True):
            bridge._step_aside()
            self.assertIs(bridge.fit(124, 357), True)
            bridge._come_back()
            self.assertEqual(window.stands(), (1238 + 472 - 357, 357, 124))
            self.assertIs(bridge.fit(124, 357), True)
            self.assertEqual(len(window.sized), 1, "and the bridge knows it has it")

    def test_a_request_the_drawing_thread_never_got_to_counts_as_not_given(self):
        bridge, window = app.Bridge(), Standing(1238, 472)
        bridge._attach(window, 900)
        with on("darwin"):
            bridge.fit(700, app.WIDTH)
        with on("darwin"), patch.object(app.panel_frame, "on_gui", lambda act: None):
            self.assertIs(bridge.fit(124, 357), False)
            self.assertEqual(len(window.sized), 1)
        with on("darwin"):
            # That thread may get to it yet: what the window has by now is not known, and nothing is taken for given.
            self.assertIs(bridge.fit(700, app.WIDTH), True)
            self.assertEqual(len(window.sized), 2, "the size it had before is given anew")
            self.assertIs(bridge.fit(124, 357), True, "asked again, it is given")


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
            self.assertEqual(window.x + window.width, 1654 + app.MARGIN, "its right edge has not moved")

    def test_a_folded_row_whose_window_is_whole_for_the_pointer_does_not_move(self):
        # The window widens for the pointer; the row itself is no wider, and is on the screen already.
        with on("darwin"):
            bridge, window = self.folded_at(24, 114)
            bridge.fit(90, app.WIDTH, 114)
            self.assertEqual(self.panel(window, 114), (24, 138))

    def test_on_a_second_screen_the_panel_stops_at_that_screens_left_edge(self):
        with on("darwin", screens=[screen(0, 1710), screen(1710, 1920)]):
            bridge, window = self.folded_at(1730, 114)
            bridge.fit(873, app.WIDTH, app.PANEL_WIDTH)
            self.assertEqual(self.panel(window, app.PANEL_WIDTH), (1710, 1710 + app.PANEL_WIDTH))

    def test_of_two_screens_one_above_the_other_it_is_the_one_the_window_is_on(self):
        # The upper screen begins 300 to the right of the lower one's left edge: from left to right the row is on both.
        with on("darwin", screens=[screen(0, 1710), screen(300, 1920, y=1107, height=1080)]):
            bridge, window = app.Bridge(), Standing(324 - app.MARGIN, 114 + 2 * app.MARGIN)
            window.top = 1107 + 1080 - 34
            bridge._attach(window, 900)
            bridge.fit(90, 114 + 2 * app.MARGIN, 114)
            bridge.fit(873, app.WIDTH, app.PANEL_WIDTH)
            self.assertEqual(self.panel(window, app.PANEL_WIDTH), (300, 300 + app.PANEL_WIDTH))
            window.top = 1073
            bridge.fit(90, 114 + 2 * app.MARGIN, 114)
            bridge.fit(873, app.WIDTH, app.PANEL_WIDTH)
            self.assertEqual(self.panel(window, app.PANEL_WIDTH)[0], 46, "on the lower screen there is room to its left")

    def test_a_window_whose_height_is_on_no_screen_is_placed_by_where_it_is_from_left_to_right(self):
        with on("darwin", screens=[screen(0, 1710), screen(1710, 1920)]):
            bridge, window = self.folded_at(1730, 114)
            window.top = 5000
            bridge.fit(873, app.WIDTH, app.PANEL_WIDTH)
            self.assertEqual(self.panel(window, app.PANEL_WIDTH), (1710, 1710 + app.PANEL_WIDTH))

    def test_a_panel_width_that_makes_no_sense_is_refused_or_kept_within_the_panels_own(self):
        self.assertEqual([app.panel_width(asked) for asked in (None, 0, 5000, 240.4)], [app.PANEL_WIDTH, app.NARROWEST - 2 * app.MARGIN, app.PANEL_WIDTH, 240])
        for value in ("300", True, math.nan, math.inf):
            with self.subTest(value=value), self.assertRaises(ValueError):
                app.panel_width(value)


class OnScreenElsewhereTest(unittest.TestCase):
    """Where the window is not cropped it is always 472 wide, and the folded row hangs from its right end inside it.

    A row dragged to the left of the screen therefore has most of its window off the screen, and the panel opens from
    the window's right end to its left: without a move of the window, off the screen.
    """

    def panel(self, window, width):
        right = window.x + app.WIDTH - app.MARGIN
        return right - width, right

    def folded_at(self, left, row):
        """A folded panel `row` wide whose left edge the user has dragged to `left`: the window is where that puts it."""
        bridge, window = app.Bridge(), Standing(left + row + app.MARGIN - app.WIDTH, app.WIDTH)
        bridge._attach(window, 900)
        bridge.fit(90, row + 2 * app.MARGIN, row)
        self.assertEqual(self.panel(window, row), (left, left + row))
        return bridge, window

    def test_a_row_near_the_left_of_the_screen_opens_into_a_panel_that_is_all_on_the_screen(self):
        # One app: the row is 114 wide. Five apps: 254. Before, the open panel's left edge came to lie at -254 and -114.
        for row in (114, 254):
            with self.subTest(row=row), on("win32"):
                bridge, window = self.folded_at(24, row)
                self.assertEqual(window.x, 24 - (app.WIDTH - app.MARGIN - row), "most of the window is off the screen")
                bridge.fit(873, app.WIDTH, app.PANEL_WIDTH)
                self.assertEqual(self.panel(window, app.PANEL_WIDTH), (0, app.PANEL_WIDTH))
                self.assertEqual({width for width, _ in window.sized}, {app.WIDTH}, "the window keeps its whole width")

    def test_it_stays_on_the_screen_all_the_way_while_it_opens_and_is_back_where_it_was_put_when_folded_again(self):
        with on("win32"):
            bridge, window = self.folded_at(24, 114)
            for width in (150, 230, 310, 392):
                bridge.fit(873, app.WIDTH, width)
                self.assertGreaterEqual(self.panel(window, width)[0], 0, width)
            bridge.fit(90, app.WIDTH, 114)
            self.assertEqual(self.panel(window, 114), (24, 138))

    def test_a_panel_the_user_has_dragged_meanwhile_stays_where_it_was_dragged_to(self):
        with on("win32"):
            bridge, window = self.folded_at(24, 114)
            bridge.fit(873, app.WIDTH, app.PANEL_WIDTH)
            window.x += 500
            bridge.fit(90, app.WIDTH, 114)
            self.assertEqual(self.panel(window, 114), (500 + app.PANEL_WIDTH - 114, 500 + app.PANEL_WIDTH))

    def test_a_window_that_reads_its_place_a_point_off_is_still_taken_to_be_where_it_was_put(self):
        # On a scaled screen a place is set in whole pixels and read back in points: it may come back one point off.
        class Scaled(Standing):
            def move(self, x, y):
                super().move(x - 1, y)

        with on("win32"):
            bridge, window = app.Bridge(), Scaled(24 + 114 + app.MARGIN - app.WIDTH, app.WIDTH)
            bridge._attach(window, 900)
            bridge.fit(90, app.WIDTH, 114)
            bridge.fit(873, app.WIDTH, app.PANEL_WIDTH)
            bridge.fit(90, app.WIDTH, 114)
            self.assertAlmostEqual(self.panel(window, 114)[0], 24, delta=1)

    def test_a_panel_with_room_to_its_left_is_never_moved(self):
        with on("win32"):
            bridge, window = app.Bridge(), Standing(1238, app.WIDTH)
            window.move = Mock(side_effect=AssertionError("the window was moved"))
            bridge._attach(window, 900)
            for panel in (254, app.PANEL_WIDTH, 254):
                bridge.fit(873, app.WIDTH, panel)
            self.assertEqual(window.x, 1238)

    def test_on_a_second_screen_the_panel_stops_at_that_screens_left_edge(self):
        with on("win32", screens=[screen(0, 1710), screen(1710, 1920)]):
            bridge, window = self.folded_at(1730, 114)
            bridge.fit(873, app.WIDTH, app.PANEL_WIDTH)
            self.assertEqual(self.panel(window, app.PANEL_WIDTH), (1710, 1710 + app.PANEL_WIDTH))

    def test_of_two_screens_one_above_the_other_it_is_the_one_the_windows_top_edge_is_on(self):
        # Here a window's place is counted downwards from the top of the main screen.
        with on("win32", screens=[screen(0, 1710), screen(300, 1920, y=-1080, height=1080)]):
            bridge, window = self.folded_at(324, 114)
            window.y = -1046
            bridge.fit(873, app.WIDTH, app.PANEL_WIDTH)
            self.assertEqual(self.panel(window, app.PANEL_WIDTH), (300, 300 + app.PANEL_WIDTH))

    def test_a_window_that_was_never_shown_is_not_asked_where_it_is(self):
        # The window library would wait for it to be shown, for up to fifteen seconds, with the page waiting for its answer.
        with on("win32"):
            bridge, window = app.Bridge(), Standing(-294, app.WIDTH)
            window.events.shown.is_set.return_value = False
            bridge._attach(window, 900)
            self.assertIs(bridge.fit(873, app.WIDTH, app.PANEL_WIDTH), True)
            self.assertEqual((window.x, window.sized), (-294, [(app.WIDTH, 873)]))


class OnceTest(unittest.TestCase):
    def test_the_watch_is_started_once_however_often_the_page_loads(self):
        calls = []
        start = panel_closing.once(lambda: calls.append(1))
        start()
        start()
        self.assertEqual(calls, [1])


if __name__ == "__main__":
    unittest.main()
