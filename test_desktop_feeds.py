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
        with patch.object(feeds,'HERMES_DB',path), patch.object(receipts,'HERMES_DB',path):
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
