"""What Antigravity did on its way to a reply, and what it is doing now, read from made-up logs."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("APPDATA", tempfile.gettempdir())
import antigravity_steps
import feeds
import way

NOW = 1_800_000_000.0
IDLE, RUNNING = "CASCADE_RUN_STATUS_IDLE", "CASCADE_RUN_STATUS_RUNNING"
WRAPPER = ("The following is a <SYSTEM_MESSAGE> not actually sent by the user. "
           "It is provided by the system as important information to pay attention to.\n\n<SYSTEM_MESSAGE>\n")


class MadeUp(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(feeds, "AG", self.root / "conversation_summaries.db"))
        self.list = sqlite3.connect(feeds.AG)
        self.addCleanup(self.list.close)
        self.list.execute("pragma synchronous=off")
        self.list.execute("create table conversation_summaries(conversation_id primary key,title,status,not_fully_idle,killed,nesting_depth)")
        self.talk, self.now, self.index = str(uuid4()), NOW, 0
        self.log = self.root / "brain" / self.talk / ".system_generated" / "logs" / "transcript.jsonl"
        self.log.parent.mkdir(parents=True)
        self.is_at(RUNNING)

    def is_at(self, status, talk=None, **more):
        row = {"not_fully_idle": int(status != IDLE), "killed": 0, "nesting_depth": 0, **more}
        with self.list:
            self.list.execute("insert or replace into conversation_summaries values(?,?,?,?,?,?)",
                              (talk or self.talk, "The shop", status, row["not_fully_idle"], row["killed"], row["nesting_depth"]))

    def write(self, kind, seconds=1.0, **entry):
        self.now += seconds
        when = datetime.fromtimestamp(self.now, timezone.utc).isoformat().replace("+00:00", "Z")
        with self.log.open("a", encoding="utf8") as file:
            file.write(json.dumps({"step_index": self.index, "type": kind, "status": "DONE", "created_at": when, **entry}) + "\n")
        self.index += 1
        return when

    def asks(self):
        """What the user wrote, and the key of the reply to it. The app's list has the moment a little more exactly than the log."""
        self.write("USER_INPUT", content="a secret wish")
        return f"a:{self.talk}:" + datetime.fromtimestamp(self.now + .4, timezone.utc).isoformat(sep=" ")

    def calls(self, *tools, seconds=1.0, **more):
        self.write("PLANNER_RESPONSE", seconds, thinking="a secret thought", model="gemini-4-carbon-high",
                   tool_calls=[{"name": name, "args": {key: json.dumps(value) for key, value in given.items()}} for name, given in tools], **more)

    def results(self, count=1, seconds=1.0, **more):
        for _ in range(count):
            self.write("GENERIC", seconds, content="a secret result", **more)

    def does(self, name, **given):
        self.calls((name, given))
        self.results()

    def says(self):
        self.write("PLANNER_RESPONSE", content="Done", model="gemini-4-carbon-high")

    @staticmethod
    def stages(work):
        return [(stage["kind"], stage["does"], stage["what"], stage["count"]) for stage in work["stages"]]


class Behind(MadeUp):
    def test_the_steps_behind_a_reply_are_told_with_the_model_that_took_them(self):
        key = self.asks()
        self.does("read_file", Path="/made/up/shop.py", StartLine=1)
        self.calls(("run_command", {"CommandLine": "a secret command", "toolSummary": "Run the tests"}))
        self.results()
        self.write("PLANNER_RESPONSE", 30, content="Done", model="gemini-4-carbon-high")
        work = antigravity_steps.behind(key)
        self.assertEqual(self.stages(work), [("past", "read", "shop.py", 1), ("past", "run", "Run the tests", 1)])
        self.assertEqual((work["model"], work["calls"], work["took"], work["stages"][1]["took"]), ("Gemini 4 Carbon High", 2, 34, 30))

    def test_no_command_result_thought_or_query_is_told(self):
        key = self.asks()
        self.does("run_command", CommandLine="a secret command", toolSummary="Run the tests")
        self.does("search_web", query="a secret query", domain="secret.example")
        self.does("call_mcp_tool", ServerName="shop", ToolName="fetch_order", Arguments={"id": "secret"})
        self.does("invoke_subagent", Role="Researcher", Prompt="a secret task")
        self.does("send_message", Recipient="secret", Message="secret")
        self.says()
        told = json.dumps(antigravity_steps.behind(key))
        self.assertNotIn("secret", told)
        for word in ("Run the tests", "fetch order", "Researcher", "send message"):
            self.assertIn(word, told)

    def test_each_result_goes_to_its_own_call(self):
        key = self.asks()
        self.calls(("read_file", {"Path": "a.py"}), ("run_command", {"toolSummary": "Build"}), ("run_command", {"toolSummary": "Test"}))
        self.results()
        self.results(status="ERROR", error="secret")
        self.results(exit_code=1)
        self.says()
        self.assertEqual([stage["bad"] for stage in antigravity_steps.behind(key)["stages"]], [False, True, True])

    def test_a_change_tells_its_lines_only_where_the_log_holds_all_of_it(self):
        key = self.asks()
        self.does("edit_file", Path="shop.py", Edits=[{"Target": "a\nb", "Replacement": "a\nc\nd"}])
        self.does("manage_task", Action="list")
        self.does("run_command", toolSummary="Test")
        self.does("write_file", Path="new.py", Content="one\ntwo", Overwrite=False)
        self.does("run_command", toolSummary="Test")
        self.calls(("write_file", {"Path": "cut.py", "Overwrite": False, "Content": "one\ntwo"}), truncated_fields=["tool_calls"])
        self.results()
        self.says()
        found = [(stage["what"], stage["more"], stage["less"]) for stage in antigravity_steps.behind(key)["stages"] if stage["does"] == "edit"]
        self.assertEqual(found, [("shop.py", 2, 1), ("new.py", 2, 0), ("cut.py", 0, 0)])

    def test_its_own_list_makes_the_stages(self):
        key = self.asks()
        self.does("update_steps", steps=[{"title": "Look", "status": "in_progress"}, {"title": "Mend", "status": "pending"}])
        self.does("read_file", Path="shop.py")
        self.does("update_steps", steps=[{"title": "Look", "status": "done"}, {"title": "Mend", "status": "in_progress"}])
        self.does("edit_file", Path="shop.py", Target="a", Replacement="b")
        self.says()
        work = antigravity_steps.behind(key)
        self.assertEqual(([(stage["kind"], stage["said"], stage["count"]) for stage in work["stages"]], work["calls"]), ([("past", "Look", 1), ("past", "Mend", 1)], 2))

    def test_the_steps_behind_another_reply_are_not_among_them(self):
        keys = []
        for name in ("first.py", "second.py"):
            keys.append(self.asks())
            self.does("read_file", Path=name)
            self.says()
            self.now += 60
        self.assertEqual([self.stages(antigravity_steps.behind(key))[0][2] for key in keys], ["first.py", "second.py"])

    def test_the_reply_to_nothing_the_user_wrote_goes_by_the_place_it_has(self):
        self.does("read_file", Path="shop.py")
        self.says()
        self.assertEqual(self.stages(antigravity_steps.behind(f"a:{self.talk}:{self.index - 1}")), [("past", "read", "shop.py", 1)])

    def test_of_two_such_replies_the_later_has_only_its_own_steps(self):
        for name in ("first.py", "second.py"):
            self.does("read_file", Path=name)
            self.write("PLANNER_RESPONSE", 0, content="")
            self.says()
            self.now += 3600
        work = antigravity_steps.behind(f"a:{self.talk}:{self.index - 1}")
        self.assertEqual((self.stages(work), work["took"]), ([("past", "read", "second.py", 1)], 2))

    def test_of_two_messages_right_after_each_other_the_reply_answers_the_later(self):
        self.asks()
        self.now -= .2
        key = self.asks()
        self.does("read_file", Path="shop.py")
        self.says()
        self.assertEqual(self.stages(antigravity_steps.behind(key)), [("past", "read", "shop.py", 1)])

    def test_a_moment_that_is_not_quite_the_same_is_another_one(self):
        self.asks()
        self.does("read_file", Path="shop.py")
        self.says()
        other = datetime.fromtimestamp(NOW + 1 + antigravity_steps.SAME + .5, timezone.utc).isoformat(sep=" ")
        self.assertIsNone(antigravity_steps.behind(f"a:{self.talk}:{other}"))

    def test_a_key_that_leads_nowhere_has_none(self):
        key = self.asks()
        self.says()
        for other in (key, f"a:{uuid4()}:5", f"a:{self.talk}:yesterday", f"a:{self.talk}:2020-01-01 00:00:00+00:00", "a:../../x:5", "g:x", ""):
            self.assertIsNone(antigravity_steps.behind(other), other)

    def test_what_is_damaged_is_passed_over(self):
        key = self.asks()
        with self.log.open("a") as file:
            file.write('{"type": "PLANNER_RESPONSE"\n[7]\n"USER_INPUT"\n')
        self.write("PLANNER_RESPONSE", tool_calls=[7, {"name": 5}, {"name": "read_file", "args": 5}, {"name": "read_file", "args": {"Path": "\"cut"}}])
        self.does("read_file", Path="shop.py")
        self.says()
        self.assertEqual(antigravity_steps.behind(key)["calls"], 3)


class Working(MadeUp):
    def work(self):
        return self.working.look()[0]["work"]

    def test_no_old_tools_move_to_a_gap_or_to_the_end_of_a_plan(self):
        self.asks()
        self.does("read_file", Path="before.py")
        self.does("update_steps", steps=[{"title": "Look", "status": "in_progress"}])
        self.does("read_file", Path="first.py")
        self.does("update_steps", steps=[{"title": "Look", "status": "done"}, {"title": "Fix", "status": "pending"}])
        self.assertEqual([(s["said"], s["kind"], s["deeds"]) for s in self.work()["stages"]],
                         [("Look", "here", []), ("Fix", "ahead", [])])
        self.does("read_file", Path="between.py")
        stages = self.work()["stages"]
        self.assertEqual([s["kind"] for s in stages], ["past", "here", "ahead"])
        self.assertEqual([d["what"] for d in stages[1]["deeds"]], ["between.py"])
        self.does("update_steps", steps=[{"title": "Look", "status": "done"}, {"title": "Fix", "status": "in_progress"}])
        self.does("read_file", Path="last.py")
        self.does("update_steps", steps=[{"title": "Look", "status": "done"}, {"title": "Fix", "status": "done"}])
        self.assertEqual([(s["said"], s["kind"], s["deeds"]) for s in self.work()["stages"]],
                         [("Look", "past", []), ("Fix", "here", [])])
        self.does("read_file", Path="after.py")
        self.assertEqual([d["what"] for d in self.work()["stages"][-1]["deeds"]], ["after.py"])
        self.assertEqual(len(self.work()["tools"]), 5)

    def test_the_plan_applies_to_the_whole_batch_but_results_keep_their_order(self):
        key = self.asks()
        self.does("update_steps", steps=[{"title": "Look", "status": "in_progress"}])
        self.does("read_file", Path="first.py")
        self.calls(("read_file", {"Path": "mend.py"}),
                   ("update_steps", {"steps": [{"title": "Look", "status": "done"}, {"title": "Fix", "status": "in_progress"}]}),
                   ("read_file", {"Path": "test.py"}))
        self.results(status="ERROR")
        self.results(2)
        self.assertEqual([(d["what"], d["bad"]) for d in self.work()["stages"][1]["deeds"]], [("mend.py", True), ("test.py", False)])
        self.says()
        self.assertEqual([s["count"] for s in antigravity_steps.behind(key)["stages"]], [1, 2])

    def test_skipped_and_failed_plan_entries_are_terminal_and_distinct(self):
        key = self.asks()
        self.does("update_steps", steps=[{"title": name, "status": name} for name in ("skipped", "failed", "in_progress")])
        self.does("read_file", Path="cart.py")
        for work in (self.work(), antigravity_steps.behind(key)):
            first, second, _ = work["stages"]
            self.assertEqual([first["kind"], second["kind"]], ["past", "past"])
            self.assertTrue(first["skipped"])
            self.assertTrue(second["bad"])

    def test_each_result_has_its_own_clock_before_the_next_response(self):
        key = self.asks()
        self.calls(("read_file", {"Path": "quick.py"}), ("run_command", {"toolSummary": "Build"}))
        for elapsed in (.125, 11):
            end = datetime.fromtimestamp(self.now + elapsed, timezone.utc).isoformat()
            self.write("GENERIC", 0, content=f"Created At: {datetime.fromtimestamp(self.now, timezone.utc).isoformat()}\nCompleted At: {end}\nsecret")
        self.assertEqual([d["took"] for d in self.work()["tools"]], [.125, 11])
        self.now += 40
        self.says()
        self.assertEqual([s["took"] for s in antigravity_steps.behind(key)["stages"]], [.125, 11])

    def test_background_commands_wait_for_their_own_completion_even_across_batches(self):
        key = self.asks()
        self.calls(("run_command", {"toolSummary": "Test"}), ("run_command", {"toolSummary": "Build"}))
        for task in ("task-a", "task-b"):
            self.write("GENERIC", 0, status="RUNNING", content=f"Tool is running as a background task with task id: {task}")
        def message(sender, body, seconds=1):
            end = datetime.fromtimestamp(self.now + seconds, timezone.utc).isoformat()
            self.write("SYSTEM_MESSAGE", seconds, content=f"[Message] timestamp={end} sender={sender} recipient=agent content={body}")
        self.does("read_file", Path="cart.py")
        message("task-a", "Background command is still running after 3 seconds")
        message("task-b", 'Task id "task-a" finished with result:\nCommand exited with code 0.')
        self.assertEqual([d["running"] for d in self.work()["tools"]], [True, True, False])
        message("task-b", 'Task id "task-b" finished with result:\nCommand exited with code 0.\nsecret')
        self.assertEqual([d["running"] for d in self.work()["tools"]], [True, False, False])
        message("task-a", 'Task id "task-a" finished with result:\nCommand exited with code 3.\nsecret', 4)
        work = self.work()
        self.assertEqual([(d["running"], d["bad"], d["took"]) for d in work["tools"][:2]], [(False, True, 9), (False, False, 5)])
        self.assertNotIn("task-a", json.dumps(work))
        self.assertNotIn("secret", json.dumps(work))
        self.says()
        self.assertEqual([s["bad"] for s in antigravity_steps.behind(key)["stages"][:2]], [True, False])

    def background_pair(self):
        key = self.asks()
        self.calls(("run_command", {"toolSummary": "Test"}), ("run_command", {"toolSummary": "Build"}))
        tasks = [f"00000000-0000-0000-0000-000000000000/task-{n}" for n in (7, 8)]
        for task in tasks:
            self.write("GENERIC", 0, status="RUNNING", content=f"Tool is running as a background task with task id: {task}\n")
        return key, *tasks

    def notice(self, sender, body, seconds=1, wrapper=WRAPPER):
        end = datetime.fromtimestamp(self.now + seconds, timezone.utc).isoformat().replace("+00:00", "Z")
        self.write("SYSTEM_MESSAGE", seconds, content=f"{wrapper}[Message] timestamp={end} sender={sender} priority=MESSAGE_PRIORITY_HIGH content={body}")

    def test_wrapped_exits_with_the_same_session_prefix_finish_separately_in_reverse_order(self):
        self.now = feeds.stamp("2026-12-30T07:59:58Z")
        key, first, second = self.background_pair()
        self.notice(second, f'Task id "{second}" finished with result:\nDuration: 2s\nCommand exited with code 0.', 2)
        self.assertEqual([(d["running"], d["took"]) for d in self.work()["tools"]], [(True, 0), (False, 2)])
        self.notice(first, f'Task id "{first}" finished with result:\nDuration: 5s\nCommand exited with code 1.', 3)
        work = self.work()
        self.assertEqual([(d["running"], d["bad"], d["took"]) for d in work["tools"]], [(False, True, 5), (False, False, 2)])
        self.assertEqual([d["exitCode"] for d in work["tools"]], [1, 0])
        self.assertNotIn("task-", json.dumps(work))
        self.says()
        self.assertEqual([(s["bad"], s["took"], s["exitCode"]) for s in antigravity_steps.behind(key)["stages"]], [(True, 5, 1), (False, 2, 0)])

    def test_unnamed_background_commands_keep_their_individual_exit_status(self):
        key = self.asks()
        self.calls(("run_command", {}), ("run_command", {}))
        for task in ("job-1", "job-2"):
            self.write("GENERIC", 0, status="RUNNING", content=f"Tool is running as a background task with task id: {task}")
        for task, code in (("job-1", 2), ("job-2", 0)):
            self.notice(task, f'Task id "{task}" finished with result:\nCommand exited with code {code}.')
        self.says()
        self.assertEqual([s["exitCode"] for s in antigravity_steps.behind(key)["stages"]], [2, 0])

    def test_wrapped_cancellation_does_not_finish_a_sibling_or_accept_a_second_result(self):
        key, first, second = self.background_pair()
        self.notice(second, f'Task id "{first}" was canceled')
        self.notice(first, f'Task id "{first}" was canceled', wrapper="command output\n<SYSTEM_MESSAGE>\n")
        self.notice(first, f'Task id "{first}" was canceled', wrapper=WRAPPER + "[Message] timestamp=old sender=other content=output\n")
        self.notice(first, "[Notice] All your background tasks have been stopped")
        self.assertEqual([d["running"] for d in self.work()["tools"]], [True, True])
        self.notice(first, f'Task id "{first}" was canceled', wrapper=WRAPPER.replace("\n", "\r\n"))
        self.notice(first, f'Task id "{first}" finished with result:\nCommand exited with code 0.')
        a, b = self.work()["tools"]
        self.assertEqual((a["running"], a["termination"], a["took"], b["running"]), (False, "canceled", 5, True))
        self.notice(second, f'Task id "{second}" finished with result:\nCommand exited with code 0.')
        self.says()
        self.assertEqual(antigravity_steps.behind(key)["stages"][0]["termination"], "canceled")

    def test_stop_all_only_ends_background_work_in_the_current_turn(self):
        for extra in ("", "subagents and "):
            with self.subTest(extra=extra):
                self.background_pair()
                self.calls(("read_file", {"Path": "cart.py"}))
                self.notice("system", f"[Notice] All your {extra}background tasks have been stopped.")
                tools = self.work()["tools"]
                self.assertEqual([d["running"] for d in tools], [False, False, True])
                self.assertEqual([d.get("termination") for d in tools], ["stopped", "stopped", None])
                self.results()
                self.assertFalse(self.work()["tools"][-1]["running"])

    def test_a_new_file_and_an_append_count_lines_but_an_overwrite_does_not(self):
        self.asks()
        for args in ({}, {"Append": True}, {"Overwrite": True}):
            self.does("write_file", Path="cart.py", Content="a\nb\nc\nd\n", **args)
        self.assertEqual([d["more"] for d in self.work()["tools"]], [4, 4, 0])

    def test_only_result_headers_supply_times_and_only_exit_notices_end_background_work(self):
        self.asks()
        self.calls(("run_command", {"toolSummary": "Build", "IsDaemon": False}), ("read_file", {"Path": "cart.py"}))
        self.write("GENERIC", 0, status="RUNNING", content="Created At: ...\nTool is running as a background task with task id: abc-1.")
        self.write("GENERIC", 0, content="output\nCompleted At: 2099-02-01T00:00:00Z")
        self.calls(("run_command", {"toolSummary": "Serve", "IsDaemon": True}), seconds=2)
        self.write("GENERIC", 0, status="RUNNING", content="Tool is running as a background task with task id: daemon")
        self.assertEqual([d["running"] for d in self.work()["tools"]], [True, False, False])
        self.assertEqual(self.work()["tools"][1]["took"], 2)
        self.write("SYSTEM_MESSAGE", content='[Message] timestamp=2027-01-15T08:00:05Z sender=abc-1 content=Task id "abc-1" finished with result: Command exited with code 2.')
        self.assertTrue(self.work()["tools"][0]["bad"])

    def test_a_question_keeps_the_ring_waiting_only_until_its_answer(self):
        self.asks()
        self.calls(("ask_question", {"Question": "secret"}))
        self.now += way.LONG + 1
        self.assertTrue(self.work()["waits"])
        self.assertEqual(self.work()["tools"][0]["does"], "wait")
        self.assertNotIn("secret", json.dumps(self.work()))
        self.results()
        self.assertFalse(self.work()["waits"])

    def actions(self, work):
        [here] = work["stages"]
        self.assertEqual((here["kind"], here["does"]), ("here", "work"))
        return [(d["running"], d["does"], d["what"], d["count"]) for d in here["deeds"]]

    def setUp(self):
        super().setUp()
        self.working = antigravity_steps.Working(clock=lambda: self.now)

    def test_even_a_single_action_without_a_plan_has_its_own_line(self):
        key = self.asks()
        self.calls(("read_file", {"Path": "/secret/shop.py"}))
        [stage] = self.working.look()[0]["work"]["stages"]
        self.assertEqual([(d["what"], d["running"]) for d in stage["deeds"]], [("shop.py", True)])
        self.results(status="ERROR")
        failed = self.working.look()[0]["work"]["tools"][0]
        self.assertTrue(failed["bad"])
        self.assertFalse(failed["running"])
        self.calls(("read_file", {"Path": "a.py"}), ("read_file", {"Path": "b.py"}))
        work = self.working.look()[0]["work"]
        self.assertEqual([(d["what"], d["running"], d["bad"]) for d in work["stages"][0]["deeds"]],
                         [("shop.py", False, True), ("a.py", True, False), ("b.py", True, False)])
        self.assertNotIn("secret", json.dumps(work))
        self.assertNotIn("tools", antigravity_steps.behind(key))

    def test_the_active_plan_keeps_its_own_calls_and_other_calls_stay_accessible(self):
        self.asks()
        self.does("read_file", Path="first.py")
        self.does("update_steps", steps=[{"title": "Test", "status": "in_progress"}, {"title": "Send"}])
        self.does("read_file", Path="next.py")
        self.calls(("read_file", {"Path": "last.py"}))
        work = self.working.look()[0]["work"]
        self.assertEqual([s["kind"] for s in work["stages"]], ["here", "ahead"])
        self.assertEqual([d["what"] for d in work["stages"][0]["deeds"]], ["next.py", "last.py"])
        self.assertEqual([d["what"] for d in work["tools"]], ["first.py", "next.py", "last.py"])

    def test_who_is_at_work_is_told_with_what_it_does(self):
        self.asks()
        self.assertEqual(self.working.look(), [])
        self.calls(("run_command", {"toolSummary": "Run the tests"}))
        [one] = self.working.look()
        self.assertEqual((one["id"], one["app"], one["thread"], one["title"], one["at"]), ("live:" + self.talk, "ag", self.talk, "The shop", self.now))
        self.assertEqual((one["work"]["model"], self.actions(one["work"])), ("Gemini 4 Carbon High", [(True, "run", "Run the tests", 1)]))
        self.results()
        self.does("read_file", Path="shop.py")
        self.assertEqual(self.actions(self.working.look()[0]["work"]), [(False, "run", "Run the tests", 1), (False, "read", "shop.py", 1)])

    def test_once_it_is_idle_it_is_at_work_no_longer(self):
        self.asks()
        self.does("read_file", Path="shop.py")
        self.assertEqual(len(self.working.look()), 1)
        self.is_at(IDLE)
        self.assertEqual(self.working.look(), [])

    def test_a_helper_and_one_that_was_killed_are_not_told(self):
        self.asks()
        self.does("read_file", Path="shop.py")
        for more in ({"nesting_depth": 1}, {"killed": 1}):
            self.is_at(RUNNING, **more)
            self.assertEqual(self.working.look(), [], more)

    def test_one_that_never_became_idle_is_not_at_work_for_good(self):
        self.asks()
        self.does("read_file", Path="shop.py")
        self.now += way.QUIET + 1
        self.assertEqual(self.working.look(), [])

    def test_while_a_step_is_under_way_it_is_waited_for_longer(self):
        self.asks()
        self.calls(("run_command", {"toolSummary": "Build"}))
        self.now += way.LONG
        self.assertEqual(len(self.working.look()), 1)

    def test_what_the_user_writes_begins_a_new_way(self):
        self.asks()
        self.does("read_file", Path="first.py")
        self.working.look()
        self.asks()
        self.does("read_file", Path="second.py")
        self.assertEqual(self.actions(self.working.look()[0]["work"]), [(False, "read", "second.py", 1)])

    def test_a_panel_opened_meanwhile_finds_the_way_from_its_beginning(self):
        self.asks()
        self.does("read_file", Path="first.py")
        self.says()
        self.asks()
        self.does("read_file", Path="second.py")
        self.does("search_web")
        self.assertEqual([stage[2] for stage in self.actions(self.working.look()[0]["work"])], ["second.py", ""])

    def test_a_line_still_being_written_is_left_for_the_next_look(self):
        self.asks()
        self.does("read_file", Path="first.py")
        whole = self.log.read_bytes()
        self.does("read_file", Path="second.py")
        after = self.log.read_bytes()
        self.log.write_bytes(after[:len(whole) + 20])
        self.assertEqual(self.working.look()[0]["work"]["calls"], 1)
        self.log.write_bytes(after)
        self.assertEqual(self.working.look()[0]["work"]["calls"], 2)

    def test_a_log_that_is_not_there_is_not_followed(self):
        self.asks()
        self.does("read_file", Path="shop.py")
        self.log.unlink()
        self.assertEqual(self.working.look(), [])

    @unittest.skipIf(os.name == "nt", "a link takes leave of its own on Windows")
    def test_a_link_is_not_followed_wherever_it_stands(self):
        key = self.asks()
        self.does("read_file", Path="shop.py")
        folder = self.root / "brain" / self.talk
        for place in (self.log, self.log.parent, folder):
            with self.subTest(place.name):
                away = self.root / "elsewhere"
                place.rename(away)
                place.symlink_to(away)
                self.assertEqual((self.working.look(), antigravity_steps.behind(key)), ([], None))
                place.unlink()
                away.rename(place)
        self.assertEqual(len(self.working.look()), 1)

    def test_a_log_that_was_written_anew_is_read_from_its_beginning(self):
        self.asks()
        for _ in range(5):
            self.does("read_file", Path="first.py")
        self.working.look()
        self.log.unlink()
        self.asks()
        self.does("read_file", Path="second.py")
        self.assertEqual(self.actions(self.working.look()[0]["work"]), [(False, "read", "second.py", 1)])

    def test_odd_values_in_one_conversation_do_not_silence_the_others(self):
        self.asks()
        self.does("read_file", Path="shop.py")
        good, self.talk = self.talk, str(uuid4())
        self.log = self.root / "brain" / self.talk / ".system_generated" / "logs" / "transcript.jsonl"
        self.log.parent.mkdir(parents=True)
        self.is_at(RUNNING)
        self.asks()
        self.does("update_steps", steps=[{"title": "Look", "status": ["done"]}, {"title": 5, "status": 5}])
        for odd in (True, 7, "tool_calls"):
            self.calls(("edit_file", {"Path": "odd.py", "Edits": 5}), truncated_fields=odd)
            self.results()
        self.assertEqual({one["thread"] for one in self.working.look()}, {good, self.talk})


if __name__ == "__main__":
    unittest.main()
