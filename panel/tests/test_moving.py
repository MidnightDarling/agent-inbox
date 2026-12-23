"""The move out of the AgentInbox folder: a history left half written, one that cannot be copied, and what comes in until it
can be. Made-up records in throwaway folders; after every start the old folder is as it was."""
from contextlib import closing, contextmanager
import errno
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

PANEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PANEL))
import service
import panel_first
import panel_lock
from test_service import Quiet, no_history

HISTORY, NOTE = "inbox.sqlite", "carry-over.json"
GPT, AG, CLAUDE, HERMES, GROK = range(5)
NAMES = service.feeds.NAMES
# What the old folder holds beside its history, each with what is in it.
FILES = {"panel.json": json.dumps({"visible": [NAMES[CLAUDE], NAMES[HERMES]], "volume": 12, "sync_reads": False}), "settings.json": '{"volume": 70}',
         "wake-last.txt": "continued", "wake-seen.json": '["abc"]', "first-run-seen.txt": "seen\n", "claude-usage.json": "{}"}


def as_kept_by_100(path):
    """Give a history of today the shape it had in 1.0.0: seven apps, with ZCode and Kimi at 3 and 4, and no mark of its version."""
    with closing(sqlite3.connect(path)) as c, c:
        for table in ("notes", "sync", "parts"):
            c.execute(f"update {table} set app=app+2 where app in (3,4)")
        c.executemany("insert into notes values(?,?,?,?,?,?,?)", [(3, "z:1", "t", "ZCode", "not brought along", 10, 1), (4, "k:1", "t", "Kimi", "not brought along", 10, 1)])
        c.execute("pragma user_version=0")


def without_waiting(connect):
    """`connect` for databases that do not wait for the disk after each write. Nothing here is about a power cut."""
    def then(*given, **named):
        made = connect(*given, **named)
        try:
            sqlite3.Connection.execute(made, "pragma synchronous=off")
        except sqlite3.DatabaseError:
            pass  # It is no database. Whoever asked for it finds out.
        return made
    return then


def cut_short(path):
    """Leave the history as a program leaves it that is ended by force while it writes: half written, with what puts it right beside it."""
    whole, beside = path.read_bytes(), path.with_name(HISTORY + "-journal")
    with closing(sqlite3.connect(path, isolation_level=None)) as writer:
        # With so little room in memory the write reaches the file long before it is done.
        writer.execute("pragma cache_size=2")
        writer.execute("begin immediate")
        writer.execute("update notes set body='half written',unread=0")
        writer.execute("insert into notes select app,k||' half',target,title,body,at,1 from notes")
        left = path.read_bytes(), beside.read_bytes()
        writer.execute("rollback")
    assert left[0] != whole, "the history itself was not reached"
    path.write_bytes(left[0])
    beside.write_bytes(left[1])


class Moving(unittest.TestCase):
    """An AgentInbox folder as 1.0.0 leaves it, and no Howlbox folder yet."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.old, self.new = self.root / "AgentInbox", self.root / "Howlbox"
        self.enterContext(patch.object(service.system, "data_dir", return_value=self.new))
        self.enterContext(patch.object(service.alerts, "Player", Quiet))
        self.enterContext(patch.object(sqlite3, "connect", without_waiting(sqlite3.connect)))
        self.leave()

    def leave(self, replies=4):
        """The old folder as it is before any start, with so many `replies` of each app, and none of ours."""
        for folder in (self.old, self.new):
            shutil.rmtree(folder, ignore_errors=True)
        made = self.root / f"with-{replies}"
        if not made.exists():
            self.make(made, replies)
        shutil.copytree(made, self.old)

    def make(self, folder, replies):
        folder.mkdir()
        for name, text in FILES.items():
            (folder / name).write_text(text, "utf8")
        with closing(service.feeds.Store(folder / HISTORY).c) as c, c:
            c.executemany("insert into notes values(?,?,?,?,?,?,?)", [(at, f"{at}:{n}", "talk", "title", f"reply {n} " * 20, 100 * at + n, n % 2) for at in range(5) for n in range(replies)])
            c.executemany("insert into sync values(?,?,?)", [(at, 1000, 50) for at in range(5)])
            c.executemany("insert into parts values(?,?,?)", [(HERMES, "", None), (HERMES, "scout", 70)])
        as_kept_by_100(folder / HISTORY)

    def service(self, folder=None):
        return service.Service(folder, figures={}, roster=list, asking={}, tools={}, faces=lambda names: {})

    def start(self):
        """Start the panel on its own folder. Whatever comes of it, the old one is as it was, to the byte and with no file more."""
        def seen():
            return {path.name: (path.read_bytes(), path.stat().st_mtime_ns) for path in self.old.iterdir()}
        before = seen()
        try:
            return self.service()
        finally:
            self.assertEqual(seen(), before)

    def failing_start(self):
        """A start at which nothing can be made of the old history. Afterwards it is there again as it was."""
        with no_history(self.old / HISTORY), self.assertLogs(level="WARNING") as said:
            live = self.start()
        self.assertEqual(len([line for line in said.output if HISTORY in line]), 1, said.output)
        return live

    @contextmanager
    def no_room(self):
        """For as long as this lasts there is no room on the disk: no file can be put in its place, and none be copied."""
        full = Mock(side_effect=OSError(errno.ENOSPC, "No space left on device"))
        with patch.object(os, "replace", full), patch.object(shutil, "copyfile", full), self.assertLogs(level="WARNING") as said:
            yield said

    @contextmanager
    def no_settings(self):
        """For as long as this lasts the old settings cannot be put in their place, and that is written down."""
        replace = os.replace

        def refused(source, target):
            if Path(target).name == "panel.json":
                raise PermissionError("not now")
            return replace(source, target)
        with patch.object(os, "replace", refused), self.assertLogs(level="WARNING"):
            yield

    def held(self, folder=None):
        """All that the panel finds in the history in our folder."""
        with closing(service.feeds.Store((folder or self.new) / HISTORY).c) as c:
            self.assertEqual(c.execute("pragma quick_check").fetchall(), [("ok",)])
            return {table: sorted(c.execute(f"select * from {table}"), key=repr) for table in ("notes", "sync", "parts")}

    def moved(self):
        """All that is in our folder: what each file says, and of the history what it holds."""
        return {path.name: self.held() if path.name == HISTORY else path.read_text("utf8") for path in self.new.iterdir() if path.name != panel_lock.LOCK}

    def assert_moved(self):
        """Everything is there, as the old folder has it, and nothing else."""
        found = self.moved()
        self.assertEqual({name: text for name, text in found.items() if name != HISTORY}, FILES)
        self.assertEqual(found[HISTORY], self.whole())

    def whole(self):
        """What the old history holds of the five apps there are today."""
        copy = self.root / "copy"
        copy.mkdir(exist_ok=True)
        for path in self.old.glob(HISTORY + "*"):
            shutil.copyfile(path, copy / path.name)
        held = self.held(copy)
        shutil.rmtree(copy)
        return held

    def unread(self):
        return {key: unread for _, key, *_, unread in self.held()["notes"]}


class FirstStart(Moving):
    def test_everything_is_there_and_nothing_is_left_lying_about(self):
        with self.assertNoLogs(level="WARNING"):
            self.start()
        self.assert_moved()
        self.assertEqual(len(self.held()["notes"]), 20)

    def test_a_history_whose_last_write_was_cut_short_is_carried_over_as_it_was_before_that_write(self):
        self.leave(replies=80)
        whole = self.whole()
        cut_short(self.old / HISTORY)
        with self.assertNoLogs(level="WARNING"):
            self.start()
        self.assertEqual(self.held(), whole)
        self.assertEqual(len(whole["notes"]), 400)

    def test_a_history_that_another_program_holds_is_carried_over_without_waiting_for_it(self):
        whole, started = self.whole(), threading.Event()
        with closing(sqlite3.connect(self.old / HISTORY, isolation_level=None)) as other, self.assertNoLogs(level="WARNING"):
            other.execute("begin exclusive")
            start = threading.Thread(target=lambda: (self.service(), started.set()), daemon=True)
            start.start()
            in_time = started.wait(10)
            other.execute("rollback")
            start.join(10)
        self.assertTrue(in_time, "the start waited for the other program")
        self.assertEqual(self.held(), whole)

    def test_what_the_old_folder_does_not_have_is_not_missed(self):
        for name in (HISTORY, "settings.json", "wake-seen.json", "claude-usage.json"):
            (self.old / name).unlink()
        with self.assertNoLogs(level="WARNING"):
            self.start()
        self.assertEqual({path.name for path in self.new.iterdir()}, {"panel.json", "wake-last.txt", "first-run-seen.txt", panel_lock.LOCK})

    def test_a_folder_beside_which_there_is_no_old_one_stays_empty(self):
        shutil.rmtree(self.old)
        self.service()
        self.assertEqual(list(self.new.iterdir()), [])

    def test_a_file_that_holds_nothing_is_no_history_and_no_settings(self):
        # So a disk leaves them on which there was no room for a single byte.
        self.new.mkdir()
        (self.new / HISTORY).touch()
        self.start()
        self.assert_moved()


class TriedAgain(Moving):
    """A copy that failed: the panel runs without it, takes in what is said meanwhile, and the next start tries again."""

    def test_it_is_tried_at_every_start_until_it_works_and_never_after(self):
        for _ in range(3):
            self.failing_start()
        self.start()
        self.assert_moved()
        with closing(sqlite3.connect(self.old / HISTORY)) as c, c:
            c.execute("insert into notes values(2,'2:later','talk','title','the old panel is used again',9999,1)")
        (self.new / "wake-last.txt").unlink()
        self.start()
        self.assertNotIn("2:later", self.unread())
        self.assertFalse((self.new / "wake-last.txt").exists())

    def test_what_is_missing_is_noted_by_its_name_and_the_note_goes_with_it(self):
        live = self.failing_start()
        self.assertEqual(json.loads((self.new / NOTE).read_text("utf8")), {"starts": [live.started], "left": [HISTORY]})
        again = self.failing_start()
        self.assertEqual(json.loads((self.new / NOTE).read_text("utf8")), {"starts": [live.started, again.started], "left": [HISTORY]})
        self.start()
        self.assertFalse((self.new / NOTE).exists())

    def test_a_second_start_that_cannot_be_noted_holds_its_history_back_as_well(self):
        # Its own history would begin at a moment the note does not know, and count as that of apps connected later.
        self.failing_start()
        with self.no_room():
            live = self.start()
            with self.assertRaises(OSError):
                live.store()
        with no_history(self.old / HISTORY), self.assertLogs(level="WARNING"):
            live.store().c.close()
        self.assertIn(live.started, json.loads((self.new / NOTE).read_text("utf8"))["starts"])

    def test_a_note_that_cannot_be_read_just_then_is_left_as_it_is(self):
        self.failing_start()
        noted, read = (self.new / NOTE).read_bytes(), Path.read_bytes

        def held(path):
            if path.name == NOTE:
                raise PermissionError("another program has it")
            return read(path)
        with patch.object(Path, "read_bytes", held), self.assertLogs(level="WARNING"):
            live = self.start()
            with self.assertRaises(OSError):
                live.store()
        self.assertEqual((self.new / NOTE).read_bytes(), noted)
        self.start()
        self.assert_moved()

    def test_while_not_even_a_note_fits_nothing_of_our_own_begins_and_with_room_again_everything_comes(self):
        for only in (None, "settings.json"):
            with self.subTest(only=only):
                self.leave()
                if only:
                    (self.old / "panel.json").unlink()
                with self.no_room() as said:
                    live = self.start()
                    for begin in (live.store, live.snapshot, lambda: live.save({"language": "de"})):
                        with self.assertRaises(OSError):
                            begin()
                self.assertEqual(len(said.output), 1, "it is said once, however often it is tried")
                self.assertEqual([path.name for path in self.new.iterdir()], [panel_lock.LOCK], "nothing the next start could take for a history")
                # Room again, with the panel still open: whatever is done next brings everything, also right after the first run was left.
                panel_first.mark(self.new)
                self.assertEqual(live.save({"language": "de"})["volume"], 70 if only else 12, "the user's change is made to the old settings")
                self.assertEqual(len(self.unread()), 20)
                self.assertEqual(self.service().prefs()["language"], "de")

    def test_where_the_note_cannot_be_put_there_nothing_else_is(self):
        # Were the settings there and the history not, with no word of that, the next start would leave it at that.
        replace = os.replace

        def refused(source, target):
            if Path(target).name == NOTE:
                raise PermissionError("not now")
            return replace(source, target)
        with patch.object(os, "replace", refused), self.assertLogs(level="WARNING"):
            self.start()
        self.assertEqual([path.name for path in self.new.iterdir()], [panel_lock.LOCK])
        self.start()
        self.assert_moved()

    def test_a_disk_that_stays_full_until_the_panel_is_closed_costs_nothing_either(self):
        with self.no_room():
            self.start()
        # That the first run was seen is no history and no setting.
        panel_first.mark(self.new)
        self.start()
        self.assert_moved()

    def test_a_history_there_is_no_room_for_does_not_take_the_room_the_settings_need(self):
        copy, replace, taken = shutil.copyfile, os.replace, []

        def full(source, target, **more):
            self.assertTrue((self.new / "panel.json").exists(), "the small ones come first")
            copy(source, target, **more)
            raise OSError(errno.ENOSPC, "No space left on device")

        def put(source, target):
            taken.append(sum(path.stat().st_size for path in self.new.rglob("*") if path.is_file()))
            return replace(source, target)
        with patch.object(shutil, "copyfile", full), patch.object(os, "replace", put), self.assertLogs(level="WARNING") as said:
            live = self.start()
        self.assertEqual((live.prefs()["volume"], len(said.output)), (12, 1))
        self.assertLess(max(taken), (self.old / HISTORY).stat().st_size, "half a copy lay about while a file was put in its place")
        self.start()
        self.assert_moved()

    def test_settings_the_user_made_meanwhile_are_not_written_over(self):
        with self.no_settings():
            live = self.start()
        live.save({"volume": 33, "hidden": {"gpt": False}})
        again = self.start().prefs()
        self.assertEqual((again["volume"], again["visible"]), (33, [NAMES[GPT]]))
        self.assertEqual(self.held(), self.whole())

    def test_settings_that_could_not_be_copied_are_there_from_the_next_start_on(self):
        with self.no_settings():
            self.start()
        self.start()
        self.assert_moved()

    def test_settings_of_agent_inbox_do_not_come_along_without_the_newer_ones_of_howlbox(self):
        # Alone they would have the panel read apps that the user has disconnected since.
        (self.old / "settings.json").write_text(json.dumps({"visible": NAMES}), "utf8")
        with self.no_settings():
            live = self.start()
        self.assertEqual(live.prefs(), {})
        self.assertFalse((self.new / "settings.json").exists())
        self.assertEqual(self.start().prefs()["visible"], [NAMES[CLAUDE], NAMES[HERMES]])
        self.assertTrue((self.new / "settings.json").exists())

    def test_settings_that_hold_nothing_are_not_in_the_way_of_the_old_ones(self):
        self.new.mkdir()
        (self.new / "panel.json").touch()
        self.start()
        self.assert_moved()

    def test_a_note_that_cannot_be_taken_away_just_then_goes_before_our_own_history_does(self):
        # Left there, it would have the next start add the old history once more, and make unread what was read since.
        unlink = Path.unlink

        def held(path, *given, **named):
            if path.name == NOTE:
                raise PermissionError("another program has it")
            return unlink(path, *given, **named)
        with patch.object(Path, "unlink", held), self.assertLogs(level="WARNING"):
            live = self.start()
            with self.assertRaises(OSError):
                live.store()
        self.assertTrue((self.new / NOTE).exists())
        live.store().c.close()
        self.assert_moved()

    def test_with_the_old_folder_gone_the_panel_starts_without_a_word_and_no_copy_of_it_stays(self):
        self.failing_start()
        left = self.new / "carry-over" / "copies"
        left.mkdir(parents=True)
        shutil.copyfile(self.old / HISTORY, left / HISTORY)
        away = self.old.rename(self.root / "away")
        with self.assertNoLogs(level="WARNING"):
            self.service()
        self.assertFalse((self.new / "carry-over").exists())
        # It was gone only for a while, and what is missing is still noted.
        away.rename(self.old)
        self.start()
        self.assert_moved()


if __name__ == "__main__":
    unittest.main()
