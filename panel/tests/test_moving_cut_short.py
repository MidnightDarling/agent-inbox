"""The move out of the AgentInbox folder when the program ends in the middle of it, and when two panels do it at once. Made-up
records in throwaway folders."""
from contextlib import ExitStack, closing, contextmanager
import builtins
import io
from itertools import count
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import textwrap
import threading
import unittest
from unittest.mock import patch

PANEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PANEL))
import panel_lock
import panel_moving
from test_moving import HISTORY, NOTE, Moving, cut_short
from test_service import no_history


class Ended(BaseException):
    """The program ends here."""


@contextmanager
def ending(last):
    """The program ends right after its step number `last`: nothing it still tries is done, tidying up included. A step is
    whatever opens or changes a file, and each statement to a database. Hands over the steps that were taken."""
    taken, opened, connect, open_file = [], [], sqlite3.connect, open

    def step(name):
        if len(taken) >= last:
            raise Ended
        taken.append(name)

    def stepping(name, act):
        def then(*given, **named):
            step(name)
            return act(*given, **named)
        return then

    class Counted(sqlite3.Connection):
        def execute(self, words, *given):
            step(words)
            return super().execute(words, *given)

    def connecting(*given, **named):
        step("connect")
        opened.append(connect(*given, factory=Counted, **named))
        return opened[-1]

    with ExitStack() as stack:
        for name in ("replace", "unlink", "mkdir", "rmdir", "open", "link"):
            stack.enter_context(patch.object(os, name, stepping(name, getattr(os, name))))
        for module in (builtins, io):
            stack.enter_context(patch.object(module, "open", stepping("open a file", open_file)))
        stack.enter_context(patch.object(sqlite3, "connect", connecting))
        yield taken
    # What a program had open the system closes when it ends.
    for one in opened:
        one.close()


# A panel of its own, in a process of its own, that is killed right after it has sent the first half of what it adds to its history.
KILLED = textwrap.dedent("""
    import os, sqlite3, sys
    from pathlib import Path
    sys.path.insert(0, sys.argv[1])
    import service
    service.system.data_dir = lambda: Path(sys.argv[2])
    connect = sqlite3.connect
    class Killed(sqlite3.Connection):
        def execute(self, words, *given):
            found = super().execute(words, *given)
            if words.startswith("begin immediate") and self.execute("pragma database_list").fetchall()[-1][1] == "old":
                super().execute("pragma main.cache_size=2")
            if words.lstrip().startswith("insert or ignore into notes"):
                os._exit(9)
            return found
    sqlite3.connect = lambda *given, **named: connect(*given, factory=Killed, **named)
    service.Service(figures={}, asking={})
""")


class CutShort(Moving):
    def test_a_start_that_ends_at_any_moment_is_made_good_by_the_next(self):
        for last in count():
            self.leave()
            with ending(last) as taken:
                try:
                    self.service()
                    break
                except Ended:
                    pass
            with self.subTest(after=taken[-1:], step=last), self.assertNoLogs(level="WARNING"):
                self.start()
                self.assert_moved()
        self.assertGreater(last, 40, "so many moments there were")
        self.assert_moved()

    def test_a_next_start_that_ends_at_any_moment_loses_nothing_that_came_meanwhile(self):
        for last in count():
            self.leave()
            live = self.failing_start()
            with closing(live.store().c) as c, c:
                c.execute("insert into notes values(2,'new','talk','title','came meanwhile',9000,1)")
            with ending(last) as taken:
                try:
                    self.service()
                    break
                except Ended:
                    pass
            with self.subTest(after=taken[-1:], step=last):
                self.start()
                self.assertEqual(len(self.unread()), 21)
                self.assertEqual((self.unread()["new"], self.unread()["2:3"]), (1, 1))
        self.assertGreater(last, 20, "so many moments there were")

    def test_copies_left_by_a_start_that_was_cut_short_do_not_spoil_the_next(self):
        self.leave(replies=80)
        aside = self.new / "carry-over"
        aside.mkdir(parents=True)
        shutil.copyfile(self.old / HISTORY, aside / HISTORY)
        cut_short(aside / HISTORY)
        # The old panel was used once more after that.
        with closing(sqlite3.connect(self.old / HISTORY)) as c, c:
            c.execute("update notes set body='said later'")
        self.start()
        self.assert_moved()

    def test_a_start_killed_while_it_writes_the_history_is_made_good_by_the_next(self):
        self.leave(replies=80)
        killed = subprocess.run([sys.executable, "-B", "-c", KILLED, str(PANEL), str(self.new)], capture_output=True, text=True, timeout=60)
        self.assertEqual((killed.returncode, killed.stderr), (9, ""))
        self.assertGreater((self.new / (HISTORY + "-journal")).stat().st_size, 0, "it was killed in the middle of the write")
        self.start()
        self.assert_moved()


class AtOnce(Moving):
    def test_two_panels_that_start_at_the_same_moment_move_in_once(self):
        # A busy machine may keep one of them waiting; what is tried here is what comes of it, not how long it takes.
        with patch.object(panel_lock, "LIMIT", 60):
            for _ in range(10):
                self.leave()
                go, failed = threading.Barrier(2), []

                def start():
                    go.wait()
                    try:
                        self.service()
                    except Exception as error:
                        failed.append(error)
                both = [threading.Thread(target=start) for _ in range(2)]
                with self.assertNoLogs(level="WARNING"):
                    for one in both:
                        one.start()
                    for one in both:
                        one.join(60)
                self.assertEqual(failed, [])
                self.assert_moved()

    def test_a_second_panel_waits_with_its_own_history_until_the_first_has_moved_in(self):
        reached, go, copy = threading.Event(), threading.Event(), shutil.copyfile

        def held(source, target, **more):
            reached.set()
            go.wait(30)
            return copy(source, target, **more)
        with patch.object(shutil, "copyfile", held), patch.object(panel_lock, "LIMIT", .05):
            first = threading.Thread(target=self.service, daemon=True)
            first.start()
            self.assertTrue(reached.wait(10))
            with self.assertLogs(level="WARNING"):
                second = self.service()
            for begin in (second.store, lambda: second.save({"volume": 33})):
                with self.assertRaises(panel_lock.Busy):
                    begin()
            go.set()
            first.join(30)
        second.store().c.close()
        self.assertEqual(second.prefs()["volume"], 12)
        self.assert_moved()

    def test_a_setting_saved_while_the_old_ones_come_late_is_made_to_them(self):
        # The move could not even be noted at the start. While one thread makes it now, the user changes a setting.
        (self.old / "panel.json").unlink()
        with self.no_room():
            live = self.service()
        reached, go, load, kept = threading.Event(), threading.Event(), live.load_again, []

        def held():
            reached.set()
            go.wait(30)
            load()
        with patch.object(live, "load_again", held):
            watch = threading.Thread(target=lambda: live.store().c.close(), daemon=True)
            watch.start()
            self.assertTrue(reached.wait(10))
            save = threading.Thread(target=lambda: kept.append(live.save({"language": "de"})), daemon=True)
            save.start()
            save.join(.2)
            go.set()
            watch.join(30)
            save.join(30)
        self.assertEqual((kept[0]["volume"], kept[0]["language"]), (70, "de"))

    def test_two_panels_that_start_together_and_cannot_copy_are_both_noted(self):
        # The second has looked before the first noted anything, and gets its turn when that one is done.
        alone, first = panel_moving.alone, []

        def after_another(folder):
            if not first:
                first.append(None)
                first[0] = self.service()
            return alone(folder)
        with patch.object(panel_moving, "alone", after_another), no_history(self.old / HISTORY), self.assertLogs(level="WARNING"):
            second = self.service()
        self.assertEqual(json.loads((self.new / NOTE).read_text("utf8")), {"starts": [first[0].started, second.started], "left": [HISTORY]})

    def test_settings_another_panel_keeps_while_the_old_ones_are_put_in_place_are_not_lost(self):
        self.new.mkdir()
        other, replace, kept = self.service(self.new), os.replace, []

        def meanwhile(source, target):
            if Path(target).name == "panel.json" and not kept:
                kept.append(None)
                try:
                    kept[0] = other.save({"volume": 33})["volume"]
                except panel_lock.Busy:
                    kept[0] = "refused"
            return replace(source, target)
        with patch.object(os, "replace", meanwhile), patch.object(panel_lock, "LIMIT", .05):
            live = self.start()
        self.assertEqual(len(kept), 1)
        # Told that it could not be kept, the other panel's page shows the setting as it was. What it was told was kept has to be there.
        self.assertEqual(live.prefs()["volume"], 12 if kept[0] == "refused" else kept[0])


if __name__ == "__main__":
    unittest.main()
