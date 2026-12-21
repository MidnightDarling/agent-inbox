import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import uuid

os.environ.setdefault("APPDATA", ".")
import desktop_feeds as feeds


class TestDesktopFeeds(unittest.TestCase):
    def test_hermes_completed_desktop_replies_and_read_boundary(self):
        import receipts
        from feeds import Store
        path = self.root / "state.db"
        c = sqlite3.connect(path)
        self.addCleanup(c.close)
        c.executescript("""
          CREATE TABLE sessions(id,title,source,hidden,archived,parent_session_id,last_read_at);
          CREATE TABLE messages(id,session_id,role,content,timestamp,finish_reason,active,tool_calls);
          INSERT INTO sessions VALUES ('local-abc','Demo','local',0,0,NULL,NULL),
            ('gui-demo','Other','gui',0,0,NULL,0),('hidden','Hidden','gui',1,0,NULL,NULL),
            ('nested','Child','local',0,0,'local-abc',NULL);
          INSERT INTO messages VALUES (1,'local-abc','assistant','Tools',10,'tool_calls',1,'[]'),
            (2,'local-abc','assistant','First',11,'stop',1,NULL),
            (3,'local-abc','assistant','Next',13,'stop',1,NULL),
            (4,'gui-demo','assistant','Other',13,'end_turn',1,NULL),
            (5,'hidden','assistant','Hidden',13,'stop',1,NULL),
            (6,'nested','assistant','Nested',13,'stop',1,NULL),
            (7,'local-abc','assistant','Removed',13,'stop',0,NULL);
        """)
        with patch.object(feeds,'HERMES_DB',path):
            self.assertEqual({n.body for n in feeds.hermes(12)}, {'Next','Other'})
            store = Store(':memory:')
            self.addCleanup(store.c.close)
            reader = receipts.Receipts()
            with patch('feeds.time.time',return_value=15):
                self.assertTrue(store.collect(5, feeds.hermes, 9))
                self.assertFalse(store.collect(5, feeds.hermes, 9))
            self.assertEqual(len(store.items(5)), 3)
            self.assertFalse(reader.sync(store,5))
            with c:
                c.execute("UPDATE sessions SET last_read_at=12 WHERE id='local-abc'")
            self.assertTrue(reader.sync(store,5))
            self.assertEqual({n.body for n in store.items(5) if n.unread}, {'Next','Other'})

    def hermes_db(self, path, rows):
        """A made-up Hermes record: one finished reply in each listed session, at time 20."""
        path.parent.mkdir(parents=True, exist_ok=True)
        c = sqlite3.connect(path)
        self.addCleanup(c.close)
        c.executescript("""
          CREATE TABLE sessions(id,title,source,hidden,archived,parent_session_id,last_read_at);
          CREATE TABLE messages(id,session_id,role,content,timestamp,finish_reason,active,tool_calls);
        """)
        for number, (sid, body) in enumerate(rows, 1):
            c.execute("INSERT INTO sessions VALUES (?,?,'gui',0,0,NULL,NULL)", (sid, "Talk " + body))
            c.execute("INSERT INTO messages VALUES (?,?,'assistant',?,20,'stop',1,NULL)", (number, sid, body))
        c.commit()
        return c

    def test_hermes_reads_every_profile_and_says_whose_reply_it_is(self):
        import receipts
        from feeds import Store
        path = self.root / "state.db"
        self.hermes_db(path, [("local-root", "From the default")])
        scout = self.hermes_db(self.root / "profiles/scout/state.db", [("20261201_090000_abc123", "From scout")])
        self.hermes_db(self.root / "profiles/muse/state.db", [("local-root", "Same id elsewhere")])
        # A profile name that could leave the folder, a folder without a record, and a stray file are passed over.
        self.hermes_db(self.root / "profiles/bad name/state.db", [("local-x", "Never read")])
        (self.root / "profiles/empty").mkdir()
        (self.root / "profiles/scout.zip").write_bytes(b"")
        with patch.object(feeds, "HERMES_DB", path):
            notes = {n.body: n for n in feeds.hermes(0)}
            self.assertEqual(set(notes), {"From the default", "From scout", "Same id elsewhere"})
            # The default profile's replies keep the key and target they always had, so nothing read turns unread.
            self.assertEqual((notes["From the default"].key, notes["From the default"].target), ("h:local-root:1", "local-root"))
            self.assertEqual((notes["From scout"].key, notes["From scout"].target),
                             ("h:scout:20261201_090000_abc123:1", "scout/20261201_090000_abc123"))
            self.assertEqual(notes["Same id elsewhere"].target, "muse/local-root")
            self.assertEqual(feeds.hermes_profile(notes["From scout"].target), "scout")
            self.assertIsNone(feeds.hermes_profile(notes["From the default"].target))
            self.assertIsNone(feeds.hermes_profile("../scout/x"))
            # A reply is marked read by the record of its own profile.
            store = Store(":memory:")
            self.addCleanup(store.c.close)
            with patch("feeds.time.time", return_value=30):
                store.collect(5, feeds.hermes, 0)
            with scout:
                scout.execute("UPDATE sessions SET last_read_at=25")
            self.assertTrue(receipts.Receipts().sync(store, 5))
            self.assertEqual({n.body for n in store.items(5) if not n.unread}, {"From scout"})

    def test_a_broken_profile_record_does_not_silence_the_other_agents(self):
        import receipts
        from feeds import Store
        path = self.root / "state.db"
        default = self.hermes_db(path, [("local-root", "From the default")])
        self.hermes_db(self.root / "profiles/scout/state.db", [("s1", "From scout")])
        # A record left empty, and one from an older Hermes that lacks columns read here.
        (self.root / "profiles/empty").mkdir()
        (self.root / "profiles/empty/state.db").write_bytes(b"")
        (self.root / "profiles/old").mkdir()
        old = sqlite3.connect(self.root / "profiles/old/state.db")
        self.addCleanup(old.close)
        old.executescript("CREATE TABLE sessions(id,title); CREATE TABLE messages(id,session_id,content,timestamp);")
        old.commit()
        with patch.object(feeds, "HERMES_DB", path), self.assertLogs(level="WARNING") as logs:
            self.assertEqual({n.body for n in feeds.hermes(0)}, {"From the default", "From scout"})
            # Said once for each broken record, not at every look.
            list(feeds.hermes(0))
            store = Store(":memory:")
            self.addCleanup(store.c.close)
            with patch("feeds.time.time", return_value=30):
                store.collect(5, feeds.hermes, 0)
            store.c.execute("INSERT INTO notes VALUES (5,'h:old:s9:1','old/s9','t','b',20,1)")
            with default:
                default.execute("UPDATE sessions SET last_read_at=25")
            # The old record cannot say what was read; the default agent's record still can.
            self.assertTrue(receipts.Receipts().sync(store, 5))
        self.assertEqual({n.body for n in store.items(5) if not n.unread}, {"From the default"})
        self.assertEqual(len([line for line in logs.output if "empty" in line]), 1)

    def test_a_profile_record_that_is_locked_fails_the_look_so_nothing_is_lost(self):
        path = self.root / "state.db"
        self.hermes_db(path, [("local-root", "From the default")])
        self.hermes_db(self.root / "profiles/scout/state.db", [("s1", "From scout")])
        locked = sqlite3.OperationalError("database is locked")
        locked.sqlite_errorcode = 5
        real = feeds.hermes_replies

        def replies(where, since, profile=None):
            if profile:
                raise locked
            return real(where, since, profile)

        with patch.object(feeds, "HERMES_DB", path), patch.object(feeds, "hermes_replies", replies):
            with self.assertRaises(sqlite3.OperationalError):
                list(feeds.hermes(0))

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_zcode_excludes_tools_nested_and_errors(self):
        db = self.root / "db.sqlite"
        sid = "sess_" + str(uuid.uuid4())
        nested = "sess_" + str(uuid.uuid4())
        c = sqlite3.connect(db)
        self.addCleanup(c.close)
        c.executescript("""
            CREATE TABLE session(id,title,parent_id,time_deleted,time_archived,task_type,time_updated);
            CREATE TABLE message(session_id,id TEXT,time_updated,sequence,data);
            CREATE TABLE part(session_id,message_id TEXT,sequence,data);
        """)
        for session,parent in [(sid,None),(nested,sid)]:
            c.execute("INSERT INTO session VALUES (?, 'Demo',?,NULL,NULL,'interactive',2000)",(session,parent))
            for mid, finish in enumerate(["stop","tool-calls","error"]):
                data = {"role":"assistant","finish":finish,"time":{"completed":2000}}
                c.execute("INSERT INTO message VALUES (?,?,2000,?,?)",(session,mid,mid,json.dumps(data)))
                for idx, kind in enumerate(["reasoning","text"]):
                    data = {"type":kind,"text":kind}
                    c.execute("INSERT INTO part VALUES (?,?,?,?)",(session,mid,idx,json.dumps(data)))
        c.commit()
        with patch.object(feeds,"Z_DB",db):
            notes = list(feeds.zcode(1))
            self.assertEqual([(n.app,n.body,n.at) for n in notes],[(3,"text",2)])
            self.assertEqual(feeds.sidebar_title(notes[0]), "Demo")
            c.execute("UPDATE session SET parent_id=NULL")
            c.commit()
            self.assertIsNone(feeds.sidebar_title(notes[0]))
            self.assertEqual(list(feeds.zcode(3)),[])

    def test_kimi_waits_for_completed_turn_and_partial_lines(self):
        root = self.root / "sessions"
        file = root / "example/agents/main/wire.jsonl"
        file.parent.mkdir(parents=True)
        db = self.root / "conversations.sqlite"
        c = sqlite3.connect(db)
        self.addCleanup(c.close)
        c.execute("CREATE TABLE conversations(conversation_id,title,kernel_records_path,kernel_type,origin,updated_at_ms)")
        c.execute("INSERT INTO conversations VALUES (?,'Demo',?,'kimi-code-v2','client',5000)",
                  (str(uuid.uuid4()),str(file)))
        c.commit()
        def event(kind, **values):
            return json.dumps({"type":"context.append_loop_event","time":4000,
                               "event":dict(type=kind,turnId="3",step=1,**values)}) + "\n"
        text = event("content.part",part={"type":"think","think":"ignored"})
        text += event("content.part",part={"type":"text","text":"Example"})
        text += event("step.end",finishReason="end_turn")
        end = json.dumps({"type":"turn.ended","time":4100,"turnId":3,"reason":"completed"})
        file.write_text(text+end,encoding="utf8")
        with patch.object(feeds,"K_DB",db), patch.object(feeds,"K_ROOT",root):
            source = feeds.Kimi()
            self.assertFalse(list(source.scan(0)))
            with file.open("ab") as f:
                f.write(b"\n")
            notes = list(source.scan(0))
            self.assertEqual([(n.app,n.body,n.at) for n in notes],[(4,"Example",4)])
            self.assertEqual(list(source.scan(0)),[])
            file.write_text(text+end.replace("completed","cancelled")+"\n",encoding="utf8")
            self.assertEqual(list(source.scan(0)),[])
            with patch.object(feeds, "K_ROOT", self.root / "elsewhere"):
                self.assertEqual(list(feeds.Kimi().scan(0)),[])


if __name__ == "__main__":
    unittest.main()
