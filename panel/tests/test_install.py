"""When the installer floats, what its page is given, and what comes of installing. Nothing is installed or opened here."""
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

PANEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PANEL))
import packaged
import panel_install as install
import panel_place as place


class When(unittest.TestCase):
    def wanted(self, arguments=(), platform="darwin", homeless=True):
        import system_macos

        with patch.object(system_macos, "not_installed", lambda: homeless):
            return install.wanted(list(arguments), platform)

    def test_it_floats_when_the_app_is_opened_where_it_cannot_stay(self):
        self.assertTrue(self.wanted())

    def test_not_once_the_app_is_in_its_place(self):
        self.assertFalse(self.wanted(homeless=False))

    def test_not_from_source_and_not_on_another_system(self):
        self.assertFalse(install.wanted([], "darwin"))
        self.assertFalse(self.wanted(platform="win32"))

    def test_not_when_the_app_was_asked_for_something(self):
        for option in ("--mock", "--first", "--at-sign-in", "--data=somewhere"):
            self.assertFalse(self.wanted([option]), option)

    def test_the_packaged_app_begins_with_it(self):
        with patch.object(install, "wanted", lambda arguments: True), patch.object(install, "main", lambda: 7), patch.object(sys, "dont_write_bytecode", True):
            self.assertEqual(packaged.main([]), 7)

    def test_a_check_of_the_app_is_never_an_installer(self):
        with patch.object(install, "main", side_effect=AssertionError("a window was opened")), patch.object(packaged, "check", lambda arguments: 0):
            self.assertEqual(packaged.main([packaged.CHECK]), 0)


class Rehearsal(unittest.TestCase):
    def test_it_starts_by_itself_with_nothing_but_its_own_folder_on_the_path(self):
        # As the command in its first lines does. A suite that has loaded other modules before would not notice.
        asked = subprocess.run([sys.executable, "-B", "-c", "import panel_install"], cwd=PANEL, capture_output=True, text=True)
        self.assertEqual((asked.returncode, asked.stderr), (0, ""))


class Bridge(unittest.TestCase):
    def setUp(self):
        self.over, self.opened = [], []
        self.bridge = install.InstallBridge({"language": "en"}, lambda: self.over.append(True), lambda: Path("/made-up/Howlbox.app"), self.opened.append)

    def test_a_page_that_has_asked_but_shows_nothing_is_not_taken_for_seen(self):
        self.assertEqual(self.bridge.begin(), {"language": "en"})
        self.assertFalse(self.bridge.seen)
        self.bridge.here()
        self.assertTrue(self.bridge.seen)

    def test_whoever_has_left_is_installed_nothing(self):
        put = []
        bridge = install.InstallBridge({}, lambda: None, lambda: put.append(True), self.opened.append)
        bridge.done()
        self.assertEqual((bridge.install()["installed"], put), (False, []))

    def test_the_window_stays_while_the_app_is_put_into_its_place_and_a_second_call_does_nothing(self):
        told = []

        def put():
            told.append((bridge.closing(), bridge.install()["installed"]))
            return Path("/made-up")
        bridge = install.InstallBridge({}, lambda: None, put, self.opened.append)
        self.assertTrue(bridge.closing())
        self.assertTrue(bridge.install()["installed"])
        self.assertEqual((told, bridge.closing()), ([(False, False)], True))

    def test_once_installed_the_new_app_is_opened_however_the_page_ends(self):
        self.assertEqual(self.bridge.install(), {"installed": True})
        self.bridge.done()
        self.assertEqual((self.opened, self.over), ([Path("/made-up/Howlbox.app")], [True]))

    def test_once_installed_the_new_app_is_opened_when_the_window_is_closed_past_the_page_too(self):
        # As Command-Q does.
        self.bridge.install()
        self.assertTrue(self.bridge.closing())
        self.bridge.done()
        self.assertEqual(self.opened, [Path("/made-up/Howlbox.app")])

    def test_nothing_is_opened_that_was_not_installed(self):
        self.assertTrue(self.bridge.closing())
        self.bridge.done()
        self.assertEqual((self.opened, self.over), ([], [True]))

    def test_the_end_comes_once(self):
        self.bridge.install()
        self.bridge.done()
        self.bridge.done()
        self.assertEqual((len(self.opened), self.over), (1, [True]))

    def test_the_page_is_told_why_it_could_not_be(self):
        def refuse():
            raise place.Refused(place.NEWER, "2.10.0")
        bridge = install.InstallBridge({}, lambda: None, refuse, self.opened.append)
        self.assertEqual(bridge.install(), {"installed": False, "why": "newer", "version": "2.10.0"})

    def test_what_nobody_thought_of_is_told_as_not_written(self):
        def break_off():
            raise RuntimeError("made up")
        bridge = install.InstallBridge({}, lambda: None, break_off, self.opened.append)
        with self.assertLogs(level="WARNING"):
            self.assertEqual(bridge.install(), {"installed": False, "why": "kept", "version": None})

    def test_an_app_that_cannot_be_opened_still_ends_it(self):
        def refuse(app):
            raise OSError("made up")
        bridge = install.InstallBridge({}, lambda: self.over.append(True), lambda: Path("/made-up"), refuse)
        bridge.install()
        with self.assertLogs(level="WARNING"):
            bridge.done()
        self.assertEqual(self.over, [True])


if __name__ == "__main__":
    unittest.main()
