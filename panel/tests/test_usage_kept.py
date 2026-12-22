"""What a vendor's tool last told is kept between two starts, and only for as long as there is leave to ask it."""
import json
from pathlib import Path
import sys
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service  # first: it puts the modules the panel shares on the path
import panel_asking
import panel_first
from test_service import Folder, Quiet

AG = service.IDS.index("ag")
NAME = service.feeds.NAMES[AG]
LEAVE = {"visible": [NAME], "usage_allowed": [NAME]}


def window(used, age=0, left=3600, group=None):
    """A five-hour window that was told `age` seconds ago and resets in `left` seconds."""
    now = time.time()
    return service.usage.Window("five_hour", used, now - age, now + left, 18000, group)


class Tool:
    """Stands in for a vendor's tool that takes its time: it answers when it is let to."""

    def __init__(self, *windows):
        self.windows, self.asked, self.may_answer = windows, 0, threading.Event()

    def __call__(self):
        self.asked += 1
        if not self.may_answer.wait(5):
            raise TimeoutError
        return self.windows


class Case(Folder):
    def setUp(self):
        super().setUp()
        # A test must not make a sound, and starts no real player.
        self.enterContext(patch.object(service.alerts, "Player", Quiet))
        self.file = self.folder / "antigravity-usage.json"

    def settings(self, **prefs):
        (self.folder / "panel.json").write_text(json.dumps(prefs), "utf8")

    def panel(self, tool):
        """A panel started on the folder. A tool that a test leaves at work is let to answer when the test ends."""
        if isinstance(tool, Tool):
            self.addCleanup(tool.may_answer.set)
        return service.Service(self.folder, figures={}, roster=list, asking={AG: tool}, tools={AG: lambda: "/tool"})

    def shown(self, panel):
        """What the page is given of Antigravity's windows: how much of each is used."""
        return [each["used"] for each in panel.snapshot()["usage"].get("ag", {}).get("windows", [])]

    def until(self, holds, what):
        end = time.time() + 5
        while not holds():
            self.assertLess(time.time(), end, what)
            time.sleep(.01)

    def told(self, *windows):
        """A panel that asked, was told `windows`, and has ended."""
        tool = Tool(*windows)
        tool.may_answer.set()
        panel = self.panel(tool)
        self.until(lambda: self.shown(panel), "the answer never came")
        self.assertTrue(self.file.is_file())

    def look(self, panel):
        """One look at the records, as the panel takes one every few seconds."""
        store = self.store(panel)
        panel.scan(store, tuple(lambda since: () for _ in service.IDS), None, None)


class NextStart(Case):
    def test_the_next_start_shows_the_last_answer_at_once_and_asks_again_behind_it(self):
        self.settings(**LEAVE)
        self.told(window(27.0, age=1800))
        slow = Tool(window(31.0))
        panel = self.panel(slow)
        entry = panel.snapshot()["usage"]["ag"]
        self.assertEqual([each["used"] for each in entry["windows"]], [27.0], "while the tool is still at work")
        self.assertAlmostEqual(entry["updatedAt"], time.time() - 1800, delta=30, msg="and it says how old it is")
        self.assertIs(entry["onRequest"], True)
        self.assertEqual(slow.asked, 1)
        slow.may_answer.set()
        self.until(lambda: self.shown(panel) == [31.0], "the new answer never took its place")

    def test_a_window_that_has_reset_since_is_not_shown(self):
        self.settings(**LEAVE)
        self.told(window(90.0, left=1), window(40.0, left=3600))
        time.sleep(1.1)
        self.assertEqual(self.shown(self.panel(Tool())), [40.0])

    def test_only_the_figures_and_their_times_are_kept(self):
        self.settings(**LEAVE)
        self.told(window(27.0, group="third_party"))
        kept = json.loads(self.file.read_text("utf8"))
        self.assertEqual(list(kept), ["windows"])
        self.assertEqual([sorted(each) for each in kept["windows"]], [["group", "kind", "resets_at", "seen_at", "span", "used"]])

    def test_an_answer_that_fails_leaves_the_last_one(self):
        self.settings(**LEAVE)
        self.told(window(27.0))

        def broken():
            raise OSError("no network")
        panel = self.panel(broken)
        with self.assertLogs(level="WARNING"):
            self.assertEqual(self.shown(panel), [27.0])
            self.until(lambda: panel._asking[AG]._failure, "the tool never failed")
        self.assertEqual(self.shown(panel), [27.0])
        self.assertEqual(self.shown(self.panel(Tool())), [27.0], "and the start after that still has it")

    def test_each_app_has_a_file_of_its_own(self):
        names = [service.feeds.NAMES[0], NAME]
        self.settings(visible=names, usage_allowed=names)

        def shown(panel):
            return {name: [each["used"] for each in entry["windows"]] for name, entry in panel.snapshot()["usage"].items()}
        both = {"gpt": [41.0], "ag": [27.0]}
        panel = service.Service(self.folder, figures={}, roster=list, asking={0: lambda: (window(41.0),), AG: lambda: (window(27.0),)}, tools={})
        self.until(lambda: shown(panel) == both, "the answers never came")
        self.until(lambda: not any(asked._asking for asked in panel._asking.values()), "they were never kept")
        self.assertEqual(sorted(path.name for path in self.folder.glob("*-usage.json")), ["antigravity-usage.json", "gpt-usage.json"])
        silent = {app: Tool() for app in (0, AG)}
        for tool in silent.values():
            self.addCleanup(tool.may_answer.set)
        self.assertEqual(shown(service.Service(self.folder, figures={}, roster=list, asking=silent, tools={})), both)

    def test_a_data_folder_from_an_earlier_version_starts_as_it_did(self):
        self.settings(**LEAVE)
        slow = Tool(window(31.0))
        panel = self.panel(slow)
        self.assertEqual(self.shown(panel), [])
        slow.may_answer.set()
        self.until(lambda: self.shown(panel) == [31.0], "the first answer never came")


class LeaveTakenBack(Case):
    def test_disconnecting_the_app_drops_what_was_told_from_the_panel_and_from_the_folder(self):
        self.settings(**LEAVE)
        self.told(window(27.0))
        panel = self.panel(Tool())
        self.assertEqual(self.shown(panel), [27.0])
        panel.save({"hidden": {"ag": True}})
        self.assertFalse(self.file.exists(), "at once, not with the next look")
        panel.save({"hidden": {"ag": False}})
        panel.allow("ag")
        self.assertEqual(self.shown(panel), [], "connected and allowed again, it starts from nothing")

    def test_disconnecting_it_on_the_first_run_does_the_same(self):
        self.settings(**LEAVE)
        self.told(window(27.0))
        panel = self.panel(Tool())
        self.shown(panel)
        panel_first.FirstBridge(panel, "# HOWL\n", lambda: [True] * len(service.IDS), lambda: None, lambda: None).connect("ag", False)
        self.assertFalse(self.file.exists())

    def test_so_it_is_when_another_panel_took_the_leave_back(self):
        self.settings(**LEAVE)
        self.told(window(27.0))
        panel = self.panel(Tool())
        self.settings(visible=[NAME])
        self.look(panel)
        self.assertFalse(self.file.exists())

    def test_a_start_without_leave_removes_what_an_earlier_one_left_and_shows_none_of_it(self):
        self.settings(**LEAVE)
        self.told(window(27.0))
        for prefs in ({"visible": [NAME]}, {"usage_allowed": [NAME]}, {}):
            with self.subTest(prefs=prefs):
                kept = self.file.read_text("utf8")
                self.settings(**prefs)
                self.assertEqual(self.shown(self.panel(Tool())), [])
                self.assertFalse(self.file.exists())
                self.file.write_text(kept, "utf8")

    def test_an_answer_that_was_on_its_way_is_not_taken_in(self):
        self.settings(**LEAVE)
        slow = Tool(window(31.0))
        panel = self.panel(slow)
        self.shown(panel)
        self.until(lambda: slow.asked, "the tool was never asked")
        panel.save({"hidden": {"ag": True}})
        slow.may_answer.set()
        self.until(lambda: not panel._asking[AG]._asking, "the tool never came back")
        self.assertFalse(self.file.exists())
        self.assertEqual(panel._asking[AG]._answer, ())

    def test_nor_is_one_when_another_panel_took_the_leave_back_meanwhile(self):
        self.settings(**LEAVE)
        slow = Tool(window(31.0))
        panel = self.panel(slow)
        self.shown(panel)
        self.until(lambda: slow.asked, "the tool was never asked")
        self.settings(visible=[NAME])
        slow.may_answer.set()
        self.until(lambda: not panel._asking[AG]._asking, "the tool never came back")
        self.assertFalse(self.file.exists(), "without another look at the settings")
        self.assertEqual(panel._asking[AG].get(), ())

    def test_a_look_that_still_found_the_leave_asks_nobody_once_it_is_gone(self):
        # The page disconnects the app after a look has read the settings and before it puts its question.
        self.settings(**LEAVE)
        self.told(window(27.0))
        tool = Tool(window(31.0))
        tool.may_answer.set()
        panel = self.panel(tool)
        self.until(lambda: self.shown(panel) == [31.0], "the answer never came")
        asked, follow = panel._asking[AG], panel.follow
        for question in (lambda: panel._usages({AG}), lambda: panel.refresh("ag")):
            self.settings(**LEAVE)
            follow()
            # Longer ago than the short pause, so that only the leave stands in the way of a question.
            asked._asked_at -= 20
            before = tool.asked

            def then_disconnected():
                found = follow()
                with patch.object(panel, "follow", follow):
                    panel.save({"hidden": {"ag": True}})
                return found
            with patch.object(panel, "follow", then_disconnected):
                question()
            self.assertEqual((tool.asked, asked._asking, self.file.exists()), (before, False, False))

    def test_a_start_on_settings_that_cannot_be_read_leaves_the_file_where_it_is(self):
        self.settings(**LEAVE)
        self.told(window(27.0))
        (self.folder / "panel.json").write_text("{", "utf8")
        with self.assertLogs(level="WARNING"):
            self.assertEqual(self.shown(self.panel(Tool())), [])
        self.assertTrue(self.file.exists(), "whether the leave still stands is not known")

    def test_settings_that_cannot_be_read_just_then_cost_nothing(self):
        self.settings(**LEAVE)
        self.told(window(27.0))
        panel = self.panel(Tool())
        (self.folder / "panel.json").write_text("{", "utf8")
        with self.assertLogs(level="WARNING"):
            self.look(panel)
        self.assertTrue(self.file.exists(), "the leave may still stand")
        self.settings(**LEAVE)
        self.assertEqual(self.shown(panel), [27.0])


class Asking(unittest.TestCase):
    """The question is not put more often for all this."""

    def test_after_the_leave_came_back_the_next_question_waits_for_the_short_pause_only(self):
        clock, calls = [0.0], []
        asked = panel_asking.Asked(lambda: calls.append(1) or (len(calls),), every=300, soonest=15, clock=lambda: clock[0])

        def settled(count):
            end = time.time() + 5
            while len(calls) < count or asked._asking:
                self.assertLess(time.time(), end)
                time.sleep(.01)
        asked.get()
        settled(1)
        clock[0] = 5.0
        asked.forget()
        self.assertEqual(asked.get(), ())
        clock[0] = 14.0
        asked.get()
        self.assertEqual(len(calls), 1, "too soon after the last question")
        clock[0] = 15.0
        asked.get()
        settled(2)
        self.assertEqual(asked.get(), (2,))
        clock[0] = 100.0
        asked.get()
        self.assertEqual(len(calls), 2, "and from then on as seldom as before")


class File(Case):
    def last(self):
        return panel_asking.LastAnswer(self.file)

    def test_what_is_no_answer_is_passed_over(self):
        good = {"kind": "five_hour", "used": 5.0, "seen_at": 1000.0, "resets_at": None, "span": 18000, "group": 7}
        rows = ["not a window", {}, {**good, "kind": 3}, {**good, "used": "much"}, {**good, "used": -1}, {**good, "used": True},
                {**good, "seen_at": None}, {**good, "span": None}, {**good, "span": 0}, good]
        self.file.write_text(json.dumps({"windows": rows}), "utf8")
        self.assertEqual(self.last().load(), (service.usage.Window("five_hour", 5.0, 1000.0, None, 18000, None),))
        for text in ('{"windows": 3}', "{}"):
            with self.subTest(text=text):
                self.file.write_text(text, "utf8")
                self.assertEqual(self.last().load(), ())

    def test_a_damaged_file_is_written_down_and_starts_from_nothing(self):
        for text in ("", "[]", '{"windows": ['):
            with self.subTest(text=text), self.assertLogs(level="WARNING"):
                self.file.write_text(text, "utf8")
                self.assertEqual(self.last().load(), ())

    def test_a_damaged_file_is_told_of_only_when_the_panel_has_its_log(self):
        # The program names its log after it has made the service. The first warning before that would send all of them elsewhere.
        self.settings(**LEAVE)
        self.file.write_text("{", "utf8")
        with self.assertNoLogs(level="WARNING"):
            panel = self.panel(Tool())
        with self.assertLogs(level="WARNING"):
            self.assertEqual(self.shown(panel), [])

    def test_where_it_cannot_be_kept_the_answer_is_shown_all_the_same_and_that_is_said_once(self):
        self.settings(**LEAVE)
        tool = Tool(window(27.0))
        tool.may_answer.set()
        panel = self.panel(tool)
        with patch.object(panel_asking, "_replace", side_effect=PermissionError), self.assertLogs(level="WARNING") as logs:
            self.until(lambda: self.shown(panel) == [27.0], "the answer was lost with the file")
            panel._asking[AG]._kept.save(tool.windows)
        self.assertEqual(len(logs.output), 1)
        self.assertFalse(self.file.exists())


if __name__ == "__main__":
    unittest.main()
