"""The move out of the AgentInbox folder where our own history has begun already, because the old one could not be copied at
first: what becomes of the two. Made-up records in throwaway folders."""
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service
from feeds import Missed, Note, Read
from test_moving import AG, CLAUDE, GPT, GROK, HERMES, HISTORY, NOTE, Moving, as_kept_by_100


class Joined(Moving):
    """The old history is added to ours, and neither loses anything over it."""

    def test_the_old_history_is_there_from_the_next_start_on_and_so_is_all_that_came_meanwhile(self):
        live = self.failing_start()
        with closing(live.store().c) as c, c:
            c.executemany("insert into notes values(?,?,?,?,?,?,?)", [(CLAUDE, "new", "talk", "title", "came meanwhile", 9000, 1), (CLAUDE, "2:1", "talk", "title", "ours", 201, 0)])
            c.executemany("insert into parts values(?,?,?)", [(HERMES, "", 4000), (HERMES, "scout", 5000), (HERMES, "muse", 6000)])
        self.assertEqual(live.prefs()["volume"], 12, "the settings are there from the first start on")
        self.start()
        self.assertEqual(self.held()["parts"], [(HERMES, "", 4000), (HERMES, "muse", 6000), (HERMES, "scout", 70)], "each agent is read from where it was first missed")
        told = {key: (body, unread) for _, key, _, _, body, _, unread in self.held()["notes"]}
        self.assertEqual(len(told), 21)
        self.assertEqual(told["new"], ("came meanwhile", 1))
        self.assertEqual(told["2:1"], ("ours", 0), "what our own history says of a reply stands")
        self.assertEqual(told["2:3"][1], 1)

    def test_the_next_look_starts_where_the_first_of_the_two_panels_stopped(self):
        live = self.failing_start()
        with closing(live.store().c) as c, c:
            c.executemany("insert into sync values(?,?,?)", [(CLAUDE, 900, live.started), (GPT, 5000, live.started), (HERMES, 5000, 4000)])
        with patch.object(time, "time", lambda: 6000):
            self.start()
        self.assertEqual(self.held()["sync"], [(GPT, 1000, 50), (AG, 1000, 50), (CLAUDE, 900, 50), (HERMES, 5000, 4000), (GROK, 1000, 50)])

    def test_replies_ours_has_dropped_since_do_not_come_again(self):
        live, days = self.failing_start(), 86400
        with closing(live.store().c) as c, c:
            c.execute("insert into sync values(?,?,?)", (CLAUDE, live.started + 40 * days, live.started))
        with patch.object(time, "time", lambda: live.started + 41 * days):
            self.start()
        self.assertEqual(dict((app, last) for app, last, _ in self.held()["sync"])[CLAUDE], live.started + 11 * days + 120, "read again from 30 days ago, not from before")

    def test_a_note_that_could_not_be_taken_away_does_not_bring_the_old_history_twice(self):
        live = self.start()
        live.read("2:1")
        with closing(live.store().c) as c, c:
            c.execute("delete from notes where k='0:0'")
            # Claude was disconnected and connected again since.
            c.execute("insert or replace into sync values(?,?,?)", (CLAUDE, live.started + 9, live.started + 5))
        held = self.held()
        (self.new / NOTE).write_text(json.dumps({"starts": [live.started], "left": [HISTORY]}), "utf8")
        self.start()
        self.assertEqual(self.held(), held)
        self.assertFalse((self.new / NOTE).exists())

    def test_what_was_read_in_ours_stays_read_where_the_old_panel_ran_on_beside_it(self):
        live = self.failing_start()
        later = live.started + 10
        for folder, unread in ((self.old, 1), (self.new, 0)):
            with closing(sqlite3.connect(folder / HISTORY) if folder == self.old else live.store().c) as c, c:
                c.execute("insert into notes values(?,?,?,?,?,?,?)", (CLAUDE, "both", "talk", "title", "taken in by both", later, unread))
        with closing(live.store().c) as c, c:
            c.execute("insert into sync values(?,?,?)", (CLAUDE, later + 9, later + 5))
        self.start()
        self.assertEqual((self.unread()["both"], self.unread()["2:1"]), (0, 1))

    def test_a_reply_the_old_panel_took_in_after_our_first_start_was_over_is_as_the_old_one_has_it(self):
        # Our first start ended before it looked at anything, so our history began with the second. Until then the old panel ran.
        first, second = self.failing_start(), self.failing_start()
        between = (first.started + second.started) / 2
        for path, unread in ((self.old, 1), (self.new, 0)):
            with closing(sqlite3.connect(path / HISTORY)) as c, c:
                if path == self.new:
                    c.execute("create table notes (app integer,k text primary key,target text,title text,body text,at real,unread integer)")
                c.execute("insert into notes values(?,?,?,?,?,?,?)", (CLAUDE, "between", "talk", "title", "said between the two", between, unread))
        with closing(second.store().c) as c, c:
            c.execute("update notes set app=?", (CLAUDE,))
            c.execute("insert into sync values(?,?,?)", (CLAUDE, second.started + 9, second.started))
        self.start()
        self.assertEqual(self.unread()["between"], 1)

    def test_an_empty_note_put_there_by_hand_brings_the_history_that_an_earlier_version_did_not(self):
        # 2.0.0 kept no note. Where its copy failed, only the settings came along, and our own history began.
        self.new.mkdir()
        (self.new / "panel.json").write_text('{"volume": 44}', "utf8")
        with closing(service.feeds.Store(self.new / HISTORY).c) as c, c:
            c.execute("insert into notes values(?,?,?,?,?,?,?)", (CLAUDE, "2:3", "talk", "title", "ours", 203, 0))
            c.execute("insert into sync values(?,?,?)", (CLAUDE, 9000, 8000))
        self.start()
        self.assertEqual(self.unread(), {"2:3": 0}, "without a note the folder is left alone")
        (self.new / NOTE).touch()
        self.start()
        self.assertEqual(len(self.unread()), 20)
        self.assertEqual((self.unread()["2:3"], self.unread()["2:1"]), (1, 1), "the old history knows which are unread")
        self.assertIn((CLAUDE, 9000, 8000), self.held()["sync"], "Claude is not read again from long ago")
        self.assertEqual(self.start().prefs()["volume"], 44)
        self.assertFalse((self.new / NOTE).exists())


class AsIf(Moving):
    """One made-up day, lived twice: in the end the history is the same, whether or not the copy failed at first."""

    # When each app said something, in minutes. The old panel is there from 0 to 100; ours starts at 130, at 160 and at 200.
    SAID = {GPT: (-30, -20, -10, 5, 30, 60, 90, 151), CLAUDE: (-5, 10, 50, 70, 95, 99, 110, 115, 120, 125, 128, 139, 150, 170, 199),
            HERMES: (-3, 20, 45, 112, 135, 155, 180), GROK: (2, 6, 20, 30, 40, 50, 60, 148, 190), AG: (3, 7, 80, 145)}
    # Until this minute there are no records of Antigravity, though it is connected from the beginning.
    AG_COMES = 120
    # Hermes's other agent. From 40 to 157 its record cannot be read.
    SCOUT = (-9, 15, 42, 48, 105, 140, 165)
    BEGAN = 1_900_000_000

    def at(self, minute):
        return self.BEGAN + 60 * minute

    def readers(self):
        def said(app, minutes, since, name=""):
            return [Note(app, f"{app}:{name}{minute}", f"talk-{app}", "title", f"said at {minute}", self.at(minute))
                    for minute in minutes if since <= self.at(minute) <= self.now]

        def antigravity(since):
            if self.now < self.at(self.AG_COMES):
                raise FileNotFoundError
            return said(AG, self.SAID[AG], since)

        def hermes(since, held):
            yield from said(HERMES, self.SAID[HERMES], since)
            yield Read("")
            begin = min(since, held.get("scout") or since)
            if self.at(40) <= self.now < self.at(157):
                yield Missed("scout", begin)
            else:
                yield from said(HERMES, self.SCOUT, begin, "scout-")
                yield Read("scout")
        hermes.parts = True
        return tuple({AG: antigravity, HERMES: hermes}.get(app) or (lambda since, app=app: said(app, self.SAID[app], since)) for app in range(5))

    def look(self, live, *minutes):
        store = live.store()
        with closing(store.c):
            for minute in minutes:
                self.now = self.at(minute)
                live.scan(store, self.readers(), None, None)

    def day(self, failures, idle=False):
        """What our history holds at the end of the day, where the old one could not be copied at the first `failures` starts.
        An `idle` first start is over before any app was looked at."""
        for folder in (self.old, self.new):
            shutil.rmtree(folder, ignore_errors=True)
        self.now = self.at(0)
        before = self.service(self.old)
        before.save({"sync": False, "hidden": dict.fromkeys(service.IDS, False)})
        with self.assertLogs(level="WARNING"):
            self.look(before, 0, 10)
        before.save({"hidden": {"grok": True}})
        self.look(before, 41, 80, 100)
        before.read("2:70")
        before.read("0:60")
        as_kept_by_100(self.old / HISTORY)

        def start(number, minute):
            self.now = self.at(minute)
            return self.failing_start() if number <= failures else self.start()
        first = start(1, 130)
        if idle:
            first = start(2, 133)
        self.look(first, 134, 140)
        first.read("2:139")
        # Seeing none of its old replies, the user may well disconnect an app and connect it again.
        first.save({"hidden": {"gpt": True}})
        self.look(first, 141)
        first.save({"hidden": {"gpt": False, "grok": False}})
        self.look(first, 146, 152)
        first.save({"hidden": {"ag": True}})
        self.look(first, 153)
        second = start(2, 160)
        self.look(second, 160, 171)
        second.read("3:155")
        third = start(3, 200)
        self.look(third, 200, 201)
        return self.held()

    def test_the_history_ends_the_same_whether_or_not_the_copy_failed_at_first(self):
        with patch.object(time, "time", lambda: self.now):
            wanted = self.day(0)
            unread = {key: unread for _, key, *_, unread in wanted["notes"]}
            # What the day is made to try, seen where nothing failed.
            self.assertEqual([unread[key] for key in ("2:110", "2:115", "2:128", "3:112")], [1] * 4, "said while no panel was there")
            self.assertEqual([unread[key] for key in ("4:40", "4:50", "4:60")], [0] * 3, "said while Grok was not connected")
            self.assertEqual([unread[key] for key in ("1:3", "1:7", "1:80", "1:145")], [0, 0, 0, 1], "Antigravity's records came with our first start")
            self.assertEqual([unread[key] for key in ("0:60", "0:90")], [0, 1], "read in the old panel, and not")
            self.assertEqual(unread["3:scout-42"], 1, "said while the agent's record could not be read")
            for failures in (1, 2):
                with self.subTest(failures=failures):
                    self.assertEqual(self.day(failures), wanted)
            with self.subTest("the first start was over before its first look"):
                self.assertEqual(self.day(2, idle=True), self.day(0, idle=True))


if __name__ == "__main__":
    unittest.main()
