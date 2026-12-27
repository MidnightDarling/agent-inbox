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

    def write(self, event="response_item", later=0, **payload):
        at = datetime.fromtimestamp(time.time() + later, timezone.utc)
        record = dict(type=event, timestamp=at.isoformat(), payload=payload)
        with self.path.open("ab") as f:
            f.write(json.dumps(record).encode()+b"\n")

    def ask(self, call="a", titles=("Pick a color",), name=q.ASYNC, later=0):
        args = dict(questions=[dict(title=t, options=["Red", "Blue"]) for t in titles])
        self.write(later=later, type="function_call", name=name, call_id=call, arguments=json.dumps(args),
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

    def test_a_question_is_told_of_however_long_ago_its_turn_began_but_not_out_of_a_log_that_was_left(self):
        with self.history as h:
            h.execute("UPDATE thread_turns SET started_at=?", (int(time.time()) - 30 * 86400,))
        self.ask()
        left = time.time() - q.LEFT - 60
        os.utime(self.path, (left, left))
        self.assertFalse(self.checker.poll(self.store), "Codex was closed in that turn weeks ago")
        os.utime(self.path)
        self.assertTrue(self.checker.poll(self.store))
        self.assertEqual(self.unread(), ["Pick a color"])

    def test_a_log_that_is_left_while_the_panel_runs_is_told_of_as_after_a_new_start(self):
        self.ask(name=q.SYNC)
        self.checker.poll(self.store)
        left = time.time() - q.LEFT - 60
        os.utime(self.path, (left, left))
        for checker in (self.checker, q.Questions()):
            self.assertFalse(checker.poll(self.store))
            self.assertEqual(checker.waiting(), set())
        self.assertEqual(self.unread(), ["Pick a color"], "the history keeps it")
        self.write("event_msg", type="token_count")
        for checker in (self.checker, q.Questions()):
            checker.poll(self.store)
            self.assertEqual(checker.waiting(), {self.turn}, "the log goes on, and so does the question")
        self.path.unlink()
        for checker in (self.checker, q.Questions()):
            checker.poll(self.store)
            self.assertEqual(checker.waiting(), set(), "nor does a log that is gone")

    def test_a_question_first_found_long_after_it_was_asked_is_new(self):
        for name, call in ((q.SYNC, "a"), (q.ASYNC, "b")):
            self.ask(call, (call,), name=name, later=-31 * 86400)
        self.store.hold = 30 * 86400
        self.assertTrue(self.checker.poll(self.store, False))
        self.assertCountEqual(self.unread(), ["a", "b"])
        self.assertEqual(self.checker.waiting(), {self.turn})

    def test_a_read_question_is_held_for_as_long_as_its_turn_goes_on(self):
        self.ask(later=-31 * 86400)
        self.store.hold = 30 * 86400
        self.checker.poll(self.store)
        self.store.read(0)
        now = time.time()
        with self.store.c:
            self.store.c.executemany("INSERT INTO notes VALUES (0,?,'t','t','b',?,0)", [(f"g:{at}", now - at) for at in range(100)])
            self.store.c.execute("INSERT INTO notes VALUES (0,'g:old','t','t','b',?,0)", (now - 31 * 86400,))

        def look(checker, key):
            self.store.collect(0, lambda since: [feeds.Note(0, key, "t", "t", "b", time.time())], self.start)
            checker.poll(self.store)
            self.store.read(0, key)
            kept = {n.key: n.unread for n in self.store.items(0)}
            self.assertNotIn("g:old", kept, "any other read reply as old is dropped")
            return kept.get(f"q:{self.turn}:a")
        self.assertEqual([look(self.checker, "g:x"), look(q.Questions(), "g:y")], [0, 0], "a panel that starts anew does not take it for new either")
        with self.history as h:
            h.execute("UPDATE thread_turns SET status='completed'")
        self.assertIsNone(look(self.checker, "g:z"), "after that it goes like the others")

    def test_sync_call_and_path_validation(self):
        self.ask(name=q.SYNC)
        self.assertTrue(self.checker.poll(self.store))
        self.write(type="function_call_output", call_id="a", output="cancelled")
        self.assertTrue(self.checker.poll(self.store))
        self.assertFalse(self.unread())
        self.assertIsNone(q.session_path(self.path.parent, str(self.path), str(uuid4())))
        self.assertIsNone(q.session_path(self.path.parent, str(self.path.parent.parent/self.path.name), self.tid))
