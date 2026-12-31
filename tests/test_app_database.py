"""Another app's database is read and left as it was found. The apps and their databases are made up, in a throwaway folder."""
from contextlib import closing
import hashlib
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("APPDATA", ".")
import antigravity_steps
import app_database
import desktop_feeds
import feeds
import gpt_steps
import hermes_steps
import grok_build
import questions
import receipts
import usage_codex
import usage_ledger
import usage_ledger_hermes
from app_database import db
from desktop_feeds import passing

# An app in a process of its own: it opens the database it is given and does what each line says. It waits for nobody. To be
# killed it ends itself at once: from here, on Windows, only the launcher of a virtual environment might be reached.
APP = """
import os, sqlite3, sys
c = sqlite3.connect(sys.argv[1], isolation_level=None, timeout=0)
for line in sys.stdin:
    if line.strip() == "killed": os._exit(1)
    try: c.execute(line).fetchall()
    except sqlite3.Error as error: print(error, flush=True)
    else: print("done", flush=True)
c.close()
"""
# Replies on many pages, so that a look that has the first of them has most of the file still before it.
MANY = ("with recursive n(i) as (select 1 union all select i+1 from n where i<300) "
        "insert into said select printf('old %0500d', i) from n")


class Case(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.root / "app.db"

    def app(self, mode="wal"):
        """An app of this process with its database open, and one reply in it."""
        c = sqlite3.connect(self.path, isolation_level=None, check_same_thread=False)
        self.addCleanup(c.close)
        c.execute(f"pragma journal_mode={mode}")
        c.execute("create table said(words)")
        c.execute("insert into said values('Done')")
        return c

    def running(self, *lines):
        """What tells an app of another process what to do. It answers "done", or what went wrong."""
        app = subprocess.Popen([sys.executable, "-B", "-c", APP, str(self.path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        for over in (lambda: app.wait(20), app.stdout.close, app.stdin.close):
            self.addCleanup(over)

        def tell(line):
            app.stdin.write(line + "\n")
            app.stdin.flush()
            if line == "killed":
                app.wait(20)
            return app.stdout.readline().strip()
        for line in lines:
            self.assertEqual(tell(line), "done", line)
        return tell

    def opening(self, then=lambda: None):
        """Meanwhile `then` is called as soon as a database has been opened, and a look that waits for an app at all does so for
        twenty seconds. So it shows whether it waits, on however busy a machine."""
        connect = sqlite3.connect

        def connecting(*where, timeout=5, **how):
            c = connect(*where, timeout=timeout and 20, **how)
            then()
            return c
        return patch.object(sqlite3, "connect", connecting)

    def names(self):
        return sorted(path.name for path in self.root.iterdir())

    def folder(self):
        """Everything that lies in the app's folder, each file by a fingerprint of all it holds."""
        return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in self.root.iterdir()}

    def words(self, path=None):
        with db(path or self.path) as c:
            return [words for words, in c.execute("select words from said order by rowid")]

    def refused(self):
        """What a look fails with."""
        with self.assertRaises(sqlite3.OperationalError) as failed:
            self.words()
        return failed.exception


class NotRunning(Case):
    def test_an_app_that_quit_finds_its_folder_as_it_left_it(self):
        self.app().close()
        before = self.folder()
        self.assertEqual(list(before), ["app.db"], "it took its other two files away")
        self.assertEqual(self.words(), ["Done"])
        self.assertEqual(self.folder(), before)

    def killed(self):
        """An app that was ended by force before it folded its last reply into the database."""
        self.running("pragma journal_mode=wal", "create table said(words)", "pragma wal_checkpoint(truncate)",
                     "insert into said values('Done')")("killed")

    def test_what_an_app_said_right_before_it_was_killed_is_read_from_beside_its_database(self):
        self.killed()
        before = self.folder()
        self.assertEqual(sorted(before), ["app.db", "app.db-shm", "app.db-wal"])
        self.assertEqual(self.words(), ["Done"])
        self.assertEqual(self.folder(), before)

    def test_an_app_that_was_killed_as_it_began_its_wal_is_read_at_once(self):
        # Only the head of the file was written. Asked to read that with the database, SQLite tries for ten seconds and gives up.
        self.killed()
        os.truncate(self.root / "app.db-wal", 32)
        before = self.folder()
        self.assertEqual(self.words(), [])
        self.assertEqual(self.folder(), before)

    def test_what_cannot_be_read_without_making_a_file_waits_until_the_app_is_back(self):
        self.killed()
        (self.root / "app.db-shm").unlink()
        before = self.folder()
        self.assertFalse(passing(self.refused()), "this is not over in a moment, and must not hold up the others")
        self.assertEqual(self.folder(), before)
        self.running("select * from said")
        self.assertEqual(self.words(), ["Done"])

    def test_an_empty_wal_is_read_with_its_shm_and_without(self):
        # The first is what Howlbox left there until now.
        self.killed()
        os.truncate(self.root / "app.db-wal", 0)
        for names in (["app.db", "app.db-shm", "app.db-wal"], ["app.db", "app.db-wal"]):
            before = self.folder()
            self.assertEqual(sorted(before), names)
            self.assertEqual(self.words(), [])
            self.assertEqual(self.folder(), before)
            (self.root / "app.db-shm").unlink(missing_ok=True)

    def test_a_database_dated_in_the_future_is_not_waited_for(self):
        # Such a date comes from a clock that was set back since.
        self.app().close()
        ahead = time.time() + 3600
        os.utime(self.path, (ahead, ahead))
        with patch.object(time, "sleep") as pause:
            self.assertEqual(self.words(), ["Done"])
        self.assertLess(max((call.args[0] for call in pause.call_args_list), default=0), 1)

    def test_an_empty_file_is_left_with_all_that_lies_beside_it(self):
        # SQLite takes what lies beside an empty database for remains, and clears it away. On a Mac one byte is empty to it, too.
        for held in (b"", b"S"):
            for beside in (("-journal", "-shm", "-wal"), ("-journal",)):
                with self.subTest(held=held, beside=beside):
                    for path in self.root.iterdir():
                        path.unlink()
                    self.path.write_bytes(held)
                    for ending in beside:
                        (self.root / ("app.db" + ending)).write_bytes(b"left over" * 500)
                    before = self.folder()
                    with self.assertRaises(sqlite3.DatabaseError):
                        self.words()
                    self.assertEqual(self.folder(), before)

    def test_a_database_that_is_not_there_is_not_made(self):
        self.assertFalse(passing(self.refused()))
        self.assertEqual(self.names(), [])


class Running(Case):
    def test_what_waits_beside_the_database_is_read_and_no_file_of_the_app_changes(self):
        tell = self.running("pragma journal_mode=wal", "create table said(words)", "insert into said values('Done')")
        for words in (["Done"], ["Done", "Once more"]):
            before = self.folder()
            self.assertEqual(self.words(), words)
            self.assertEqual(self.folder(), before)
            tell("insert into said values('Once more')")

    def test_an_app_that_writes_and_empties_its_wal_meanwhile_does_not_mix_old_and_new(self):
        # Nothing waits in the -wal, neither before nor after. As long as an app has a file open, Windows does not promise that the
        # time of the file tells of a change, and here it does not.
        tell = self.running("pragma journal_mode=wal", "create table said(words)", MANY, "pragma wal_checkpoint(truncate)")
        then = self.path.stat().st_mtime_ns
        with db(self.path) as c:
            rows = c.execute("select substr(words, 1, 3) from said")
            found = {rows.fetchone()}
            tell("update said set words = replace(words, 'old', 'new')")
            tell("pragma wal_checkpoint(truncate)")
            os.utime(self.path, ns=(then, then))
            found.update(rows)
        self.assertEqual(found, {("old",)})

    @unittest.skipIf(sys.platform == "win32", "there SQLite looks beside the link, and making one takes a right of its own")
    def test_a_link_to_the_database_leads_to_what_waits_beside_it(self):
        self.app()
        link = self.root / "elsewhere" / "link.db"
        link.parent.mkdir()
        link.symlink_to(self.path)
        self.assertEqual(self.words(link), ["Done"])

    def quitting(self, *lines):
        """A look right as the app is quitting. It holds its whole database while it folds in what waits and takes its files away.
        Whoever waited for that would come right after them, and SQLite would make new ones."""
        app, over = self.app(), threading.Event()
        for line in ("pragma locking_mode=exclusive", "insert into said values('Good night')", *lines):
            app.execute(line).fetchall()
        # It is done when the look is over, or after a second if the look goes on until then.
        quits = threading.Thread(target=lambda: (over.wait(1), app.close()))
        with self.opening(quits.start):
            self.refused()
        over.set()
        quits.join()
        self.assertEqual(self.names(), ["app.db"])
        self.assertEqual(self.words(), ["Done", "Good night"])

    def test_an_app_that_is_quitting_is_not_waited_for(self):
        self.quitting()

    def test_nor_is_one_that_has_folded_in_everything_by_then(self):
        self.quitting("pragma wal_checkpoint(truncate)")

    def test_an_app_that_quits_as_its_database_is_opened_finds_no_new_files(self):
        app = self.app()
        with self.opening(app.close):
            self.refused()
        self.assertEqual(self.names(), ["app.db"])
        self.assertEqual(self.words(), ["Done"])

    def test_nor_does_one_with_nothing_waiting_beside_its_database(self):
        app = self.app()
        app.execute("pragma wal_checkpoint(truncate)").fetchall()
        with self.opening(app.close):
            self.refused()
        self.assertEqual(self.names(), ["app.db"])


class Starting(Case):
    """The app was not running when a look began, and starts while it is under way. The look takes no lock that would stop it."""

    def look(self, meanwhile, error=None):
        self.app().close()
        with db(self.path) as c:
            found = c.execute("select words from said").fetchall()
            app = sqlite3.connect(self.path, isolation_level=None)
            self.addCleanup(app.close)
            meanwhile(app)
            if error:
                raise error
        return found

    def spoiled(self, meanwhile, error=None, then=("Done", "Back again")):
        with self.assertRaises(sqlite3.OperationalError) as failed:
            self.look(meanwhile, error)
        self.assertTrue(passing(failed.exception), "it is over in a moment")
        self.assertEqual(self.words(), list(then), "the next look has it all")

    def test_what_was_read_is_thrown_away_when_the_app_writes(self):
        self.spoiled(lambda app: app.execute("insert into said values('Back again')"))

    def test_also_when_it_folds_that_in_and_quits(self):
        def visit(app):
            app.execute("insert into said values('Back again')")
            app.close()
        self.spoiled(visit)

    def test_also_when_only_its_files_tell_that_it_has_its_database_open(self):
        # It may have written and emptied its -wal by then. On Windows nothing else is sure to tell of that yet.
        self.spoiled(lambda app: app.execute("select * from said").fetchall(), then=["Done"])

    def test_also_right_after_an_earlier_change(self):
        # On Windows the time of a file moves in steps of 16 ms, so that two changes within one step show the same. Elsewhere it is
        # made to here. To do so on Windows as well would set it back by two steps, and that is more than is waited for.
        step = 15_625_000

        def visit(words):
            with closing(sqlite3.connect(self.path, isolation_level=None)) as app:
                app.execute("pragma synchronous=off")
                app.execute("update said set words=?", (words,))
            if sys.platform != "win32":
                os.utime(self.path, ns=(self.path.stat().st_mtime_ns // step * step,) * 2)
        self.app().close()
        for number in range(10):
            visit(f"Before {number}")
            with self.assertRaises(sqlite3.OperationalError) as failed, db(self.path) as c:
                c.execute("select words from said").fetchall()
                visit(f"After {number}")
            self.assertTrue(passing(failed.exception))

    def test_the_database_itself_is_looked_at_last(self):
        # The app may quit between two of these looks. Its files tell of it until just before it closes its database, and on Windows
        # the time of that is sure only from then on.
        with patch.object(os, "stat", wraps=os.stat) as looked:
            app_database._lying(self.path)
        self.assertEqual([Path(call.args[0]).name for call in looked.call_args_list], ["app.db-wal", "app.db-shm", "app.db"])

    def test_a_database_changed_under_the_look_is_not_called_broken(self):
        torn = sqlite3.DatabaseError("database disk image is malformed")
        self.spoiled(lambda app: app.execute("insert into said values('Back again')"), torn)

    def test_an_app_that_came_and_quit_without_a_word_spoils_nothing(self):
        def visit(app):
            app.execute("select * from said").fetchall()
            app.close()
        self.assertEqual(self.look(visit), [("Done",)])

    def test_what_goes_wrong_by_itself_is_told_as_it_is(self):
        broken = sqlite3.DatabaseError("file is not a database")
        with self.assertRaises(sqlite3.DatabaseError) as failed:
            self.look(lambda app: None, broken)
        self.assertIs(failed.exception, broken)


class Otherwise(Case):
    """An app that keeps its database without a -wal makes no other file for a reader. It is read under SQLite's locks, as ever."""

    def test_its_folder_stays_as_it_is(self):
        self.app("delete").close()
        before = self.folder()
        self.assertEqual(self.words(), ["Done"])
        self.assertEqual(self.folder(), before)

    def test_its_writing_is_waited_for(self):
        app = self.app("delete")
        app.execute("begin exclusive")
        app.execute("insert into said values('Once more')")
        ends = threading.Timer(.1, app.execute, ("commit",))
        ends.start()
        with self.opening():
            self.assertEqual(self.words(), ["Done", "Once more"])
        ends.join()

    def test_but_not_for_long(self):
        app = self.app("delete")
        app.execute("begin exclusive")
        self.assertTrue(passing(self.refused()))

    def test_what_an_app_left_half_written_is_left_to_the_app(self):
        # To undo it is the app's own business. A connection that may write would do it.
        self.running("pragma journal_mode=delete", "create table said(words)", "pragma cache_size=1", "begin", MANY)("killed")
        before = self.folder()
        self.assertIn("app.db-journal", before)
        self.refused()
        self.assertEqual(self.folder(), before)

    def test_a_second_look_leaves_the_first_one_its_lock(self):
        # A file that is opened and closed past SQLite takes along every lock this program holds on it.
        self.app("delete").execute("insert into said values('Once more')")
        with db(self.path) as c:
            rows = c.execute("select words from said")
            self.assertEqual(self.words(), ["Done", "Once more"])
            tell = self.running()
            self.assertEqual(tell("insert into said values('Too soon')"), "database is locked")
            self.assertEqual(len(rows.fetchall()), 2)
        self.assertEqual(tell("insert into said values('Now')"), "done")


class EveryReader(unittest.TestCase):
    # The tables of each app with the columns that are read, and nothing in them.
    APPS = {
        "state.vscdb": "create table cursorDiskKV(key,value); create table composerHeaders(composerId,recency,isArchived,isSubagent);",
        "state_5.sqlite": """create table threads(id,name,title,archived,source,rollout_path,model);
            create table thread_read_receipts(thread_id,first_unread_turn,last_published_turn);""",
        "thread_history_1.sqlite": """create table thread_turns(thread_id,turn_id,final_agent_item_id,completed_at,started_at,status,
            rollout_ordinal,rollout_byte_offset);
            create table thread_items(thread_id,turn_id,item_id,item_json,item_type,rollout_ordinal,started_at_ms,completed_at_ms);""",
        "conversation_summaries.db": """create table conversation_summaries(conversation_id,title,last_modified_time,
            last_user_input_step_index,step_count,last_user_input_time,status,not_fully_idle,killed,nesting_depth);
            create table conversations_fts(conversation_id,chunk_index,agent_step_byte_offsets,agent_body);""",
        "state.db": """create table sessions(id,title,source,hidden,archived,parent_session_id,last_read_at,model);
            create table messages(id,session_id,role,content,timestamp,finish_reason,active,tool_calls,tool_call_id,compacted,display_kind,_compressed_summary);
            create table session_model_usage(session_id,model,api_call_count,input_tokens,cache_read_tokens,cache_write_tokens,
            output_tokens,first_seen,last_seen);"""}

    def looks(self):
        """Every way in which an app's database is looked into, by what is looked for."""
        store, unread = feeds.Store(":memory:"), {"some-talk": [("key", 1)]}
        self.addCleanup(store.c.close)
        return {"Build replies": lambda: list(grok_build.scan(0)), "Build actions": grok_build.Working().look,
                "Build viewed": lambda: list(grok_build.viewed({"build:demo": []})),
                "Build history": lambda: grok_build.behind("b:00000000-0000-0000-0000-000000000000:" + "0"*32),
                "GPT's replies": lambda: list(feeds.gpt(0)), "Antigravity's replies": lambda: list(feeds.antigravity(0)),
                "Hermes's replies": lambda: list(desktop_feeds.hermes(0)),
                "what was read in GPT": lambda: list(receipts.codex(unread)), "what was read in Hermes": lambda: list(receipts.hermes(unread)),
                "GPT's questions": lambda: questions.Questions()._poll(store, False), "GPT's usage": usage_codex.codex,
                "Antigravity's conversations": lambda: usage_ledger.antigravity()._conversations(),
                "Hermes's tokens": usage_ledger_hermes.hermes(breath=0),
                "who is at work in GPT": gpt_steps.Working().look, "GPT's steps": lambda: gpt_steps.behind("g:some-turn"),
                "who is at work in Antigravity": antigravity_steps.Working().look,
                "who is at work in Hermes": hermes_steps.Working().look, "Hermes's steps": lambda: hermes_steps.behind("h:some-talk:1")}

    def test_none_leaves_a_file_with_an_app_that_is_closed(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name, tables in self.APPS.items():
            with closing(sqlite3.connect(root / name)) as c:
                c.executescript("pragma journal_mode=wal;" + tables)
        for module, name, value in ((grok_build, "RECORD", root / "state.vscdb"), (feeds, "CODEX", root), (receipts, "CODEX", root), (questions, "CODEX", root),
                                    (feeds, "AG", root / "conversation_summaries.db"), (desktop_feeds, "HERMES_DB", root / "state.db")):
            self.enterContext(patch.object(module, name, value))
        for name, look in self.looks().items():
            with self.subTest(name), patch.object(sqlite3, "connect", wraps=sqlite3.connect) as opened:
                look()
                opened.assert_called()
                self.assertEqual({path.name for path in root.iterdir()}, set(self.APPS))


class OneWay(unittest.TestCase):
    def test_every_other_app_s_database_is_opened_here(self):
        # `feeds.py` opens the panel's own history as well (`Store`).
        shared = Path(app_database.__file__).parent.glob("[!.]*.py")
        openers = {path.name for path in shared if "sqlite3.connect" in path.read_text("utf8")}
        self.assertEqual(openers, {"app_database.py", "feeds.py"})


if __name__ == "__main__":
    unittest.main()
