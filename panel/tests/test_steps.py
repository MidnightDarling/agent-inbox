"""What the page is told of steps: only of the apps that are connected, and only what changed."""
from pathlib import Path
import sqlite3
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service  # first: it puts the shared readers on the search path
import panel_steps
from at_work import Nobody
from test_service import Folder, setUpModule  # noqa: F401  (no sound in these tests either)

ONE = {"id": "live:a", "app": "claude", "thread": "local_1", "title": "The shop", "at": 5.0, "work": {"calls": 1}}


class Follower:
    """Stands in for the look at the transcripts."""

    def __init__(self, *looks):
        self.looks, self.taken = list(looks), 0

    def look(self):
        self.taken += 1
        found = self.looks.pop(0) if len(self.looks) > 1 else self.looks[0]
        if isinstance(found, Exception):
            raise found
        return found


class Told(Folder):
    def following(self, *looks, **prefs):
        subject = self.service(**(prefs or {"visible": ["Claude Code"]}))
        follower = Follower(*looks)
        self.enterContext(patch.object(panel_steps.claude_steps, "Working", lambda: follower))
        return subject, follower

    def watch(self, subject, looks, apart=()):
        """What a watch of that many looks hands to the page, with no reply and no figure that changes. The clock stands still between
        two looks, or goes on by the seconds in `apart`."""
        pushes, left, clock, apart = [], [None] * (looks - 1), [time.time()], list(apart)

        def wait(_):
            clock[0] += apart.pop(0) if apart else 0
            left.pop() if left else subject.stopped.set()
        self.enterContext(patch.object(service, "readers", lambda: (lambda since: (),) * len(service.IDS)))
        self.enterContext(patch.object(service.time, "time", lambda: clock[0]))
        self.enterContext(patch.object(subject.stopped, "wait", wait))
        subject.watch(pushes.append)
        return pushes

    def test_a_snapshot_tells_who_is_at_work(self):
        subject, _ = self.following([ONE])
        self.assertEqual(subject.snapshot()["working"], [])
        self.assertTrue(subject.follow_work())
        self.assertEqual(subject.snapshot()["working"], [ONE])

    def test_nobody_looks_at_claude_while_it_is_not_connected(self):
        subject, follower = self.following([ONE], visible=["Hermes"])
        with patch.object(panel_steps.claude_steps, "behind", side_effect=AssertionError("read")):
            self.assertIsNone(subject.steps("c:x:y"))
        self.assertFalse(subject.follow_work())
        self.assertEqual((follower.taken, subject.snapshot()["working"]), (0, []))

    def test_once_it_is_disconnected_nothing_is_held_of_it(self):
        subject, _ = self.following([ONE])
        subject.follow_work()
        subject.save({"hidden": {"claude": True}})
        self.assertEqual(subject.snapshot()["working"], [])
        self.assertTrue(subject.follow_work())
        self.assertEqual((subject._followers, subject._at_work), ({}, {}))

    def test_the_page_is_told_of_the_work_alone_when_nothing_else_has_changed(self):
        later = {**ONE, "at": 6.0, "work": {"calls": 2}}
        subject, _ = self.following([ONE], [ONE], [later], [])
        first, *others = self.watch(subject, 5)
        self.assertEqual((first["working"], "replies" in first), ([ONE], True))
        self.assertEqual(others, [{"working": [later]}, {"working": []}])

    def test_where_nothing_happens_the_page_is_told_once_a_minute_and_so_says_anew_how_long_ago_everybody_spoke(self):
        subject, _ = self.following([])
        whole, *others = self.watch(subject, 7, apart=[25] * 6)
        self.assertIn("replies", whole)
        self.assertEqual(others, [{"working": []}] * 2, "after 75 s and after 150 s")

    def test_the_minute_counts_from_the_last_thing_the_page_was_told(self):
        subject, _ = self.following([], [], [ONE])
        _, *others = self.watch(subject, 5, apart=[25] * 4)
        self.assertEqual(others, [{"working": [ONE]}], "told after 50 s, and not again before 110 s have gone by")

    def test_a_clock_that_was_set_back_does_not_leave_the_page_waiting(self):
        subject, _ = self.following([])
        _, *others = self.watch(subject, 4, apart=[-3600, 25, 25])
        self.assertEqual(others, [{"working": []}])

    def test_what_could_not_be_handed_over_is_handed_over_again(self):
        subject, _ = self.following([ONE], [], [], [])
        told = []

        def push(given):
            told.append(given)
            if len(told) == 2:
                raise RuntimeError("the page did not answer")
        left = [None] * 3
        self.enterContext(patch.object(service, "readers", lambda: (lambda since: (),) * len(service.IDS)))
        self.enterContext(patch.object(subject.stopped, "wait", lambda _: left.pop() if left else subject.stopped.set()))
        with self.assertLogs(level="WARNING"):
            subject.watch(push)
        self.assertEqual(told[1:], [{"working": []}, {"working": []}], "told again after it failed, and then no more")

    def test_nobody_is_opened_any_more_once_claude_is_disconnected(self):
        subject, _ = self.following([ONE])
        subject.follow_work()
        subject.save({"hidden": {"claude": True}})
        self.assertFalse(subject.open("live:a"))

    def test_a_look_that_fails_is_said_once_and_ends_nothing(self):
        subject, _ = self.following(OSError("gone"))
        with self.assertLogs(level="WARNING") as said:
            pushes = self.watch(subject, 3)
        self.assertEqual((len(said.output), len(pushes)), (1, 1))

    def test_the_conversation_of_one_at_work_can_be_opened(self):
        subject, _ = self.following([ONE])
        subject.follow_work()
        gone = []
        with patch.object(service, "jump", gone.append), patch.object(service.threading, "Thread", lambda target, args, daemon: type("Now", (), {"start": lambda self: target(*args)})()):
            self.assertTrue(subject.open("live:a"))
            self.assertFalse(subject.open("live:b"))
        self.assertEqual([(note.app, note.target) for note in gone], [(2, "local_1")])

    def test_the_steps_of_a_reply_are_read_when_they_are_asked_for(self):
        subject, _ = self.following([])
        with patch.object(panel_steps.claude_steps, "behind", side_effect=lambda key: {"calls": key}):
            self.assertEqual(subject.steps("c:x:y"), {"calls": "c:x:y"})
        self.assertIsNone(subject.steps(7))


class Others(Folder):
    """GPT, Antigravity, Hermes, Muse and Grok, beside Claude."""

    NAMES = {"gpt": ("GPT", "gpt_steps"), "ag": ("Antigravity", "antigravity_steps"), "claude": ("Claude Code", "claude_steps"), "hermes": ("Hermes", "hermes_steps"),
             "muse": ("Muse", "muse_steps"), "grok": ("Grok", "grok_steps"), "build": ("Grok Build", "grok_build")}

    def at_work(self, at=5.0, **threads):
        """These apps each have somebody at work, in the conversation that is named."""
        for app, thread in threads.items():
            one = {"id": f"live:{thread}", "app": app, "thread": thread, "title": "The shop", "at": at, "work": {"calls": 1}}
            follower = type("One", (), {"look": lambda self, *asking, one=one: [one] if one["thread"] not in (asking[0] if asking else ()) else []})
            self.enterContext(patch.object(getattr(panel_steps, self.NAMES[app][1]), "Working", follower))
            at += 1

    def test_nobody_is_at_work_until_a_test_says_so(self):
        subject = self.service(visible=[name for name, _ in self.NAMES.values()])
        self.assertFalse(subject.follow_work())
        self.assertEqual({app: type(follower) for app, follower in subject._followers.items()}, dict.fromkeys(panel_steps.WORKING, Nobody))

    def test_whoever_is_at_work_is_told_the_last_one_first(self):
        subject = self.service(visible=[name for name, _ in self.NAMES.values()])
        self.at_work(gpt="g", ag="a", claude="c", hermes="scout/h", muse="main", grok="bot")
        self.assertTrue(subject.follow_work())
        self.assertEqual([one["app"] for one in subject.snapshot()["working"]], ["grok", "muse", "hermes", "claude", "ag", "gpt"])

    def test_an_app_that_is_not_connected_is_not_looked_at(self):
        subject = self.service(visible=["GPT"])
        self.at_work(gpt="g")
        for name in ("claude_steps", "antigravity_steps", "hermes_steps", "muse_steps", "grok_steps"):
            self.enterContext(patch.multiple(getattr(panel_steps, name), Working=lambda: self.fail("looked"), behind=lambda key: self.fail("read")))
        subject.follow_work()
        self.assertEqual([one["app"] for one in subject.working()], ["gpt"])
        for key in ("a:x:1", "c:x:y", "h:x:1", "m:x"):
            self.assertIsNone(subject.steps(key))

    def test_one_app_that_cannot_be_looked_at_does_not_silence_the_others(self):
        subject = self.service(visible=["GPT", "Hermes"])
        self.at_work(hermes="h")
        broken = type("Broken", (), {"look": lambda self, *_: 1 / 0})
        with patch.object(panel_steps.gpt_steps, "Working", broken), self.assertLogs(level="WARNING"):
            subject.follow_work()
        self.assertEqual([one["app"] for one in subject.working()], ["hermes"])

    def test_a_record_that_its_app_holds_for_a_moment_leaves_what_was_known(self):
        subject = self.service(visible=["GPT"])
        self.at_work(gpt="g", at=time.time())
        subject.follow_work()
        busy = sqlite3.OperationalError("database is locked")
        busy.sqlite_errorcode = sqlite3.SQLITE_BUSY
        with patch.object(subject._followers[0], "look", side_effect=busy, create=True):
            self.assertFalse(subject.follow_work())
            self.assertEqual([one["app"] for one in subject.working()], ["gpt"])
            with patch.object(panel_steps.time, "time", return_value=time.time() + panel_steps.LONG + 60):
                self.assertFalse(subject.follow_work(), "GPT may have been quiet for longer than the others")
            with patch.object(panel_steps.time, "time", return_value=time.time() + panel_steps.gpt_steps.PAUSE + 1):
                self.assertTrue(subject.follow_work(), "but not for good")
        with patch.object(subject._followers[0], "look", side_effect=OSError("gone"), create=True), self.assertLogs(level="WARNING"):
            subject.follow_work()
        self.assertEqual(subject.working(), [])

    def test_a_look_that_ends_while_the_page_asks_takes_nothing_away_from_under_it(self):
        subject = self.service(visible=["GPT"])
        self.at_work(gpt="g")
        subject.follow_work()
        chosen = subject._connected

        def meanwhile(apps):
            subject._at_work = {}
            return chosen(apps)
        with patch.object(subject, "_connected", meanwhile):
            self.assertEqual([one["app"] for one in subject.working()], ["gpt"])

    def test_the_steps_of_a_reply_are_asked_of_its_own_app(self):
        subject = self.service(visible=[name for name, _ in self.NAMES.values()])
        for module in ("gpt_steps", "antigravity_steps", "claude_steps", "hermes_steps", "muse_steps", "grok_steps"):
            self.enterContext(patch.object(getattr(panel_steps, module), "behind", side_effect=lambda key, module=module: module))
        self.assertEqual([subject.steps(key) for key in ("g:1", "a:x:1", "c:x:y", "h:x:1", "m:1", "x:1:2", "q:1:2", "d:1")],
                         ["gpt_steps", "antigravity_steps", "claude_steps", "hermes_steps", "muse_steps", "grok_steps", None, None])

    def test_one_of_hermes_s_agents_at_work_is_told_with_its_name(self):
        subject = self.service(visible=["Hermes"])
        self.at_work(hermes="scout/h")
        subject.follow_work()
        self.assertEqual(subject.working()[0]["agent"], {"name": "scout", "face": "scout"})

    def test_a_gpt_that_waits_for_a_choice_has_its_question_and_no_line_beside_it(self):
        subject = self.service(visible=["GPT"])
        self.at_work(gpt="turn-1")
        questions = type("Questions", (), {"waiting": lambda self: {"turn-1"}, "tools": lambda self: {}})()
        self.assertFalse(subject.follow_work(questions))
        self.assertEqual(subject.working(), [])

    def test_the_conversation_of_each_can_be_opened(self):
        subject = self.service(visible=["GPT", "Hermes", "Muse"])
        self.at_work(gpt="g", hermes="scout/h", muse="main")
        subject.follow_work()
        self.assertEqual([(note.app, note.target) for note in map(subject._note_at_work, ("live:g", "live:scout/h", "live:main"))], [(0, "g"), (3, "scout/h"), (service.MUSE, "main")])


if __name__ == "__main__":
    unittest.main()
