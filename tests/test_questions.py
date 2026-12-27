"""Codex dialog fixtures. No real user choices or application windows."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("APPDATA", tempfile.gettempdir())
import alerts
import feeds
import questions as q


class DialogTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root/"sessions").mkdir()
        for mod in (q, feeds):
            source = patch.object(mod, "CODEX", root)
            source.start()
            self.addCleanup(source.stop)
        view = patch.object(q, "foreground", return_value=None)
        view.start()
        self.addCleanup(view.stop)
        self.tid, self.turn = str(uuid4()), str(uuid4())
        self.path = root/"sessions"/f"rollout-demo-{self.tid}.jsonl"
        self.path.write_bytes(b"earlier\n")
        self.state = sqlite3.connect(root/"state_5.sqlite")
        self.history = sqlite3.connect(root/"thread_history_1.sqlite")
        self.store = feeds.Store(":memory:")
        for conn in (self.state, self.history, self.store.c):
            self.addCleanup(conn.close)
        with self.state as s, self.history as h:
            s.execute("CREATE TABLE threads(id,name,title,archived,source,rollout_path)")
            s.execute("INSERT INTO threads VALUES (?,NULL,'Example',0,'desktop',?)",
                      (self.tid, str(self.path)))
            h.execute("""CREATE TABLE thread_turns(thread_id,turn_id,status,rollout_byte_offset,
                         started_at,final_agent_item_id,completed_at)""")
            h.execute("CREATE TABLE thread_items(thread_id,turn_id,item_id,item_json)")
            h.execute("INSERT INTO thread_turns VALUES (?,?,'inProgress',8,?,NULL,NULL)",
                      (self.tid, self.turn, int(time.time())))
        self.checker = q.Questions()
        self.start = time.time()-2
        self.write("event_msg", type="task_started", turn_id=self.turn)

    def write(self, event="response_item", **payload):
        record = dict(type=event, timestamp=datetime.now(timezone.utc).isoformat(), payload=payload)
        with self.path.open("ab") as f:
            f.write(json.dumps(record).encode()+b"\n")

    def ask(self, call="a", titles=("Pick a color",), name=q.ASYNC):
        args = dict(questions=[dict(title=t, options=["Red", "Blue"]) for t in titles])
        self.write(type="function_call", name=name, call_id=call, arguments=json.dumps(args),
                   status="completed")

    def answer(self, call="a", index=0):
        reply = [{"questionItemId":json.dumps([q.ASYNC, call, index]), "answer":"Red"}]
        text = f"<{q.REPLY}>\n{json.dumps(reply)}\n</{q.REPLY}>"
        self.write(type="message", role="user", content=[dict(type="input_text", text=text)])

    def unread(self):
        return [n.body for n in self.store.items(0) if n.unread]

    def test_async_view_and_final_are_separate(self):
        self.ask()
        self.write(type="function_call_output", call_id="a", output='{"accepted":true}')
        self.assertTrue(self.checker.poll(self.store))
        items = self.store.items(0)
        self.assertEqual(self.unread(), ["Pick a color"])
        self.assertTrue(alerts.fresh_reply([], items, self.start))
        self.assertEqual(items[0].target, self.tid)
        self.assertFalse(self.checker.poll(self.store))
        self.store.read(0, items[0].key)
        self.assertFalse(q.Questions().poll(self.store))
        self.assertEqual(self.unread(), [])
        self.answer()
        self.assertFalse(self.checker.poll(self.store))
        with self.history as h:
            h.execute("UPDATE thread_turns SET status='completed',final_agent_item_id='end',completed_at=?",
                      (int(time.time())+1,))
            h.execute("INSERT INTO thread_items VALUES (?,?,'end',?)",
                      (self.tid,self.turn,json.dumps(dict(phase="final_answer",text="Done"))))
        self.assertTrue(self.store.collect(0, feeds.gpt, self.start))
        self.assertFalse(self.checker.poll(self.store))
        self.assertEqual(self.unread(), ["Done"])
        self.assertTrue(alerts.fresh_reply(items, self.store.items(0), self.start))

    def test_batches_and_replies_only_change_their_own_dialog(self):
        self.ask("first", ("Pick one","Pick two"))
        self.ask("second", ("Another choice",))
        self.checker.poll(self.store)
        self.assertCountEqual(self.unread(), ["Pick one · Pick two","Another choice"])
        self.answer("first", 0)
        self.answer("unknown", 0)
        self.assertFalse(self.checker.poll(self.store))
        self.answer("first", 1)
        self.assertTrue(self.checker.poll(self.store))
        self.assertEqual(self.unread(), ["Another choice"])
        with self.history as h:
            h.execute("UPDATE thread_turns SET status='interrupted'")
        self.assertTrue(q.Questions().poll(self.store))
        self.assertFalse(self.unread())

    def test_no_stale_or_partial_notification(self):
        self.ask("done")
        self.answer("done")
        self.ask("rejected")
        self.write(type="function_call_output", call_id="rejected", output='{"accepted":false}')
        self.write(type="message", role="assistant", content=[dict(text="Choose one?")])
        self.ask("plain", name="other_tool")
        self.assertFalse(self.checker.poll(self.store))
        self.ask("later")
        data = self.path.read_bytes()
        self.path.write_bytes(data[:-3])
        self.assertFalse(self.checker.poll(self.store))
        self.path.write_bytes(data)
        self.assertTrue(self.checker.poll(self.store))
        self.assertEqual(len(self.store.items(0)), 1)
        self.write("event_msg", type="turn_aborted", turn_id=self.turn)
        self.assertTrue(self.checker.poll(self.store))
        self.assertFalse(self.unread())

    def test_foreground_ack_requires_sync_and_a_unique_label(self):
        self.ask()
        self.checker.poll(self.store)
        with patch.object(q, "foreground", return_value=123), \
                patch.object(q, "visible_questions", side_effect=lambda w, c: set(c)) as probe:
            self.assertFalse(self.checker.poll(self.store, False))
            probe.assert_not_called()
            self.checker.poll(self.store)
            self.checker.viewer.future.result(timeout=2)
            self.assertTrue(self.checker.poll(self.store))
            self.assertFalse(self.unread())
            self.ask("dup")
            self.checker.viewer.last = 0
            self.checker.poll(self.store)
            self.checker.poll(self.store)
            self.assertEqual(probe.call_count, 1)
            self.assertEqual(self.unread(), ["Pick a color"])

    def test_only_a_question_that_holds_gpt_up_makes_it_wait(self):
        self.ask()
        self.checker.poll(self.store)
        self.assertEqual(self.checker.waiting(), set())
        self.ask(call="b", name=q.SYNC)
        self.checker.poll(self.store)
        self.assertEqual(self.checker.waiting(), {self.turn})
        self.write(type="function_call_output", call_id="b", output="Red")
        self.checker.poll(self.store)
        self.assertEqual(self.checker.waiting(), set())

    def test_a_question_is_unanswered_until_it_is_answered_whether_or_not_it_was_read(self):
        self.assertEqual(self.checker.unanswered(), set())
        self.ask(titles=("Pick a color", "Pick a size"))
        self.checker.poll(self.store)
        key = f"q:{self.turn}:a"
        self.assertEqual(self.checker.unanswered(), {key})
        with self.store.c:
            self.store.c.execute("UPDATE notes SET unread=0")
        self.answer(index=0)
        self.checker.poll(self.store)
        self.assertEqual((self.unread(), self.checker.unanswered()), ([], {key}), "read, and one of its two choices is still open")
        self.answer(index=1)
        self.checker.poll(self.store)
        self.assertEqual(self.checker.unanswered(), set())

    def says(self, text, role="user"):
        self.write(type="message", role=role, content=[dict(type="input_text", text=text)])

    def test_a_line_of_the_user_answers_what_was_asked_before_it_without_a_choice(self):
        self.ask(titles=("Pick a color", "Pick a size"))
        self.checker.poll(self.store)
        for text, role in (("<environment_context>...</environment_context>", "user"), ("# AGENTS.md instructions for /made/up", "user"), ("  ", "user"), ("Go on", "developer")):
            self.says(text, role)
        self.assertFalse(self.checker.poll(self.store), "what Codex itself puts there is no answer")
        self.says("Neither, take what you like")
        self.assertTrue(self.checker.poll(self.store))
        self.assertEqual((self.unread(), self.checker.unanswered()), ([], set()))
        self.ask("b", ("And now?",))
        self.assertTrue(self.checker.poll(self.store))
        self.assertEqual((self.unread(), self.checker.unanswered()), (["And now?"], {f"q:{self.turn}:b"}), "what is asked afterwards is new")

    def test_a_question_that_holds_gpt_up_is_answered_only_by_a_choice(self):
        self.ask(name=q.SYNC)
        self.says("Wait a moment")
        self.checker.poll(self.store)
        self.assertEqual(self.checker.waiting(), {self.turn})

    def test_sync_call_and_path_validation(self):
        self.ask(name=q.SYNC)
        self.assertTrue(self.checker.poll(self.store))
        self.write(type="function_call_output", call_id="a", output="cancelled")
        self.assertTrue(self.checker.poll(self.store))
        self.assertFalse(self.unread())
        self.assertIsNone(q.session_path(self.path.parent, str(self.path), str(uuid4())))
        self.assertIsNone(q.session_path(self.path.parent, str(self.path.parent.parent/self.path.name), self.tid))
