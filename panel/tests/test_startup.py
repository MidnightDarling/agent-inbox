"""Starting the panel when the user signs in: off until the user switches it on, and always shown as the system has it.

No test here touches what the computer it runs on starts by itself: the system is a stand-in, or macOS's own code at work in a throwaway home.
"""
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

PANEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PANEL))
import app  # first: it puts the modules the panel shares with the old one on the path
import panel_first as first
import panel_startup
import service
import system_macos as mac
from sign_in import NotInstalled, OPTION, SwitchedOff, TooLong
from test_service import Quiet

OURS = "/Applications/Howlbox.app/Contents/MacOS/Howlbox"
PRESS_ON, PRESS_OFF = {"startup": True}, {"startup": False}


class Computer:
    """A stand-in for the system: the one entry it has for us, and a note of everything it was asked to change."""

    def __init__(self):
        self.ours, self.entry, self.asked, self.again = OURS, "", [], []
        # What goes wrong when it is asked to change the entry, or to read it.
        self.trouble = self.unreadable = None

    def startup_command(self):
        return self.ours

    def current_startup(self):
        if self.unreadable:
            raise self.unreadable
        return self.entry

    def set_startup(self, on):
        self.asked.append(on)
        if self.trouble:
            raise self.trouble
        self.entry, self.unreadable = self.ours if on else "", None

    def open_again(self, allowed):
        self.again.append(allowed)
        return True


class OnThisComputer(unittest.TestCase):
    """Panels on a throwaway folder, on a computer that is a stand-in."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(service.alerts, "Player", Quiet))
        self.computer = Computer()
        self.enterContext(patch.object(panel_startup, "system", self.computer))

    def panel(self):
        return service.Service(self.folder, figures={}, roster=list, asking={}, startup=panel_startup.Startup())

    def press(self, panel, settings):
        """What the page is answered when it sends `settings`, through its window as always."""
        return app.Bridge(panel).save(settings)

    def shown(self, panel):
        return panel.snapshot()["settings"]["startup"]

    def saved(self, name="panel.json", **prefs):
        (self.folder / name).write_text(json.dumps(prefs), "utf8")

    def on_file(self):
        path = self.folder / "panel.json"
        return json.loads(path.read_text("utf8")) if path.exists() else None


class OnlyTheUser(OnThisComputer):
    """Nobody but the user switches it on."""

    def look(self, panel):
        store = panel.store()
        self.addCleanup(store.c.close)
        panel.scan(store, tuple(lambda since: () for _ in service.IDS), None, None)

    def test_it_is_off_and_neither_a_first_start_nor_a_later_one_nor_any_other_setting_switches_it_on(self):
        for start in ("first", "second", "third"):
            with self.subTest(start=start):
                panel = self.panel()
                self.assertIs(self.shown(panel), False)
                self.look(panel)
                bridge = first.FirstBridge(panel, "# HOWL\n", lambda: [True] * 5, lambda: None, lambda: None)
                bridge.first()
                bridge.connect("claude", True)
                bridge.done()
                self.press(panel, {"volume": 20, "wake": False, "updates": False, "sync": True, "language": "de"})
                panel.remember("pinned", False)
                self.look(panel)
                self.assertIs(self.shown(panel), False)
        self.assertEqual(self.computer.asked, [])

    def test_nor_does_an_upgrade_or_whatever_a_settings_file_says_of_it(self):
        for name in ("settings.json", "panel.json"):
            self.saved(name, visible=["Claude Code"], startup=True, start_at_login=True)
            with self.subTest(name):
                panel = self.panel()
                self.look(panel)
                self.assertIs(self.shown(panel), False)
        self.assertEqual(self.computer.asked, [])

    def test_a_press_switches_it_on_and_another_takes_it_away_again(self):
        panel = self.panel()
        self.assertIs(self.press(panel, PRESS_ON)["startup"], True)
        self.assertEqual((self.shown(panel), self.computer.entry), (True, OURS))
        self.assertIs(self.press(panel, PRESS_OFF)["startup"], False)
        self.assertEqual((self.shown(panel), self.computer.entry), (False, ""))
        self.assertEqual(self.computer.asked, [True, False])

    def test_a_value_that_is_neither_yes_nor_no_is_no_press(self):
        panel = self.panel()
        for value in ("yes", 1, None, [], {}):
            with self.subTest(value=value):
                self.assertIs(self.press(panel, {"startup": value})["startup"], False)
        self.assertEqual(self.computer.asked, [])


class AsTheSystemHasIt(OnThisComputer):
    """The system alone knows how it stands. Nothing of it is kept here."""

    def test_nothing_of_it_is_written_into_the_settings(self):
        panel = self.panel()
        self.press(panel, PRESS_ON)
        self.assertIsNone(self.on_file(), "a press on this switch is none of the settings' business")
        self.press(panel, {**PRESS_OFF, "volume": 20})
        self.assertEqual(self.on_file()["volume"], 20)
        self.assertNotIn("startup", self.on_file())

    def test_an_entry_that_somebody_took_away_shows_it_off(self):
        panel = self.panel()
        self.press(panel, PRESS_ON)
        self.computer.entry = ""
        self.assertIs(self.shown(panel), False)
        self.assertEqual(self.computer.asked, [True], "and it is not put back")

    def test_a_program_that_was_moved_shows_it_off_until_the_user_switches_it_on_from_there(self):
        self.press(self.panel(), PRESS_ON)
        self.computer.ours = "/Users/somebody/Howlbox.app/Contents/MacOS/Howlbox"
        panel = self.panel()
        self.assertIs(self.shown(panel), False)
        self.assertIs(self.press(panel, PRESS_ON)["startup"], True)
        self.assertEqual(self.computer.entry, self.computer.ours, "one entry, for the program where it is now")

    def test_a_path_written_in_other_capitals_is_the_same_program(self):
        self.computer.entry = OURS.replace("Applications", "applications")
        self.assertIs(self.shown(self.panel()), True)

    def test_a_system_that_starts_nothing_has_no_such_line(self):
        self.computer.ours = ""
        panel = self.panel()
        self.assertIsNone(self.shown(panel))
        self.assertIsNone(self.press(panel, {"volume": 20})["startup"])

    def test_an_entry_that_cannot_be_read_shows_it_off_is_written_down_once_and_a_press_puts_it_right(self):
        self.computer.unreadable = PermissionError("/Users/somebody/Library/LaunchAgents")
        panel = self.panel()
        with self.assertLogs(level="WARNING") as logs:
            self.assertEqual([self.shown(panel), self.shown(panel)], [False, False])
        self.assertEqual(len(logs.output), 1)
        self.assertIn("PermissionError", logs.output[0])
        self.assertNotIn("somebody", logs.output[0], "of an error only its kind is written down")
        self.assertIs(self.press(panel, PRESS_ON)["startup"], True)

    def test_whatever_goes_wrong_with_it_the_replies_are_still_shown(self):
        self.computer.unreadable = RuntimeError("something nobody thought of")
        with self.assertLogs(level="WARNING"):
            self.assertEqual(self.panel().snapshot()["replies"], [])

    def test_a_look_at_records_that_are_not_the_users_own_does_not_ask_the_system(self):
        # As `--self-check` does, whose fingerprint must not depend on what this computer starts.
        self.computer.entry = OURS
        subject = service.Service(self.folder, figures={}, roster=list, asking={})
        self.assertIsNone(self.shown(subject))

    def test_the_panel_the_user_opens_does_ask(self):
        self.computer.entry = OURS
        with patch.object(service, "readers", tuple):
            self.assertIs(service.Service(self.folder).for_page()[1]["startup"], True)


class NotTaken(OnThisComputer):
    """The system does not do it. The switch goes back, and the page is told why, by a name it has words for."""

    REASONS = ((TooLong(), "tooLong"), (NotInstalled(), "notInstalled"), (SwitchedOff(), "switchedOff"),
               (PermissionError(13, "Permission denied", "/Users/somebody/Library/LaunchAgents"), "denied"), (OSError(28, "No space left on device"), "failed"))

    def test_the_answer_shows_it_off_and_says_why(self):
        for trouble, why in self.REASONS:
            with self.subTest(why):
                panel, self.computer.trouble = self.panel(), trouble
                with self.assertLogs(level="WARNING") as logs:
                    answer = self.press(panel, PRESS_ON)
                self.assertEqual((answer["startup"], answer["refused"]), (False, why))
                self.assertIs(self.shown(panel), False)
                self.assertEqual(len(logs.output), 1)
                self.assertIn(type(trouble).__name__, logs.output[0])
                self.assertNotIn("somebody", logs.output[0], "of an error only its kind is written down")

    def test_so_it_does_when_it_cannot_be_switched_off(self):
        panel = self.panel()
        self.press(panel, PRESS_ON)
        self.computer.trouble = PermissionError()
        with self.assertLogs(level="WARNING"):
            answer = self.press(panel, PRESS_OFF)
        self.assertEqual((answer["startup"], answer["refused"]), (True, "denied"))

    def test_an_entry_that_was_taken_and_is_not_there_afterwards_is_not_taken(self):
        with patch.object(self.computer, "set_startup", lambda on: None), self.assertLogs(level="WARNING"):
            answer = self.press(self.panel(), PRESS_ON)
        self.assertEqual((answer["startup"], answer["refused"]), (False, "failed"))

    def test_an_error_on_the_way_to_what_was_asked_is_no_refusal(self):
        # Windows took the entry away, and could not take away the note beside it.
        panel = self.panel()
        self.press(panel, PRESS_ON)

        def half(on):
            self.computer.entry = ""
            raise PermissionError
        with patch.object(self.computer, "set_startup", half):
            answer = self.press(panel, PRESS_OFF)
        self.assertIs(answer["startup"], False)
        self.assertNotIn("refused", answer)

    def test_an_answer_with_nothing_refused_says_nothing_of_it_and_neither_does_a_snapshot(self):
        panel = self.panel()
        self.computer.trouble = PermissionError()
        with self.assertLogs(level="WARNING"):
            self.press(panel, PRESS_ON)
        self.assertNotIn("refused", panel.snapshot()["settings"])
        self.computer.trouble = None
        self.assertNotIn("refused", self.press(panel, PRESS_ON))
        self.assertNotIn("refused", self.press(panel, {"volume": 20}))

    def test_what_else_was_changed_in_the_same_moment_is_kept_all_the_same(self):
        self.computer.trouble = PermissionError()
        with self.assertLogs(level="WARNING"):
            answer = self.press(self.panel(), {**PRESS_ON, "volume": 20})
        self.assertEqual((answer["volume"], answer["startup"], self.on_file()["volume"]), (20, False, 20))

    def test_where_that_cannot_be_kept_nothing_is_switched_either(self):
        # The page takes back all it sent with a save that failed: an entry made by then would stand against what it shows.
        with patch.object(service.Service, "change", Mock(side_effect=OSError)), self.assertRaises(OSError):
            self.press(self.panel(), {**PRESS_ON, "volume": 20})
        self.assertEqual(self.computer.asked, [])

    def test_the_page_has_words_for_every_reason_in_every_language(self):
        words = (PANEL / "scripts" / "strings.js").read_text("utf8")
        tables = re.findall(r"\n  startupRefused: \{(.*?)\n  \},", words, re.S)
        self.assertEqual(len(tables), 3)
        for table in tables:
            self.assertEqual(set(re.findall(r"^    (\w+): '", table, re.M)), {*panel_startup.WHY.values(), panel_startup.OTHERWISE})


class InStep(OnThisComputer):
    """The page shows it as it stands, whoever changed it, and never as it stood before."""

    def test_what_the_user_changed_in_the_system_reaches_the_page_at_the_next_look(self):
        panel, pushes = self.panel(), []
        steps = [lambda: setattr(self.computer, "entry", OURS), lambda: None, lambda: setattr(self.computer, "entry", ""), lambda: None]

        def wait(_):
            steps.pop(0)() if steps else panel.stopped.set()
        with patch.object(service, "readers", lambda: (lambda since: (),) * len(service.IDS)), patch.object(panel.stopped, "wait", wait):
            panel.watch(pushes.append)
        self.assertEqual([push["settings"]["startup"] for push in pushes], [False, True, False], "handed over once for each change, and not again")

    def test_a_snapshot_made_before_a_press_has_a_lower_number_than_the_answer_to_it(self):
        panel = self.panel()
        before = panel.snapshot()["settings"]
        kept = self.press(panel, PRESS_ON)
        self.assertLess(before["revision"], kept["revision"])
        self.assertEqual(panel.snapshot()["settings"], kept, "and one made after it says the same")

    def test_a_look_that_began_before_a_press_is_not_taken_for_one_after_it(self):
        panel, looking, go = self.panel(), threading.Event(), threading.Event()
        read = self.computer.current_startup

        def slow():
            said = read()
            looking.set()
            go.wait(5)
            return said
        with patch.object(self.computer, "current_startup", slow):
            look = threading.Thread(target=panel.page_is_behind)
            look.start()
            self.assertTrue(looking.wait(5))
        press = threading.Thread(target=self.press, args=(panel, PRESS_ON))
        press.start()
        press.join(.1)
        self.assertEqual(self.computer.asked, [], "the press waits until the look is done")
        go.set()
        look.join(5)
        press.join(5)
        self.assertEqual(self.computer.asked, [True])
        self.assertIs(panel.for_page()[1]["startup"], True)


class OnceAtSignIn(OnThisComputer):
    """macOS opens again at sign-in what was open at sign-out. What it starts at sign-in anyway would then come twice."""

    def test_while_it_is_on_the_system_is_told_once_not_to_open_the_panel_again_by_itself(self):
        panel = self.panel()
        self.shown(panel)
        self.assertEqual(self.computer.again, [], "off, that is between the user and the system")
        self.press(panel, PRESS_ON)
        self.shown(panel)
        self.assertEqual(self.computer.again, [False])
        self.press(panel, PRESS_OFF)
        self.shown(panel)
        self.assertEqual(self.computer.again, [False, True])

    def test_a_panel_that_finds_it_on_tells_the_system_too(self):
        self.computer.entry = OURS
        self.shown(self.panel())
        self.assertEqual(self.computer.again, [False])

    def test_a_system_that_fails_over_it_leaves_the_switch_and_the_replies_as_they_are(self):
        self.computer.entry = OURS
        with patch.object(self.computer, "open_again", Mock(side_effect=RuntimeError)), self.assertLogs(level="WARNING"):
            snapshot = self.panel().snapshot()
        self.assertEqual((snapshot["settings"]["startup"], snapshot["replies"]), (True, []))

    def test_a_system_that_could_not_be_told_yet_is_told_at_the_next_look(self):
        self.computer.entry = OURS
        panel, told = self.panel(), iter([False, True])
        with patch.object(self.computer, "open_again", Mock(side_effect=lambda allowed: next(told))) as again:
            for _ in range(4):
                self.shown(panel)
        self.assertEqual(again.call_count, 2)


class GivesWay(unittest.TestCase):
    """macOS runs the entry at sign-in, and also at once when the user allows it in System Settings: beside a panel that is open."""

    def started(self, arguments, already):
        with patch.object(app.system, "open_already", lambda: already), patch.object(app, "create", Mock(return_value=(None, None))) as create, \
                patch.multiple(app, panel_dock=Mock(), panel_windows=Mock()):
            self.assertEqual(app.main(arguments), 0)
        return create.called

    def test_a_panel_started_by_the_system_ends_where_one_is_open_already(self):
        self.assertIs(self.started([OPTION], already=True), False)
        self.assertIs(self.started([OPTION], already=False), True)

    def test_a_panel_started_by_the_user_does_not(self):
        self.assertIs(self.started([], already=True), True)


class OnAMac(OnThisComputer):
    """macOS's own code, in a throwaway home."""

    def setUp(self):
        super().setUp()
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(Path, "home", return_value=self.home))
        self.enterContext(patch.object(panel_startup, "system", mac))
        self.agents = self.home / "Library/LaunchAgents"

    def entries(self):
        return sorted(path.name for path in self.agents.iterdir()) if self.agents.exists() else []

    def test_nothing_is_there_before_the_press_one_file_after_it_and_nothing_after_the_next(self):
        panel = self.panel()
        self.assertIs(self.shown(panel), False)
        self.assertFalse((self.home / "Library").exists(), "a start leaves no trace")
        self.assertIs(self.press(panel, PRESS_ON)["startup"], True)
        self.assertEqual(self.entries(), ["io.github.midnightdarling.howlbox.plist"])
        self.assertIs(self.press(panel, PRESS_OFF)["startup"], False)
        self.assertEqual(self.entries(), [])

    def test_a_file_that_was_deleted_by_hand_shows_it_off(self):
        panel = self.panel()
        self.press(panel, PRESS_ON)
        (self.agents / "io.github.midnightdarling.howlbox.plist").unlink()
        self.assertIs(self.shown(panel), False)

    @unittest.skipIf(sys.platform == "win32" or not hasattr(os, "geteuid") or os.geteuid() == 0, "needs a folder that this account may not write into")
    def test_a_folder_that_may_not_be_written_into_leaves_the_switch_as_it_was_either_way(self):
        panel = self.panel()
        self.press(panel, PRESS_ON)
        for start, press in ((True, PRESS_OFF), (False, PRESS_ON)):
            with self.subTest(on=start):
                before = self.entries()
                self.agents.chmod(0o500)
                self.addCleanup(self.agents.chmod, 0o700)
                with self.assertLogs(level="WARNING"):
                    answer = self.press(panel, press)
                self.assertEqual((answer["startup"], answer["refused"], self.entries()), (start, "denied", before))
                self.agents.chmod(0o700)
                self.press(panel, PRESS_OFF)


if __name__ == "__main__":
    unittest.main()
