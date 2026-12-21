"""The parts of the window that can be checked without opening one."""
import math
from pathlib import Path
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

    def test_what_is_not_a_finite_number_is_refused(self):
        for value in (None, "700", True, math.nan, math.inf, [700]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                app.window_height(value, 900)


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


class OnceTest(unittest.TestCase):
    def test_the_watch_is_started_once_however_often_the_page_loads(self):
        calls = []
        start = panel_closing.once(lambda: calls.append(1))
        start()
        start()
        self.assertEqual(calls, [1])


if __name__ == "__main__":
    unittest.main()
