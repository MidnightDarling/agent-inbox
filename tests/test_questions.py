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

    def test_active_tools_are_not_questions_and_only_their_names_are_kept(self):
        self.write(type="custom_tool_call", name="exec", call_id="a", status="completed", input="secret")
        self.write(type="function_call", name="apply_patch", call_id="b", arguments="secret")
        self.checker.poll(self.store)
        self.assertEqual(self.unread(), [])
        def names():
            return [name for _, name in self.checker.tools().get((self.tid, self.turn), [])]
        self.assertEqual(names(), ["exec", "apply_patch"])
        self.write(type="custom_tool_call_output", call_id="a", output="secret")
        self.ask("choice")
        self.checker.poll(self.store)
        self.assertEqual(names(), ["apply_patch"])
        self.assertEqual(self.unread(), ["Pick a color"])
        self.write("event_msg", type="turn_aborted", turn_id=self.turn)
        self.checker.poll(self.store)
        self.assertEqual(names(), [])

    def test_a_large_result_closes_only_its_own_tool(self):
        for call in ("a", "b"):
            self.write(type="custom_tool_call", name="exec", call_id=call, input="secret")
        self.write(type="custom_tool_call_output", call_id="a", output="x" * (1024 * 1024))
        self.checker.poll(self.store)
        self.assertEqual(list(self.checker.turns[self.tid, self.turn].tools), ["b"])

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

    def says(self, text, role="user", later=60):
        self.write(later=later, type="message", role=role, content=[dict(type="input_text", text=text)])

    def both(self):
        """What is unread, and which questions are not answered, by the letters of their calls."""
        return self.unread(), sorted(key.rsplit(":", 1)[1] for key in self.checker.unanswered())

    def test_a_line_of_the_user_reads_what_was_asked_before_it_and_answers_nothing(self):
        self.ask("a", ("Pick a color",))
        self.ask("b", ("Pick a day",))
        self.checker.poll(self.store)
        for text, role in (("<environment_context>...</environment_context>", "user"), ("# AGENTS.md instructions for /made/up", "user"), ("  ", "user"), ("Go on", "developer"),
                           ("Warning: The maximum number of unified exec processes you can keep open is 60", "user")):
            self.says(text, role)
        self.assertFalse(self.checker.poll(self.store), "what Codex itself puts there was not said by the user")
        self.says("I have not decided, leave both for now")
        self.assertTrue(self.checker.poll(self.store))
        self.assertEqual(self.both(), ([], ["a", "b"]))
        self.answer("a")
        self.checker.poll(self.store)
        self.assertEqual(self.both(), ([], ["b"]), "a choice answers its own question alone")
        self.write(type="function_call_output", call_id="b", output='{"cancelled":true}')
        self.checker.poll(self.store)
        self.assertEqual(self.both(), ([], []))
        self.ask("c", ("And now?",))
        self.assertTrue(self.checker.poll(self.store))
        self.assertEqual(self.both(), (["And now?"], ["c"]), "what is asked afterwards is new")

    def test_a_line_that_was_on_its_way_when_the_question_came_reads_nothing(self):
        self.ask()
        self.says("Run the linter, too", later=1)
        self.assertTrue(self.checker.poll(self.store))
        self.assertEqual(self.both(), (["Pick a color"], ["a"]))

    def test_a_line_of_the_user_reads_nothing_while_seen_replies_are_not_marked_read(self):
        self.ask()
        self.checker.poll(self.store, False)
        self.says("Not yet")
        self.assertFalse(self.checker.poll(self.store, False))
        self.assertEqual(self.both(), (["Pick a color"], ["a"]))
        self.assertTrue(self.checker.poll(self.store), "once they are, it does")
        self.assertEqual(self.both(), ([], ["a"]))

    def test_a_panel_that_starts_later_finds_the_same(self):
        self.ask("a", ("Pick a color",))
        self.says("Not yet")
        self.ask("b", ("Pick a day",))
        self.assertTrue(self.checker.poll(self.store))
        self.assertEqual(self.both(), (["Pick a day"], ["a", "b"]), "asked and written back to before the first look, it was never new")
        self.checker = q.Questions()
        self.assertFalse(self.checker.poll(self.store))
        self.assertEqual(self.both(), (["Pick a day"], ["a", "b"]))

    def test_a_conversation_that_was_archived_no_longer_waits(self):
        self.ask("a")
        self.ask("b", ("Pick a day",), name=q.SYNC)
        self.checker.poll(self.store)
        with self.state as s:
            s.execute("UPDATE threads SET archived=1")
        self.checker.poll(self.store)
        self.assertEqual((self.checker.unanswered(), self.checker.waiting()), (set(), set()))
        with self.state as s:
            s.execute("UPDATE threads SET archived=0")
        self.checker.poll(self.store)
        self.assertEqual(self.both()[1], ["a", "b"], "brought back, it waits again")

    def test_a_question_that_holds_gpt_up_is_answered_only_by_a_choice(self):
        self.ask("a", ("Pick a color",), name=q.SYNC)
        self.ask("b", ("Pick a day",))
        self.checker.poll(self.store)
        self.says("Wait a moment")
        self.checker.poll(self.store)
        self.assertEqual(self.checker.waiting(), {self.turn})
        self.assertEqual(self.both(), (["Pick a color"], ["a", "b"]), "GPT does nothing until then, so it stays unread as well")

    def test_sync_call_and_path_validation(self):
        self.ask(name=q.SYNC)
        self.assertTrue(self.checker.poll(self.store))
        self.write(type="function_call_output", call_id="a", output="cancelled")
        self.assertTrue(self.checker.poll(self.store))
        self.assertFalse(self.unread())
        self.assertIsNone(q.session_path(self.path.parent, str(self.path), str(uuid4())))
        self.assertIsNone(q.session_path(self.path.parent, str(self.path.parent.parent/self.path.name), self.tid))
