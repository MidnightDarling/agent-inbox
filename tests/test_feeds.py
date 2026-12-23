"""Synthetic tests. No installed agent or live conversation is needed."""
from concurrent.futures import ThreadPoolExecutor, wait
from itertools import count
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing
from unittest.mock import patch

os.environ.setdefault("APPDATA", ".")
import feeds


class FeedTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def database(self, path, sql):
        with closing(sqlite3.connect(path)) as c:
            c.executescript(sql)

    def test_codex_only_returns_final_answers(self):
        self.database(self.root / "state_5.sqlite", """
            CREATE TABLE threads(id, name, title, archived, source);
            INSERT INTO threads VALUES ('demo', 'Plan', 'Draft', 0, 'desktop');
        """)
        self.database(self.root / "thread_history_1.sqlite", """
            CREATE TABLE thread_turns(thread_id,turn_id,final_agent_item_id,completed_at,status);
            CREATE TABLE thread_items(thread_id,turn_id,item_id,item_json);
            INSERT INTO thread_turns VALUES
              ('demo','1','a',100,'completed'), ('demo','2','b',101,'completed'),
              ('demo','3','c',102,'interrupted');
            INSERT INTO thread_items VALUES
              ('demo','1','a','{"phase":"final_answer","text":"**Done**"}'),
              ('demo','2','b','{"phase":"commentary","text":"Working"}'),
              ('demo','3','c','{"text":"Partial"}');
        """)
        with patch.object(feeds, "CODEX", self.root):
            notes = list(feeds.gpt(0))
            self.assertEqual([(n.title, n.body) for n in notes], [("Plan", "Done")])
            self.assertEqual(list(feeds.gpt(101)), [])

    def test_antigravity_uses_utf8_offsets_and_waits_for_idle(self):
        path = self.root / "summary.db"
        self.database(path, """
            CREATE TABLE conversation_summaries(conversation_id,title,last_modified_time,
                last_user_input_step_index,step_count,last_user_input_time,status,
                not_fully_idle,killed,nesting_depth);
            CREATE TABLE conversations_fts(conversation_id,chunk_index,agent_step_byte_offsets,agent_body);
            INSERT INTO conversation_summaries VALUES ('sample','Example','2026-01-02T00:00:00Z',
                1,3,'turn','CASCADE_RUN_STATUS_IDLE',0,0,0);
            INSERT INTO conversations_fts VALUES ('sample',0,'[[0,0],[2,3]]','前完成');
        """)
        with patch.object(feeds, "AG", path):
            self.assertEqual([n.body for n in feeds.antigravity(0)], ["完成"])
            self.database(path, "UPDATE conversation_summaries SET not_fully_idle=1;")
            self.assertEqual(list(feeds.antigravity(0)), [])

    def test_claude_waits_for_complete_lines_and_maps_desktop_session(self):
        sid = "00000000-0000-4000-8000-000000000001"
        project = self.root / "projects" / "example"
        project.mkdir(parents=True)
        desktop = self.root / "desktop" / "account" / "team"
        desktop.mkdir(parents=True)
        (desktop / "local_example.json").write_text(json.dumps({
            "sessionId": "local_" + sid, "cliSessionId": sid, "title": "Demo"
        }))
        transcript = project / (sid + ".jsonl")
        entry = {"timestamp": "2026-01-01T00:00:00Z", "type": "assistant",
                 "message": {"id": "sample", "stop_reason": "end_turn",
                             "content": [{"type": "text", "text": "Hello"}]}}
        transcript.write_bytes(json.dumps(entry).encode())
        with patch.object(feeds, "CLAUDE", project.parent), patch.object(feeds, "DESKTOP", self.root / "desktop"):
            reader = feeds.Claude()
            self.assertEqual(list(reader.scan(0)), [])
            with transcript.open("ab") as f:
                f.write(b"\n")
            notes = list(reader.scan(0))
            self.assertEqual([(n.target, n.body) for n in notes], [("local_" + sid, "Hello")])
            self.assertEqual(list(reader.scan(0)), [])

    def claude_said(self, sid, text, at="2026-01-01T00:00:00Z", **more):
        """Write the session record of one Claude conversation with one finished reply."""
        project = self.root / "projects" / "example"
        project.mkdir(parents=True, exist_ok=True)
        entries = [{"type": "queue-operation"},
                   {"timestamp": at, "type": "user", "message": {"content": "Go on"}, "entrypoint": "claude-desktop", **more},
                   {"timestamp": at, "type": "assistant", "entrypoint": "claude-desktop", **more,
                    "message": {"id": "sample", "stop_reason": "end_turn", "content": [{"type": "text", "text": text}]}}]
        (project / (sid + ".jsonl")).write_text("".join(json.dumps(entry) + "\n" for entry in entries))
        return patch.object(feeds, "CLAUDE", project.parent)

    def test_a_claude_that_another_conversation_started_is_not_a_conversation(self):
        self.claude_said("00000000-0000-4000-8000-000000000001", "Said to a person")
        claude = self.claude_said("00000000-0000-4000-8000-000000000002", "done.", entrypointInherited=True)
        with claude, patch.object(feeds, "DESKTOP", self.root / "desktop"):
            self.assertEqual([n.body for n in feeds.Claude().scan(0)], ["Said to a person"])

    def test_one_that_the_desktop_app_lists_is_a_conversation_however_it_was_started(self):
        sid = "00000000-0000-4000-8000-000000000002"
        listed = self.root / "desktop" / "account" / "team"
        listed.mkdir(parents=True)
        (listed / "local_example.json").write_text(json.dumps({"sessionId": "local_" + sid, "cliSessionId": sid, "title": "Demo"}))
        with self.claude_said(sid, "Hello", entrypointInherited=True), patch.object(feeds, "DESKTOP", self.root / "desktop"):
            self.assertEqual([(n.target, n.title) for n in feeds.Claude().scan(0)], [("local_" + sid, "Demo")])

    def test_what_such_a_claude_said_before_leaves_the_store_and_nothing_else_does(self):
        kept, run, lost = ("00000000-0000-4000-8000-00000000000" + n for n in "123")
        now = time.time()
        self.claude_said(kept, "Said to a person")
        claude = self.claude_said(run, "done.", entrypointInherited=True)
        db = feeds.Store(self.root / "store.sqlite")
        with closing(db.c), claude, patch.object(feeds, "DESKTOP", self.root / "desktop"):
            # As an earlier version left them. The record of `lost` is no longer there, and one conversation has a link.
            targets = [kept, run, lost, "local_" + run]
            db.collect(2, lambda since: [feeds.Note(2, "c:" + t, t, "Test", "Said", now - 50) for t in targets], now - 60)
            db.collect(0, lambda since: [feeds.Note(0, "g:1", run, "Test", "Said", now - 50)], now - 60)
            self.assertTrue(db.collect(2, feeds.Claude().scan, now), "the panel is told that something changed")
            self.assertEqual({n.target for n in db.items(2)}, {kept, lost, "local_" + run})
            self.assertEqual([n.target for n in db.items(0)], [run], "another app's replies are not Claude's to take out")
            self.assertFalse(db.collect(2, feeds.Claude().scan, now))

    def test_a_reply_taken_in_before_the_desktop_app_listed_its_conversation_stays(self):
        sid = "00000000-0000-4000-8000-000000000002"
        listed = self.root / "desktop" / "account" / "team"
        listed.mkdir(parents=True)
        (listed / "local_broken.json").write_text("{")
        (listed / "local_example.json").write_text(json.dumps({"sessionId": "local_" + sid, "cliSessionId": sid, "title": "Demo"}))
        now = time.time()
        db = feeds.Store(self.root / "store.sqlite")
        with closing(db.c), self.claude_said(sid, "Hello", entrypointInherited=True), patch.object(feeds, "DESKTOP", self.root / "desktop"):
            db.collect(2, lambda since: [feeds.Note(2, "c:old", sid, "example", "Said", now - 50)], now - 60)
            db.collect(2, feeds.Claude().scan, now)
            self.assertEqual([n.key for n in db.items(2)], ["c:old"])

    def test_unread_is_persistent_and_scoped_to_app(self):
        path = self.root / "store.sqlite"
        start = time.time()
        notes = [feeds.Note(0, str(i), "thread", "Test", "Old", start - 500 - i)
                 for i in range(6)]

        def reader(since):
            return [n for n in notes if n.at >= since]

        db = feeds.Store(path)
        with closing(db.c):
            db.collect(0, reader, start)
            self.assertEqual([n.unread for n in db.items(0)], [0, 0, 0])
            notes.extend(feeds.Note(0, "new" + str(i), "thread", "Test", "New", start + i)
                         for i in range(2))
            db.collect(0, reader, start)
            db.collect(1, lambda _: [feeds.Note(1, "other", "demo", "Test", "New", start)], start)
            self.assertEqual(db.items(0)[0].key, "new1")
            db.read(0, "new1")
        db = feeds.Store(path)
        with closing(db.c):
            self.assertFalse(db.collect(0, reader, start))
            self.assertEqual([n.unread for n in db.items(0)], [0, 1, 0, 0, 0])
            db.read(0)
            self.assertFalse(any(n.unread for n in db.items(0)))
            self.assertTrue(db.items(1)[0].unread)

    def test_a_history_from_before_readers_in_parts_still_loads(self):
        path = self.root / "old.sqlite"
        old = sqlite3.connect(path)
        with old:
            old.execute("create table notes (app integer,k text primary key,target text,title text,body text,at real,unread integer)")
            old.execute("create table sync(app integer primary key, last real, born real)")
            old.execute("insert into notes values (3,'z:s:1','s','Z','Dropped ZCode',8,1)")
            old.execute("insert into notes values (4,'k:s:1','s','K','Dropped Kimi',9,1)")
            old.execute("insert into notes values (5,'h:s:1','s','Talk','Kept',10,1)")
            old.execute("insert into notes values (6,'x:b:1','b','Bot','Kept Grok',11,1)")
            old.execute("insert into sync values (4,90,1)")
            old.execute("insert into sync values (5,100,1)")
            old.execute("insert into sync values (6,110,1)")
        old.close()

        def reader(since, held):
            yield feeds.Missed("scout", since)
        reader.parts = True

        db = feeds.Store(path)
        with closing(db.c):
            self.assertEqual([n.body for n in db.items(3)], ["Kept"])
            self.assertEqual([n.body for n in db.items(4)], ["Kept Grok"])
            db.collect(3, reader, 1)
            self.assertEqual(db.c.execute("select part,since from parts").fetchall(), [("scout", -20.0)])


class Unopened(unittest.TestCase):
    def test_a_history_that_cannot_be_opened_is_not_left_open(self):
        # The panel tries again every few seconds, for as long as it takes: each try would leave one more file open.
        path, connect, made = Path(self.enterContext(tempfile.TemporaryDirectory())) / "inbox.sqlite", sqlite3.connect, []
        path.write_bytes(b"This is no history. " * 100)
        with patch.object(sqlite3, "connect", lambda *given, **named: made.append(connect(*given, **named)) or made[0]):
            with self.assertRaises(sqlite3.DatabaseError):
                feeds.Store(path)
        with self.assertRaisesRegex(sqlite3.ProgrammingError, "closed"):
            made[0].execute("select 1")


class Ended(BaseException):
    """The program ends here."""


class RenumberedOnce(unittest.TestCase):
    """A history of seven apps, as Howlbox 1.0.0 kept it, has ZCode and Kimi at 3 and 4, Hermes at 5 and Grok at 6. When the
    panel starts, its page and the watch over the records open the history at the same moment, and both find it so."""
    FIVE = [(0, "GPT"), (1, "Antigravity"), (2, "Claude Code"), (3, "Hermes"), (4, "Grok")]
    ALL = FIVE, [(app,) for app, _ in FIVE], [(3, "scout")]
    LOOK = "pragma user_version"

    def earlier(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "inbox.sqlite"
        with closing(sqlite3.connect(path)) as c, c:
            c.execute("create table notes(app integer,k text primary key,target text,title text,body text,at real,unread integer)")
            c.execute("create table sync(app integer primary key, last real, born real)")
            c.execute("create table parts(app integer, part text, since real, primary key(app, part))")
            for app, name in enumerate(("GPT", "Antigravity", "Claude Code", "ZCode", "Kimi", "Hermes", "Grok")):
                c.execute("insert into notes values(?,?,'t','title',?,1,1)", (app, str(app), name))
                c.execute("insert into sync values(?,1,1)", (app,))
            c.execute("insert into parts values(5,'scout',null)")
        return path

    def held(self, path):
        with closing(sqlite3.connect(path)) as c:
            return tuple(c.execute(f"select {what} order by 1").fetchall() for what in ("app,body from notes", "app from sync", "app,part from parts"))

    def opened(self, path, moment, act):
        """Open the history, and call `act` once, right before the first statement at which `moment` says so of the statements
        up to it. Answers whether there was one."""
        connect, said, ours, acted = sqlite3.connect, [], [], []

        class First(sqlite3.Connection):
            def execute(self, words, *given):
                said.append(words)
                if not acted and moment(said):
                    acted.append(True)
                    act()
                return super().execute(words, *given)

        def connecting(where, **given):
            if ours:
                return connect(where, **given)
            ours.append(connect(where, factory=First, **given))
            return ours[0]
        with patch.object(sqlite3, "connect", connecting):
            try:
                feeds.Store(path)
            except Ended:
                pass
        ours[0].close()
        return bool(acted)

    def test_however_often_it_is_opened(self):
        path = self.earlier()
        for _ in range(3):
            feeds.Store(path).c.close()
            self.assertEqual(self.held(path), self.ALL)

    def test_another_opens_it_at_any_moment_of_the_first(self):
        def another(path):
            with closing(feeds.Store(path).c) as c:
                return c.execute("select app,body from notes order by 1").fetchall()
        with ThreadPoolExecutor(1) as aside:
            for at in count(1):
                path, asked = self.earlier(), []

                def comes():
                    asked.append(aside.submit(another, path))
                    # It is done in a moment, unless it has to wait until the first is done.
                    wait(asked, .1)
                if not self.opened(path, lambda said: len(said) == at, comes):
                    break
                with self.subTest(at=at):
                    self.assertEqual(asked[0].result(), self.FIVE, "what the other one finds")
                    self.assertEqual(self.held(path), self.ALL)
        self.assertGreater(at, 10, "so many moments there were")

    def test_the_first_ends_at_any_moment_and_the_next_start_finds_all(self):
        def ends():
            raise Ended
        for at in count(1):
            path = self.earlier()
            if not self.opened(path, lambda said: len(said) == at, ends):
                break
            with self.subTest(at=at):
                feeds.Store(path).c.close()
                self.assertEqual(self.held(path), self.ALL)
        self.assertGreater(at, 10, "so many moments there were")

    def test_another_program_opens_it_right_after_the_first_has_looked_what_it_is(self):
        # Two panels can be open on one folder: what keeps two openers apart has to hold between programs, too.
        code = "import sys; sys.path.insert(0, sys.argv[1]); import feeds; feeds.Store(sys.argv[2]).c.close()"
        for look in (1, 2):
            path, others = self.earlier(), []

            def comes():
                others.append(subprocess.Popen([sys.executable, "-B", "-c", code, str(Path(feeds.__file__).parent), str(path)]))
                try:
                    others[0].wait(1)
                except subprocess.TimeoutExpired:
                    pass  # It waits until the first is done.
            with self.subTest(look=look):
                self.assertTrue(self.opened(path, lambda said: said.count(self.LOOK) == look and said[-1] != self.LOOK, comes))
                self.assertEqual(others[0].wait(20), 0)
                self.assertEqual(self.held(path), self.ALL)


if __name__ == "__main__":
    unittest.main()
