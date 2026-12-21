"""The parts of the window that can be checked without opening one."""
import math
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app
import panel_closing
import panel_guest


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
        bridge, window = app.Bridge(), Mock()
        bridge._attach(window, 900)
        with patch.object(app.sys, "platform", platform), patch.object(app, "corner", lambda platform: f"corner of {platform}"):
            self.assertIs(bridge.fit(*asked), True)
        return window.resize.call_args.args

    def test_on_a_mac_the_window_takes_the_width_asked_for_and_keeps_its_top_right_corner(self):
        self.assertEqual(self.fitted("darwin", 124, 357), (357, 124, "corner of darwin"))
        self.assertEqual(self.fitted("darwin", 700), (app.WIDTH, 700, "corner of darwin"))

    def test_on_windows_the_window_keeps_its_width(self):
        self.assertEqual(self.fitted("win32", 124, 357), (app.WIDTH, 124, "corner of win32"))

    def test_a_size_the_window_already_has_is_not_given_again(self):
        # Where the window is never cropped, the page still asks for its whole and its cropped width in turn.
        bridge, window = app.Bridge(), Mock()
        bridge._attach(window, 900)
        with patch.object(app.sys, "platform", "win32"), patch.object(app, "corner", lambda platform: "corner"):
            for width in (472, 320, 472, 320):
                self.assertIs(bridge.fit(124, width), True)
            self.assertEqual(window.resize.call_count, 1)
            bridge.fit(700, 472)
        self.assertEqual(window.resize.call_args_list[-1].args, (app.WIDTH, 700, "corner"))
        self.assertEqual(window.resize.call_count, 2)

    def test_a_window_placed_anew_gets_the_size_its_page_had_before_when_the_page_asks_for_it_again(self):
        # After the first run the panel's page is loaded again and its window placed while the page is still
        # empty, so by a small measure. The page then asks for the height it had before it was loaded again.
        bridge, window = app.Bridge(), Mock()
        window.evaluate_js.side_effect = lambda script: 195 if script == app.MEASURE else None
        bridge._attach(window, 900)
        with patch.object(app.sys, "platform", "darwin"), patch.object(app, "corner", lambda platform: "corner"):
            bridge.fit(700, 472)
            app.place(window, bridge, Mock(width=1440, height=924), left=False)
            self.assertEqual(window.resize.call_args.args, (app.WIDTH, 195))
            bridge.fit(700, 472)
        self.assertEqual(window.resize.call_args.args, (app.WIDTH, 700, "corner"))
        self.assertEqual(window.resize.call_count, 3)

    def test_the_corner_that_stays_is_the_right_one_only_where_the_window_is_cropped(self):
        point = Mock(NORTH=1, WEST=2, EAST=4)
        with patch.dict(sys.modules, {"webview": Mock(), "webview.window": Mock(FixPoint=point)}):
            self.assertEqual((app.corner("darwin"), app.corner("win32")), (1 | 4, 1 | 2))

    def test_a_size_asked_for_while_the_panel_stepped_aside_is_given_when_it_comes_back(self):
        bridge, window = app.Bridge(), Mock()
        bridge._attach(window, 900)
        with patch.object(app.sys, "platform", "darwin"), patch.object(app, "corner", lambda platform: "corner"):
            bridge._step_aside()
            bridge.fit(124, 357)
            window.resize.assert_not_called()
            bridge._come_back()
        window.resize.assert_called_once_with(357, 124, "corner")


class OnceTest(unittest.TestCase):
    def test_the_watch_is_started_once_however_often_the_page_loads(self):
        calls = []
        start = panel_closing.once(lambda: calls.append(1))
        start()
        start()
        self.assertEqual(calls, [1])


if __name__ == "__main__":
    unittest.main()
