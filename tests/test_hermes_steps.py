"""What Hermes's agents did on their way to a reply, and what they are doing now, read from made-up records."""
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("APPDATA", tempfile.gettempdir())
import desktop_feeds
import hermes_steps
import way

NOW = 1_800_000_000.0
TABLES = """create table sessions(id,title,model,source,hidden,archived,parent_session_id);
    create table messages(id integer primary key,session_id,role,content,timestamp,finish_reason,active,compacted,tool_calls,tool_call_id,display_kind,_compressed_summary integer default 0);
    create table session_model_usage(session_id,model,task,first_seen,last_seen)"""


class MadeUp(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(desktop_feeds, "HERMES_DB", self.root / "state.db"))
        self.enterContext(patch.object(hermes_steps, "_told", set()))
        self.now, self.count, self.records = NOW, 0, {}
        self.record("")
        self.talk("s1")

    def record(self, profile, tables=TABLES):
        folder = self.root / "profiles" / profile if profile else self.root
        folder.mkdir(parents=True, exist_ok=True)
        self.records[profile] = c = sqlite3.connect(folder / "state.db")
        self.addCleanup(c.close)
        c.executescript("pragma synchronous=off;" + tables)
        return c

    def talk(self, sid, profile="", model="claude-fable-5-2", **more):
        row = {"source": "local", "hidden": 0, "archived": 0, "parent": None, **more}
        with self.records[profile] as c:
            c.execute("insert into sessions values(?,?,?,?,?,?,?)", (sid, "The shop", model, row["source"], row["hidden"], row["archived"], row["parent"]))
            c.execute("insert into session_model_usage values(?,?,'',?,?)", (sid, model, self.now, self.now + 1e6))

    def write(self, role, content="", seconds=1.0, sid="s1", profile="", reason=None, calls=None, answers=None, active=1, compacted=0, kind=None):
        self.now += seconds
        with self.records[profile] as c:
            return c.execute("insert into messages(session_id,role,content,timestamp,finish_reason,active,compacted,tool_calls,tool_call_id,display_kind) values(?,?,?,?,?,?,?,?,?,?)",
                             (sid, role, content, self.now, reason, active, compacted, calls and json.dumps(calls), answers, kind)).lastrowid

    def asks(self, **where):
        self.write("user", "a secret wish", **where)

    def starts(self, tool, seconds=1.0, where=None, **given):
        self.count += 1
        call = f"call-{self.count}"
        self.write("assistant", "", seconds, reason="tool_calls", calls=[{"id": call, "function": {"name": tool, "arguments": json.dumps(given)}}], **(where or {}))
        return call

    def does(self, tool, seconds=1.0, result="a secret result", where=None, **given):
        self.write("tool", result if isinstance(result, str) else json.dumps(result), seconds, answers=self.starts(tool, where=where, **given), **(where or {}))

    def says(self, sid="s1", profile="", **more):
        at = self.write("assistant", "Done", sid=sid, profile=profile, reason="stop", **more)
        return f"h:{profile}:{sid}:{at}" if profile else f"h:{sid}:{at}"

    @staticmethod
    def stages(work):
        return [(stage["kind"], stage["does"], stage["what"], stage["count"]) for stage in work["stages"]]


class Behind(MadeUp):
    def test_the_steps_behind_a_reply_are_told_with_the_model_that_took_them(self):
        self.asks()
        self.does("read_file", path="/made/up/shop.py")
        self.does("terminal", 60, command="a secret command")
        self.does("search_files", pattern="a secret pattern")
        work = hermes_steps.behind(self.says())
        self.assertEqual(self.stages(work), [("past", "read", "shop.py", 1), ("past", "run", "", 1), ("past", "look", "", 1)])
        self.assertEqual((work["model"], work["calls"], work["took"], work["stages"][1]["took"]), ("Fable 5.2", 3, 66, 60))

    def test_no_command_result_query_or_address_is_told(self):
        self.asks()
        self.does("terminal", command="a secret command")
        self.does("web_extract", urls=["https://secret.example"])
        self.does("browser_navigate", url="https://secret.example")
        self.does("delegate_task", goal="a secret task")
        self.does("memory", content="a secret")
        self.does("terminal", command="a secret command")
        self.does("skill_view", name="shopkeeping")
        told = json.dumps(hermes_steps.behind(self.says()))
        self.assertNotIn("secret", told)
        self.assertIn("shopkeeping", told)

    def test_what_failed_says_so(self):
        for result, bad in (({"exit_code": 1}, True), ({"success": False}, True), ({"error": "a secret"}, True), ({"exit_code": 0, "error": None, "success": True}, False), ({"error": False}, False), ({"error": []}, False), ({"error": ""}, False), ({"exit_code": "0"}, False), ("plain words", False), ([1], False)):
            self.asks()
            self.does("terminal", result=result)
            self.assertEqual(hermes_steps.behind(self.says())["stages"][0]["bad"], bad, result)

    def test_a_change_tells_its_file_and_its_lines(self):
        self.asks()
        self.does("patch", path="shop.py", old_string="a\nb", new_string="a\nc\nd")
        self.does("terminal")
        self.does("write_file", path="new.py", content="one\ntwo")
        found = [(stage["what"], stage["more"], stage["less"]) for stage in hermes_steps.behind(self.says())["stages"] if stage["does"] == "edit"]
        self.assertEqual(found, [("shop.py", 2, 1), ("new.py", 0, 0)], "whether the file was there before is not told")

    def test_its_own_list_makes_the_stages_also_where_it_only_sends_what_changed(self):
        self.asks()
        self.does("todo", todos=[{"id": "1", "content": "Look", "status": "in_progress"}, {"id": "2", "content": "Mend", "status": "pending"}])
        self.does("read_file", path="shop.py")
        self.does("todo", merge=True, todos=[{"id": "1", "status": "completed"}, {"id": "2", "status": "in_progress"}])
        self.does("terminal")
        work = hermes_steps.behind(self.says())
        self.assertEqual(([(stage["kind"], stage["said"], stage["count"]) for stage in work["stages"]], work["calls"]), ([("past", "Look", 1), ("past", "Mend", 1)], 2))

    def test_the_steps_behind_another_reply_are_not_among_them(self):
        keys = []
        for name in ("first.py", "second.py"):
            self.asks()
            self.does("read_file", path=name)
            keys.append(self.says())
        self.assertEqual([self.stages(hermes_steps.behind(key))[0][2] for key in keys], ["first.py", "second.py"])

    def test_what_hermes_compacted_on_the_way_counts_once_and_what_was_taken_back_does_not(self):
        self.asks()
        call = self.starts("read_file", path="shop.py")
        self.records[""].execute("update messages set active=0, compacted=1 where tool_calls is not null")
        self.write("tool", answers=call, active=0, compacted=1)
        self.write("assistant", reason="tool_calls", calls=[{"id": call, "function": {"name": "read_file", "arguments": '{"path": "shop.py"}'}}])
        self.write("tool", answers=call)
        self.write("assistant", reason="tool_calls", active=0, calls=[{"id": "undone", "function": {"name": "terminal", "arguments": "{}"}}])
        self.assertEqual(hermes_steps.behind(self.says())["calls"], 1)

    def test_tools_that_are_called_through_another_are_told_by_their_own_names(self):
        self.asks()
        call = self.starts("tool_call", calls=[{"name": "mcp__shop__find_order", "arguments": {"id": "a secret"}}, {"name": "read_file", "arguments": {"path": "/x/shop.py"}}, {"name": "process_manage", "arguments": {}}, 7, {"arguments": {}}])
        self.assertEqual(hermes_steps.Working(clock=lambda: self.now).look()[0]["work"]["calls"], 2)
        self.write("tool", "a secret", 5, answers=call)
        self.does("tool_call", calls="damaged")
        work = hermes_steps.behind(self.says())
        self.assertEqual([(stage["does"], stage["what"], stage["took"]) for stage in work["stages"]], [("use", "find order", 5), ("read", "shop.py", 5), ("use", "tool call", 1)], "one that holds none is told as itself")
        self.assertNotIn("secret", json.dumps(work))

    def test_what_it_said_on_the_way_makes_the_stages(self):
        self.asks()
        for words, tool in (("I look at the shop first. Then more.", "read_file"), ("", "search_files"), ("Now I mend it.", "patch")):
            self.count += 1
            self.write("assistant", words, reason="tool_calls", calls=[{"id": f"c{self.count}", "function": {"name": tool, "arguments": "{}"}}])
            self.write("tool", answers=f"c{self.count}")
        self.assertEqual([(stage["said"], stage["count"]) for stage in hermes_steps.behind(self.says())["stages"]], [("I look at the shop first", 2), ("Now I mend it", 1)])

    def test_what_hermes_copies_from_before_the_way_is_no_part_of_it(self):
        def says(words, at, call, tool="terminal", **given):
            with self.records[""] as c:
                c.execute("insert into messages(session_id,role,content,timestamp,finish_reason,active,compacted,tool_calls) values('s1','assistant',?,?,'tool_calls',1,0,?)",
                          (words, at, json.dumps([{"id": call, "function": {"name": tool, "arguments": json.dumps(given)}}])))
        self.asks()
        begun = self.now
        says("Old words.", begun + 1, "old")
        self.asks(seconds=300)
        says("New words.", self.now + 1, "new")
        says("Nothing to call.", self.now + 2, "empty", "tool_call", calls=[])
        says("Old words.", begun + 1, "old")
        says("Later words.", self.now + 3, "later")
        says("Nothing to call.", self.now + 2, "empty", "tool_call", calls=[])
        self.now += 5
        work = hermes_steps.behind(self.says())
        self.assertEqual(([stage["said"] for stage in work["stages"]], work["calls"]), (["New words", "Later words"], 2))
        self.assertTrue(all(stage["took"] >= 0 for stage in work["stages"]))

    def test_an_answer_that_was_taken_back_ends_no_way(self):
        self.asks()
        self.does("read_file", path="shop.py")
        self.write("assistant", "Done", reason="stop", active=0)
        self.does("terminal")
        self.assertEqual(hermes_steps.behind(self.says())["calls"], 2)

    def test_what_was_left_undone_belongs_to_no_later_reply(self):
        self.asks()
        self.does("read_file", path="abandoned.py")
        self.now += 60
        self.asks()
        self.does("read_file", path="new.py")
        work = hermes_steps.behind(self.says())
        self.assertEqual((self.stages(work), work["took"]), ([("past", "read", "new.py", 1)], 3))

    def test_what_the_user_adds_while_it_works_and_what_hermes_copies_begin_nothing_new(self):
        self.asks()
        self.does("read_file", path="first.py")
        self.write("user", "a secret hint", kind="steer")
        self.does("terminal")
        self.now -= 100
        self.write("user", "a secret wish")
        self.now += 100
        self.does("search_files")
        self.assertEqual(hermes_steps.behind(self.says())["calls"], 3)

    def test_each_agent_has_a_record_of_its_own(self):
        self.record("scout")
        self.talk("s9", "scout", model="k3")
        where = {"sid": "s9", "profile": "scout"}
        self.asks(**where)
        self.does("read_file", path="shop.py", where=where)
        work = hermes_steps.behind(self.says(**where))
        self.assertEqual((self.stages(work)[0][2], work["model"]), ("shop.py", "k3"))

    def test_with_two_models_in_that_time_none_is_named(self):
        self.asks()
        self.does("terminal")
        with self.records[""] as c:
            c.execute("insert into session_model_usage values('s1','gpt-5.5','title_generation',?,?)", (NOW, self.now))
        key = self.says()
        self.assertEqual(hermes_steps.behind(key)["model"], "Fable 5.2", "one that only found a title did not answer")
        with self.records[""] as c:
            c.execute("insert into session_model_usage values('s1','gpt-5.5','',?,?)", (NOW, self.now))
        self.assertEqual(hermes_steps.behind(key)["model"], "")

    def test_a_key_that_leads_nowhere_has_none(self):
        self.asks()
        for key in (self.says(), "h:gone:1", "h:scout:s1:1", "h:../x:s1:1", "h:s1:x", "h:s1:999", "c:x:1", ""):
            self.assertIsNone(hermes_steps.behind(key), key)

    def test_what_is_damaged_is_passed_over(self):
        self.asks()
        self.write("assistant", reason="tool_calls", calls=[7, {"id": 5}, {"id": "a", "function": {"name": 5}}, {"id": "b", "function": {"name": "read_file", "arguments": "{"}}])
        self.does("read_file", path="shop.py")
        self.assertEqual(hermes_steps.behind(self.says())["calls"], 2)


class Working(MadeUp):
    def setUp(self):
        super().setUp()
        self.working = hermes_steps.Working(clock=lambda: self.now)

    def compact(self, later, copy_answer):
        # Hermes restores protected messages at new ids, then writes a summary with role=user.
        with self.records[""] as c:
            c.execute("update messages set active=0,compacted=1")
            if copy_answer:
                c.execute("""insert into messages(session_id,role,content,timestamp,finish_reason,active,compacted)
                             select session_id,role,content,timestamp,finish_reason,1,0 from messages
                             where id<=2 order by id""")
            c.execute("""insert into messages(session_id,role,content,timestamp,active,compacted,_compressed_summary)
                         values('s1','user','Summary',?,1,0,1)""", (self.now + later,))

    def check_compaction(self, previous, counts, later):
        if previous:
            self.asks()
            self.says()
        self.asks()
        began = self.now
        for number, count in enumerate(counts):
            if number:
                self.compact(later, previous)
                self.assertEqual(self.working.look()[0]["work"]["calls"], self.count)
            for _ in range(count):
                self.does("read_file", path=f"{self.count}.py")
            work = self.working.look()[0]["work"]
            self.assertEqual([d["what"] for d in work["tools"]], [f"{i}.py" for i in range(self.count)])
            self.assertEqual(work["began"], began)
        cold = hermes_steps.Working(clock=lambda: self.now).look()[0]["work"]
        self.assertEqual(cold["calls"], sum(counts))
        self.assertEqual(hermes_steps.behind(self.says())["calls"], sum(counts))

    def test_compaction_in_first_turn_at_the_last_message_time(self):
        self.check_compaction(False, [35, 6], 0)

    def test_previous_answer_copied_during_a_turn_with_a_later_summary(self):
        self.check_compaction(True, [35, 6], 30)

    def test_two_compactions_in_one_turn(self):
        self.check_compaction(True, [35, 20, 6], 0)

    def test_compaction_between_turns_keeps_the_next_turn_separate(self):
        self.asks()
        self.says()
        self.compact(0, True)
        self.asks()
        self.does("read_file", path="single.py")
        [tool] = self.working.look()[0]["work"]["tools"]
        self.assertEqual((tool["what"], tool["batch"]), ("single.py", False))

    def test_a_summary_merged_into_a_real_message_leaves_that_message_standing(self):
        # Hermes marks the row it merges a summary into. That row can be the answer of the turn before, or a step of this one.
        self.asks()
        self.does("read_file", path="old.py")
        first = self.says()
        self.asks()
        self.does("read_file", path="one.py")
        self.does("read_file", path="two.py")
        with self.records[""] as c:
            [(answer,)] = c.execute("select max(id) from messages where finish_reason='stop'").fetchall()
            [(step,)] = c.execute("select min(id) from messages where id>? and tool_calls is not null", (answer,)).fetchall()
            c.execute("update messages set _compressed_summary=1, finish_reason=null where id=?", (step,))
            c.execute("update messages set _compressed_summary=1 where id=?", (answer,))
        self.assertEqual([d["what"] for d in self.working.look()[0]["work"]["tools"]], ["one.py", "two.py"])
        self.assertEqual(hermes_steps.behind(first)["calls"], 1)
        self.assertEqual(hermes_steps.behind(self.says())["calls"], 2)
        self.assertEqual(self.working.look(), [])

    def test_an_earlier_turn_copied_before_the_new_tools_is_not_a_new_action(self):
        self.asks()
        self.does("read_file", path="old.py")
        first = self.says()
        with self.records[""] as c:
            c.execute("update messages set active=0, compacted=1")
            c.execute("""insert into messages(session_id,role,content,timestamp,finish_reason,active,compacted,tool_calls,tool_call_id)
                         select session_id,role,content,timestamp,finish_reason,1,0,tool_calls,tool_call_id
                         from messages where id<=3 order by id""")
        self.assertEqual(self.working.look(), [])
        # The compaction summary can be newer than the messages that Hermes restores after it.
        self.write("assistant", "Summary", seconds=100)
        self.now -= 100
        self.asks()
        begun = self.now
        ref = self.starts("read_file", path="new.py")
        work = self.working.look()[0]["work"]
        self.assertEqual([d["what"] for d in work["tools"]], ["new.py"])
        self.assertEqual(work["began"], begun)
        self.write("tool", answers=ref)
        self.assertFalse(self.working.look()[0]["work"]["tools"][0]["running"])
        for key, name in [(self.says(), "new.py"), (first, "old.py")]:
            work = hermes_steps.behind(key)
            self.assertEqual((work["calls"], work["stages"][0]["what"]), (1, name))

    def test_an_earlier_clock_alone_does_not_make_an_action_a_copy(self):
        self.asks()
        self.does("read_file", path="old.py")
        self.says()
        self.now = NOW
        self.asks()
        self.does("read_file", path="new.py")
        self.assertEqual([d["what"] for d in self.working.look()[0]["work"]["tools"]], ["new.py"])

    def test_each_desktop_agent_keeps_its_own_live_calls_even_with_the_same_ids(self):
        for profile in ("", "scout", "tailor"):
            if profile:
                self.record(profile)
                self.talk("s1", profile, source="gui")
            self.asks(profile=profile)
            name = (profile or "default") + ".py"
            self.write("assistant", profile=profile, reason="tool_calls", calls=[
                {"id": "one", "function": {"name": "read_file", "arguments": {"path": "/secret/" + name}}}])
        self.write("tool", '{"exit_code":1}', profile="scout", answers="one")
        found = {one["thread"]: one["work"] for one in self.working.look()}
        self.assertEqual(set(found), {"s1", "scout/s1", "tailor/s1"})
        for thread, name, running in (("s1", "default.py", True), ("scout/s1", "scout.py", False), ("tailor/s1", "tailor.py", True)):
            [stage] = found[thread]["stages"]
            self.assertEqual((stage["kind"], stage["does"]), ("here", "work"))
            [tool] = stage["deeds"]
            self.assertEqual((tool["what"], tool["running"], tool["bad"]), (name, running, not running))
            self.assertEqual(found[thread]["tools"], [tool])
        self.assertNotIn("secret", json.dumps(found))
        self.says(profile="scout")
        self.assertEqual({one["thread"] for one in self.working.look()}, {"s1", "tailor/s1"})

    def test_recent_reads_and_whole_turn_stay_individual_until_the_answer(self):
        self.asks()
        for name in ("first", "second", "third", "fourth"):
            self.does("read_file", path=f"/secret/{name}.py")
        key = self.starts("read_file", path="/secret/last.py")
        work = self.working.look()[0]["work"]
        [here] = work["stages"]
        self.assertEqual([d["what"] for d in here["deeds"]], ["third.py", "fourth.py", "last.py"])
        self.assertEqual([d["what"] for d in work["tools"]], ["first.py", "second.py", "third.py", "fourth.py", "last.py"])
        self.assertEqual([d["running"] for d in here["deeds"]], [False, False, True])
        self.assertNotIn("secret", json.dumps(work))
        self.write("tool", answers=key)
        done = hermes_steps.behind(self.says())
        self.assertEqual(self.stages(done), [("past", "read", "", 5)])
        self.assertNotIn("tools", done)

    def test_todo_and_actions_in_one_message_keep_their_stage_and_independent_results(self):
        self.asks()
        self.does("todo", todos=[{"id": "1", "content": "Read", "status": "in_progress"}])
        self.does("read_file", path="first.py")
        self.write("assistant", reason="tool_calls", calls=[
            {"id": "edit", "function": {"name": "patch", "arguments": {"path": "shop.py", "old_string": "old", "new_string": "new"}}},
            {"id": "plan", "function": {"name": "todo", "arguments": {"merge": True, "todos": [
                {"id": "1", "status": "completed"}, {"id": "2", "content": "Fix", "status": "in_progress"}]}}},
            {"id": "test", "function": {"name": "terminal", "arguments": {"command": "python3 -m unittest secret"}}}])
        self.write("tool", '{"exit_code":1}', 3, answers="test")
        work = self.working.look()[0]["work"]
        first, second = work["stages"]
        self.assertEqual((first["count"], first["deeds"], second["said"]), (1, [], "Fix"))
        self.assertEqual([(d["what"], d["running"], d["bad"], d["took"]) for d in second["deeds"]],
                         [("shop.py", True, False, 0), ("Python · unittest", False, True, 3)])
        self.assertNotIn("secret", json.dumps(work))
        self.write("tool", '{"success":true}', 2, answers="edit")
        self.does("todo", merge=True, todos=[{"id": "2", "status": "completed"}])
        work = self.working.look()[0]["work"]
        self.assertEqual([(s["said"], s["deeds"]) for s in work["stages"]], [("Read", []), ("Fix", [])])
        self.assertEqual((work["calls"], work["tools"][1]["took"]), (3, 5))
        self.does("read_file", path="extra.py")
        self.assertEqual([d["what"] for d in self.working.look()[0]["work"]["stages"][-1]["deeds"]], ["extra.py"])

    def test_wrapped_calls_survive_compaction_and_finish_with_their_wrapper(self):
        self.asks()
        calls = [{"id": "batch", "function": {"name": "tool_call", "arguments": {"calls": [
            {"name": "read_file", "arguments": {"path": "one.py"}}, {"name": "read_file", "arguments": {"path": "two.py"}},
            {"name": "mcp__shop__find_item", "arguments": {"id": "secret"}}]}}}]
        self.write("assistant", "Check the order. More.", calls=calls, reason="tool_calls", active=0, compacted=1)
        self.write("assistant", "Check the order. More.", calls=calls, reason="tool_calls")
        work = self.working.look()[0]["work"]
        [here] = work["stages"]
        self.assertEqual((here["said"], work["calls"]), ("Check the order", 3))
        self.assertEqual([d["what"] for d in here["deeds"]], ["one.py", "two.py", "find item"])
        self.assertTrue(all(d["running"] for d in work["tools"]))
        self.write("tool", "secret", answers="batch")
        after = self.working.look()[0]["work"]
        self.assertEqual([d["running"] for d in after["tools"]], [False, False, False])
        self.assertNotIn("secret", json.dumps(after))

    def test_a_shared_result_names_only_the_failed_slot_and_keeps_private_fields_out(self):
        self.asks()
        ref = self.starts("tool_call", calls=[{"name": "mcp__shop__cart"}, None, {"name": "mcp__shop__items"}])
        self.write("tool", json.dumps({"total_count": 3, "error_count": 2, "results": [
            {"index": 0, "response": "secret"}, {"index": 1, "error": {"message": "secret"}},
            {"index": 2, "error": {"message": "secret"}}]}), seconds=6, answers=ref)
        work = self.working.look()[0]["work"]
        self.assertEqual([(d["what"], d["bad"], d["batch"], d["took"]) for d in work["tools"]],
                         [("cart", False, True, 6), ("items", True, True, 6)])
        self.assertNotIn("secret", json.dumps(work))

    def test_a_question_waits_only_for_its_matching_result(self):
        self.asks()
        ref = self.starts("clarify", question="secret")
        self.does("terminal", command="unknown secret")
        work = self.working.look()[0]["work"]
        self.assertTrue(work["waits"])
        self.assertEqual([d["running"] for d in work["tools"]], [True, False])
        self.assertNotIn("secret", json.dumps(work))
        self.write("tool", answers=ref)
        self.assertFalse(self.working.look()[0]["work"]["waits"])

    def test_who_is_at_work_is_told_with_what_it_does(self):
        self.asks()
        self.assertEqual(self.working.look(), [])
        self.starts("read_file", path="shop.py")
        [one] = self.working.look()
        self.assertEqual((one["id"], one["app"], one["thread"], one["title"], one["at"]), ("live:s1", "hermes", "s1", "The shop", self.now))
        self.assertEqual((one["work"]["model"], self.stages(one["work"])), ("Fable 5.2", [("here", "work", "", 0)]))
        [tool] = one["work"]["stages"][0]["deeds"]
        self.assertEqual((tool["does"], tool["what"], tool["count"], tool["running"]), ("read", "shop.py", 1, True))

    def test_once_it_has_answered_or_was_stopped_it_is_at_work_no_longer(self):
        for reason in ("stop", "interrupted"):
            self.asks()
            self.does("terminal")
            self.assertEqual(len(self.working.look()), 1)
            self.write("assistant", "Done", reason=reason)
            self.assertEqual(self.working.look(), [], reason)

    def test_a_question_to_the_user_is_waited_for(self):
        self.asks()
        self.starts("clarify", question="a secret question")
        self.now += way.DAY - 10
        [one] = hermes_steps.Working(clock=lambda: self.now).look()
        self.assertTrue(one["work"]["waits"])
        self.assertNotIn("secret", json.dumps(one))

    def test_a_question_that_was_left_behind_is_waited_for_no_longer(self):
        self.asks()
        self.starts("clarify")
        self.assertTrue(self.working.look()[0]["work"]["waits"])
        self.now += 300
        self.asks()
        self.does("terminal")
        for working in (self.working, hermes_steps.Working(clock=lambda: self.now)):
            [one] = working.look()
            self.assertEqual((one["work"]["waits"], one["work"]["calls"]), (False, 1))

    def test_only_what_is_new_is_read_and_what_was_taken_back_is_not_kept(self):
        self.asks()
        self.does("read_file", path="first.py")
        self.working.look()
        with self.records[""] as c:
            c.execute("update messages set tool_calls='[]' where tool_calls is not null")
        self.does("terminal")
        self.assertEqual(self.working.look()[0]["work"]["calls"], 2)
        with self.records[""] as c:
            c.execute("update messages set active=0 where tool_calls='[]'")
        self.does("search_files")
        work = self.working.look()[0]["work"]
        self.assertEqual([(d["does"], d["what"], d["count"], d["running"]) for d in work["tools"]],
                         [("run", "", 1, False), ("look", "", 1, False)])
        self.assertEqual(work["stages"][0]["deeds"], work["tools"])

    def test_an_answer_that_was_taken_back_sets_nobody_to_work_until_something_is_done_again(self):
        self.asks()
        self.does("read_file", path="shop.py")
        self.write("assistant", "Done", reason="stop", active=0)
        self.assertEqual(self.working.look(), [])
        self.does("terminal")
        self.assertEqual(self.working.look()[0]["work"]["calls"], 2)

    def test_while_hermes_holds_its_record_what_was_known_stands(self):
        self.asks()
        self.starts("terminal")
        first = self.working.look()
        self.starts("terminal")
        busy = sqlite3.OperationalError("database is locked")
        busy.sqlite_errorcode = sqlite3.SQLITE_BUSY
        with patch.object(hermes_steps, "db", side_effect=busy):
            self.assertEqual(self.working.look(), first)
        self.assertEqual(self.working.look()[0]["work"]["calls"], 2)

    def test_one_that_was_closed_in_the_middle_is_not_at_work_for_good(self):
        self.asks()
        self.starts("terminal")
        self.assertEqual(len(self.working.look()), 1)
        self.now += way.LONG + 1
        self.assertEqual(self.working.look(), [])

    def test_only_conversations_whose_replies_are_shown_are_told(self):
        for sid, more in (("s2", {"source": "cron"}), ("s3", {"hidden": 1}), ("s4", {"archived": 1}), ("s5", {"parent": "s1"})):
            self.talk(sid, **more)
            self.asks(sid=sid)
            self.starts("terminal", where={"sid": sid})
        self.assertEqual(self.working.look(), [])

    def test_a_record_in_which_nothing_was_written_is_not_opened(self):
        self.asks()
        self.starts("terminal")
        first = self.working.look()
        with patch.object(hermes_steps, "db", side_effect=AssertionError("opened")):
            self.assertEqual(self.working.look(), first)

    def test_an_agent_whose_record_cannot_be_read_does_not_silence_the_others(self):
        self.record("old", "create table messages(id integer primary key,session_id); create table sessions(id)")
        self.record("scout")
        self.talk("s9", "scout")
        where = {"sid": "s9", "profile": "scout"}
        self.asks(**where)
        self.starts("terminal", where=where)
        with self.assertLogs(level="WARNING"):
            found = self.working.look()
        self.assertEqual([one["thread"] for one in found], ["scout/s9"])


if __name__ == "__main__":
    unittest.main()
