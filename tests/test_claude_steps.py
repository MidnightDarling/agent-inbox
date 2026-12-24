"""What Claude did on its way to a reply, and what it is doing now, read from made-up transcripts."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("APPDATA", tempfile.gettempdir())
import claude_steps
import feeds

NOW = 1_800_000_000.0
PLAN = "mcp__ccd_turn__update_plan"


class MadeUp(unittest.TestCase):
    """One made-up conversation. Its clock goes on by itself, a second with each line."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.desktop, self.projects = Path(tmp.name) / "desktop", Path(tmp.name) / "projects"
        (self.desktop / "user" / "account").mkdir(parents=True)
        (self.projects / "-made-up").mkdir(parents=True)
        self.enterContext(patch.multiple(feeds, DESKTOP=self.desktop, CLAUDE=self.projects))
        self.session, self.now, self.count = str(uuid4()), NOW, 0
        self.path = self.projects / "-made-up" / f"{self.session}.jsonl"

    def write(self, kind, content, seconds=1.0, **more):
        self.now += seconds
        message = {"content": content, **more.pop("message", {})}
        entry = {"type": kind, "timestamp": datetime.fromtimestamp(self.now, timezone.utc).isoformat(), "message": message,
                 "entrypoint": "claude-desktop", "cwd": "/made/up/shop", **more}
        with self.path.open("a", encoding="utf8") as file:
            file.write(json.dumps(entry) + "\n")
        os.utime(self.path, (self.now, self.now))

    def asks(self, words="please"):
        self.write("user", words, origin={"kind": "human"})

    def starts(self, tool, **given):
        self.count += 1
        name = f"call-{self.count}"
        self.write("assistant", [{"type": "tool_use", "id": name, "name": tool, "input": given}],
                   message={"stop_reason": "tool_use", "model": "claude-opus-5-6", "id": f"m{self.count}"})
        return name

    def ends(self, name, seconds=1.0, bad=False):
        self.write("user", [{"type": "tool_result", "tool_use_id": name, "is_error": bad, "content": "a secret result"}], seconds)

    def does(self, tool, seconds=1.0, bad=False, **given):
        self.ends(self.starts(tool, **given), seconds, bad)

    def plan(self, **given):
        self.does(PLAN, **given)

    def says(self, words="Done.", name="end"):
        self.write("assistant", [{"type": "text", "text": words}], message={"stop_reason": "end_turn", "model": "claude-opus-5-6", "id": name})
        return f"c:{self.session}:{name}"

    def goes_on_elsewhere(self, taking_along=b""):
        """From here on the conversation is written down in another folder. Its first transcript stays where it is."""
        self.path = self.projects / "-made-up-elsewhere" / self.path.name
        self.path.parent.mkdir()
        self.path.write_bytes(taking_along)

    def under_way(self):
        """What is under way in the conversation at this moment."""
        follower = claude_steps.Follower(self.path)
        follower.follow(self.path.stat().st_size)
        return follower.way.told()

    def listed(self, **record):
        path = self.desktop / "user" / "account" / "local_one.json"
        path.write_text(json.dumps({"sessionId": "local_one", "cliSessionId": self.session, "title": "The shop", **record}))


class Behind(MadeUp):
    """The steps behind a reply."""

    def stages(self, work):
        return [(stage["kind"], stage.get("said") or stage["does"], stage["what"], stage["count"]) for stage in work["stages"]]

    def test_what_was_done_since_the_user_wrote_comes_in_order(self):
        self.asks()
        self.does("Read", file_path="/made/up/shop/cart.ts")
        self.does("Edit", file_path="/made/up/shop/cart.ts", old_string="a\nb", new_string="a\nc\nd")
        self.does("Bash", 9, command="npm test", description="Run all the tests")
        work = claude_steps.behind(self.says())
        self.assertEqual(self.stages(work), [("past", "read", "cart.ts", 1), ("past", "edit", "cart.ts", 1), ("past", "run", "Run all the tests", 1)])
        self.assertEqual((work["model"], work["calls"], work["plan"], work["earlier"]), ("Opus 5.6", 3, False, 0))
        self.assertEqual([(stage["more"], stage["less"]) for stage in work["stages"]], [(0, 0), (2, 1), (0, 0)])
        self.assertEqual(work["stages"][2]["took"], 9)
        self.assertEqual(work["took"], work["ended"] - work["began"])

    def test_the_steps_of_an_earlier_or_a_later_reply_are_not_among_them(self):
        self.asks()
        self.does("Read", file_path="first.py")
        first = self.says(name="one")
        self.asks()
        self.does("Read", file_path="second.py")
        second = self.says(name="two")
        self.asks()
        self.does("Read", file_path="third.py")
        self.assertEqual([self.stages(claude_steps.behind(key))[0][2] for key in (first, second)], ["first.py", "second.py"])

    def test_a_conversation_that_went_on_in_another_folder_tells_the_way_to_the_replies_of_both(self):
        self.asks()
        self.does("Read", file_path="first.py")
        first = self.says(name="one")
        self.goes_on_elsewhere()
        self.asks()
        self.does("Read", file_path="second.py")
        second = self.says(name="two")
        self.assertEqual([self.stages(claude_steps.behind(key))[0][2] for key in (first, second)], ["first.py", "second.py"])

    def test_files_read_one_after_the_other_are_one_step_and_commands_are_not(self):
        self.asks()
        for name in ("a.py", "b.py", "c.py"):
            self.does("Read", file_path=name)
        self.does("Bash", description="One thing", command="x")
        self.does("Bash", description="Another thing", command="y")
        self.assertEqual(self.stages(claude_steps.behind(self.says())),
                         [("past", "read", "", 3), ("past", "run", "One thing", 1), ("past", "run", "Another thing", 1)])

    def test_the_same_file_changed_again_and_again_keeps_its_name(self):
        self.asks()
        for _ in range(3):
            self.does("Edit", file_path="cart.ts", old_string="a", new_string="b")
        stage = claude_steps.behind(self.says())["stages"][0]
        self.assertEqual((stage["what"], stage["count"], stage["more"], stage["less"]), ("cart.ts", 3, 3, 3))

    def test_a_long_way_keeps_its_last_steps_and_counts_the_others(self):
        self.asks()
        for at in range(12):
            self.does("Bash", description=f"Thing {at}", command="x")
        work = claude_steps.behind(self.says())
        self.assertEqual((work["earlier"], work["calls"], len(work["stages"])), (7, 12, 5))
        self.assertEqual(work["stages"][-1]["what"], "Thing 11")

    def test_neither_a_command_nor_a_result_is_ever_handed_on(self):
        self.asks()
        self.does("Bash", command="curl -H 'token: made-up-secret' example.test")
        self.does("Grep", pattern="made-up-secret")
        self.does("WebFetch", url="https://example.test/?made-up-secret")
        self.does("Agent", description="Look around", prompt="made-up-secret")
        told = json.dumps(claude_steps.behind(self.says()))
        self.assertNotIn("secret", told)
        self.assertIn("Look around", told)

    def test_what_was_done_at_the_same_time_is_counted_once(self):
        self.asks()
        both = [self.starts("Read", file_path=name) for name in ("a.py", "b.py")]
        for name in both:
            self.ends(name, seconds=10)
        self.does("Read", 5, file_path="c.py")
        stage = claude_steps.behind(self.says())["stages"][0]
        self.assertEqual((stage["count"], stage["took"]), (3, 26), "21 together, and 5 after it")

    def test_a_change_that_failed_has_changed_nothing(self):
        self.asks()
        for bad in (True, False):
            self.does("Edit", bad=bad, file_path="a.py", old_string="1\n2", new_string="3\n4\n5")
        stage = claude_steps.behind(self.says())["stages"][0]
        self.assertEqual((stage["count"], stage["more"], stage["less"]), (2, 3, 2))

    def test_lines_are_counted_only_where_the_record_tells_how_many(self):
        self.asks()
        self.does("Write", file_path="over.py", content="1\n2")
        self.does("Read", file_path="between.py")
        name = self.starts("Write", file_path="fresh.py", content="1\n2\n3")
        self.write("user", [{"type": "tool_result", "tool_use_id": name}], toolUseResult={"type": "create"})
        self.does("Read", file_path="between.py")
        self.does("Edit", file_path="all.py", old_string="a", new_string="b", replace_all=True)
        changes = [(stage["what"], stage["more"], stage["less"]) for stage in claude_steps.behind(self.says())["stages"] if stage["does"] == "edit"]
        self.assertEqual(changes, [("over.py", 0, 0), ("fresh.py", 3, 0), ("all.py", 0, 0)])

    def test_keeping_a_list_is_no_work(self):
        self.asks()
        self.does("TaskCreate", subject="Look")
        self.does("TaskUpdate", taskId="1", status="completed")
        self.does("Read", file_path="a.py")
        self.assertEqual(claude_steps.behind(self.says())["calls"], 1)

    def test_a_step_that_failed_says_so(self):
        self.asks()
        self.does("Bash", bad=True, description="Render it", command="x")
        self.assertTrue(claude_steps.behind(self.says())["stages"][0]["bad"])

    def test_of_several_steps_told_as_one_only_all_of_them_together_can_have_failed(self):
        for bad, told in (([False, False, True], (False, 2, 2)), ([True, False], (False, 1, 1)), ([True, True], (True, 0, 0))):
            self.asks()
            for one in bad:
                self.does("Edit", bad=one, file_path="a.py", old_string="1", new_string="2")
            stage = claude_steps.behind(self.says(name=f"end-{len(bad)}-{bad[-1]}"))["stages"][0]
            self.assertEqual((stage["bad"], stage["more"], stage["less"]), told, bad)

    def test_a_reply_that_took_no_steps_has_none_to_show(self):
        self.asks()
        self.assertIsNone(claude_steps.behind(self.says()))

    def test_what_a_subagent_did_in_between_is_not_taken_for_its_own(self):
        self.asks()
        self.does("Read", file_path="own.py")
        self.write("assistant", [{"type": "tool_use", "id": "x", "name": "Read", "input": {"file_path": "other.py"}}], isSidechain=True, message={"stop_reason": "tool_use"})
        self.assertEqual(self.stages(claude_steps.behind(self.says())), [("past", "read", "own.py", 1)])

    def test_what_the_user_writes_meanwhile_does_not_cut_the_way_in_two(self):
        self.asks()
        self.does("Read", file_path="a.py")
        self.asks("and this too")
        self.does("Bash", description="Do it", command="x")
        self.assertEqual(len(claude_steps.behind(self.says())["stages"]), 2)

    def test_after_an_interruption_the_way_begins_anew(self):
        self.asks()
        self.does("Read", file_path="left.py")
        self.write("user", [{"type": "text", "text": "[Request interrupted by user]"}])
        self.asks()
        self.does("Read", file_path="kept.py")
        self.assertEqual(self.stages(claude_steps.behind(self.says())), [("past", "read", "kept.py", 1)])

    def test_a_way_that_ended_in_an_error_or_a_refusal_does_not_run_into_the_next(self):
        for ending in ({"message": {"stop_reason": "stop_sequence", "id": "e"}, "isApiErrorMessage": True}, {"message": {"stop_reason": "refusal", "id": "r"}}):
            with self.subTest(ending=ending):
                self.asks()
                self.does("Read", file_path="old.py")
                self.write("assistant", [{"type": "text", "text": "A limit was reached"}], **json.loads(json.dumps(ending)))
                self.now += 72000
                self.asks()
                self.does("Edit", file_path="new.py", old_string="a", new_string="b")
                work = claude_steps.behind(self.says(name=ending["message"]["id"] + "-after"))
                self.assertEqual(self.stages(work), [("past", "edit", "new.py", 1)])
                self.assertLess(work["took"], 60)

    def test_a_way_that_was_never_ended_is_left_where_the_user_writes_long_after(self):
        self.asks()
        self.does("Read", file_path="old.py")
        self.starts("Bash", description="Cut off", command="x")
        self.now += claude_steps.LONG + 1
        self.asks()
        self.does("Read", file_path="new.py")
        self.assertEqual(self.stages(claude_steps.behind(self.says())), [("past", "read", "new.py", 1)])

    def test_the_time_counts_from_what_the_user_wrote_and_not_from_a_command_to_the_app(self):
        self.asks()
        self.says(name="before")
        self.write("user", "<command-name>/model</command-name>")
        self.write("user", "<local-command-stdout>Set</local-command-stdout>")
        self.write("user", "<bash-input>ls</bash-input>")
        self.write("user", "a note of the app", isMeta=True)
        self.now += 14400
        self.asks()
        self.does("Read", file_path="a.py")
        self.assertLess(claude_steps.behind(self.says())["took"], 60)

    def test_words_that_only_speak_of_an_ending_end_nothing(self):
        self.asks()
        self.does("Read", file_path="a.py")
        self.write("assistant", [{"type": "text", "text": 'about "assistant" and "stop_reason":"end_turn"'}], message={"stop_reason": "tool_use", "id": "talk"})
        self.does("Bash", description="Go on", command="x")
        self.assertEqual(len(claude_steps.behind(self.says())["stages"]), 2)

    def test_it_is_found_however_far_back_the_way_began(self):
        with patch.object(claude_steps, "FIRST", 300):
            self.asks()
            self.says(name="before")
            self.asks()
            for at in range(20):
                self.does("Read", file_path=f"{at}.py")
            self.assertEqual(claude_steps.behind(self.says())["calls"], 20)

    def test_a_way_longer_than_it_looks_back_is_not_shown_in_part(self):
        self.asks()
        for at in range(20):
            self.does("Read", file_path=f"{at}.py")
        key = self.says()
        with patch.multiple(claude_steps, FIRST=300, MOST=600):
            self.assertIsNone(claude_steps.behind(key))

    def test_a_key_that_names_no_reply_of_claude_reads_nothing(self):
        for key in ("", "g:1", "c:../../etc:x", f"c:{uuid4()}:x", f"c:{self.session}"):
            self.assertIsNone(claude_steps.behind(key), key)

    def test_lines_that_are_damaged_are_passed_over(self):
        self.asks()
        self.does("Read", file_path="a.py")
        with self.path.open("a") as file:
            file.write('{"type":"assistant","message":{"content":[{"type":"tool_use"\n[]\n{"type":"assistant","message":7}\n')
        self.write("assistant", [{"type": "tool_use", "id": 5, "name": None, "input": "x"}, "x"], message={"stop_reason": "tool_use"})
        self.assertEqual(claude_steps.behind(self.says())["calls"], 1)


class Planned(MadeUp):
    """A list the agent wrote down beforehand."""

    def test_the_stages_are_those_of_its_own_list(self):
        self.asks()
        self.plan(items=[{"content": "Look", "status": "in_progress"}, {"content": "Fix", "status": "pending"}, {"content": "Test", "status": "pending"}], intro="x", scope="first_task")
        self.does("Read", file_path="a.py")
        self.plan(advance=True)
        self.does("Edit", file_path="a.py", old_string="a", new_string="b")
        self.does("Bash", description="Run it", command="x")
        work = self.under_way()
        self.assertEqual([(stage["kind"], stage["said"], stage["count"]) for stage in work["stages"]], [("past", "Look", 1), ("here", "Fix", 2), ("ahead", "Test", 0)])
        self.assertEqual([deed["what"] for deed in work["stages"][1]["deeds"]], ["a.py", "Run it"])
        self.assertEqual((work["plan"], work["calls"]), (True, 3))

    def test_steps_can_be_done_and_begun_out_of_order(self):
        self.asks()
        self.plan(items=[{"content": name, "status": "pending"} for name in "ABCD"])
        self.plan(done=[1, 3], start=4)
        self.does("Read", file_path="a.py")
        self.assertEqual([stage["kind"] for stage in self.under_way()["stages"]], ["past", "ahead", "past", "here"])

    def test_a_list_written_anew_keeps_what_its_steps_have_taken(self):
        self.asks()
        self.plan(items=[{"content": "Look", "status": "in_progress"}])
        self.does("Read", file_path="a.py")
        self.plan(items=[{"content": "Look", "status": "completed"}, {"content": "Fix", "status": "in_progress"}])
        self.does("Read", file_path="b.py")
        self.assertEqual([(stage["said"], stage["count"]) for stage in self.under_way()["stages"]], [("Look", 1), ("Fix", 1)])

    def test_a_stage_took_the_time_from_its_beginning_to_its_end_with_what_was_thought_and_written_in_it(self):
        self.asks()
        self.plan(items=[{"content": "Look", "status": "in_progress"}, {"content": "Write", "status": "pending"}, {"content": "Tell", "status": "pending"}])
        self.does("Read", file_path="a.py")
        self.plan(advance=True)
        for _ in range(3):
            self.now += 90
            self.does("Write", file_path="b.py", content="x")
        self.plan(items=[{"content": "Look", "status": "completed"}, {"content": "Write", "status": "completed"}, {"content": "Tell", "status": "in_progress"}])
        self.now += 40
        work = claude_steps.behind(self.says())
        self.assertEqual([round(stage["took"]) for stage in work["stages"]], [4, 278, 42])
        self.assertLessEqual(sum(stage["took"] for stage in work["stages"]), work["took"])

    def test_a_stage_that_was_begun_again_took_both_times(self):
        self.asks()
        self.plan(items=[{"content": "Look", "status": "in_progress"}, {"content": "Write", "status": "pending"}])
        self.now += 100
        self.plan(done=[1], start=2)
        self.now += 30
        self.plan(done=[2], start=1)
        self.now += 50
        self.does("Read", file_path="a.py")
        self.assertEqual([round(stage["took"]) for stage in claude_steps.behind(self.says())["stages"]], [156, 32])

    def test_a_stage_that_was_never_begun_says_no_time(self):
        self.asks()
        self.plan(items=[{"content": "Look", "status": "completed"}, {"content": "Skip", "status": "completed"}, {"content": "Later", "status": "pending"}])
        self.does("Read", file_path="a.py")
        self.assertEqual([stage["took"] for stage in claude_steps.behind(self.says())["stages"]], [0, 0, 0])

    def test_the_list_of_the_command_line_counts_as_one(self):
        self.asks()
        self.does("TodoWrite", todos=[{"content": "Look", "status": "completed"}, {"content": "Fix", "status": "in_progress"}])
        self.does("Read", file_path="a.py")
        self.assertEqual([stage["kind"] for stage in self.under_way()["stages"]], ["past", "here"])

    def test_once_it_has_answered_the_step_it_was_at_is_behind_it(self):
        self.asks()
        self.plan(items=[{"content": "Look", "status": "completed"}, {"content": "Fix", "status": "in_progress"}, {"content": "Later", "status": "pending"}])
        self.does("Read", file_path="a.py")
        work = claude_steps.behind(self.says())
        self.assertEqual([stage["kind"] for stage in work["stages"]], ["past", "past", "ahead"])
        self.assertEqual(work["stages"][1]["deeds"], [])

    def test_a_list_that_makes_no_sense_is_no_list(self):
        self.asks()
        for given in ({"items": "x"}, {"items": [1, {"content": 5}]}, {"done": ["x"], "start": 99}, {"advance": True}):
            self.plan(**given)
        self.does("Read", file_path="a.py")
        self.assertFalse(self.under_way()["plan"])


class AtWork(MadeUp):
    """Who is at work right now."""

    def setUp(self):
        super().setUp()
        self.working = claude_steps.Working(clock=lambda: self.now)

    def look(self):
        return self.working.look()

    def test_one_at_work_is_told_with_where_it_is(self):
        self.listed()
        self.asks()
        self.starts("Bash", description="Run the tests", command="x")
        [one] = self.look()
        self.assertEqual((one["id"], one["app"], one["thread"], one["title"]), (f"live:{self.session}", "claude", "local_one", "The shop"))
        self.assertEqual((one["work"]["ended"], one["work"]["stages"][-1]["kind"], one["work"]["stages"][-1]["what"]), (None, "here", "Run the tests"))

    def test_each_look_reads_on_from_the_one_before(self):
        self.listed()
        self.asks()
        self.does("Read", file_path="a.py")
        self.assertEqual(self.look()[0]["work"]["calls"], 1)
        self.starts("Bash", description="Run it", command="x")
        with patch.object(claude_steps, "_start", side_effect=AssertionError("looked back again")):
            self.assertEqual(self.look()[0]["work"]["calls"], 2)

    def test_once_it_has_answered_it_is_at_work_no_more_and_the_next_way_is_a_new_one(self):
        self.listed()
        self.asks()
        self.does("Read", file_path="a.py")
        self.look()
        self.says()
        self.assertEqual(self.look(), [])
        self.asks()
        self.does("Read", file_path="b.py")
        self.assertEqual([(one["work"]["calls"], one["work"]["stages"][0]["what"]) for one in self.look()], [(1, "b.py")])

    def test_one_that_was_interrupted_is_at_work_no_more(self):
        self.listed()
        self.asks()
        self.does("Read", file_path="a.py")
        self.write("user", [{"type": "text", "text": "[Request interrupted by user for tool use]"}])
        self.assertEqual(self.look(), [])

    def test_before_its_first_step_there_is_nothing_to_tell(self):
        self.listed()
        self.asks()
        self.assertEqual(self.look(), [])

    def test_one_not_heard_of_for_a_while_is_not_taken_to_be_at_work(self):
        self.listed()
        self.asks()
        self.does("Read", file_path="a.py")
        self.now += claude_steps.QUIET + 1
        self.assertEqual(self.look(), [])

    def test_a_transcript_nobody_wrote_to_of_late_is_not_even_opened(self):
        self.listed()
        self.asks()
        self.does("Read", file_path="a.py")
        self.look()
        self.now += claude_steps.LONG + 1
        with patch.object(claude_steps.Follower, "follow", side_effect=AssertionError("opened")):
            self.assertEqual(self.look(), [])
            self.now += claude_steps.DAY
            self.assertEqual(claude_steps.Working(clock=lambda: self.now).look(), [], "nor at the first look, after a day")

    def test_a_long_command_is_waited_for_longer(self):
        self.listed()
        self.asks()
        self.starts("Bash", description="Build it", command="x")
        self.now += claude_steps.QUIET + 1
        self.assertEqual(len(self.look()), 1)
        self.now += claude_steps.LONG
        self.assertEqual(self.look(), [])

    def test_a_line_that_tells_of_no_step_does_not_bring_one_long_dead_back(self):
        self.listed()
        self.asks()
        self.starts("Bash", description="Cut off", command="x")
        self.now += 22000
        self.write("permission-mode", "")
        self.assertEqual(self.look(), [])

    def test_one_that_asks_the_user_something_waits_for_them(self):
        self.listed()
        self.asks()
        self.does("Read", file_path="a.py")
        self.assertFalse(self.look()[0]["work"]["waits"])
        for tool in ("AskUserQuestion", "ExitPlanMode"):
            asked = self.starts(tool, questions=[{"question": "a secret question"}])
            [one] = self.look()
            self.assertTrue(one["work"]["waits"], tool)
            self.assertNotIn("secret", json.dumps(one))
            self.ends(asked)
            self.assertFalse(self.look()[0]["work"]["waits"])

    def test_a_question_is_waited_for_through_the_day_and_anything_else_is_not(self):
        self.listed()
        self.asks()
        asked = self.starts("AskUserQuestion", questions=[])
        self.look()
        for hours, seen in ((1, 1), (8, 1), (16, 0)):
            self.now += hours * 3600
            self.assertEqual(len(self.look()), seen, hours)
        self.ends(asked)
        self.assertFalse(self.look()[0]["work"]["waits"], "answered at last, it goes on")

    def test_a_question_asked_before_the_panel_was_opened_is_found_at_its_first_look(self):
        self.listed()
        self.asks()
        self.starts("AskUserQuestion", questions=[])
        self.now += 3 * 3600
        self.assertTrue(self.look()[0]["work"]["waits"])
        self.assertEqual(len(self.look()), 1, "and it stays")

    def test_thinking_for_some_minutes_is_work_too(self):
        self.listed()
        self.asks()
        self.does("Read", file_path="a.py")
        self.now += 480
        self.assertEqual(len(self.look()), 1)

    def test_a_half_written_line_is_left_for_the_next_look(self):
        self.listed()
        self.asks()
        self.does("Read", file_path="a.py")
        whole = self.path.read_bytes()
        self.starts("Bash", description="Run it", command="x")
        both = self.path.read_bytes()
        self.path.write_bytes(both[:len(whole) + 40])
        os.utime(self.path, (self.now, self.now))
        self.assertEqual(self.look()[0]["work"]["calls"], 1)
        self.path.write_bytes(both)
        os.utime(self.path, (self.now, self.now))
        self.assertEqual(self.look()[0]["work"]["calls"], 2)

    def test_a_claude_another_conversation_started_is_not_shown(self):
        self.asks()
        self.write("assistant", [{"type": "tool_use", "id": "a", "name": "Read", "input": {"file_path": "a.py"}}], entrypointInherited=True, message={"stop_reason": "tool_use"})
        self.assertEqual(self.look(), [])

    def test_one_that_went_on_in_another_folder_is_at_work_once_and_only_there(self):
        self.listed()
        self.asks()
        self.starts("Bash", description="Cut off by the move", command="x")
        self.goes_on_elsewhere(self.path.read_bytes())
        self.does("Read", file_path="a.py")
        self.assertEqual([one["work"]["calls"] for one in self.look()], [2])
        self.says()
        self.assertEqual(self.look(), [], "the transcript it left behind still has a step under way")

    def test_one_in_a_terminal_goes_by_its_folder(self):
        self.asks()
        self.write("assistant", [{"type": "tool_use", "id": "a", "name": "Read", "input": {"file_path": "a.py"}}], entrypoint="cli", message={"stop_reason": "tool_use"})
        self.assertEqual([(one["title"], one["thread"]) for one in self.look()], [("shop", self.session)])

    def test_nothing_is_written_beside_the_transcript_and_it_is_left_as_it_was(self):
        self.listed()
        self.asks()
        self.does("Read", file_path="a.py")
        before = self.path.read_bytes(), sorted(self.path.parent.iterdir()), self.path.stat().st_mtime_ns
        self.look()
        claude_steps.behind(f"c:{self.session}:end")
        self.assertEqual((self.path.read_bytes(), sorted(self.path.parent.iterdir()), self.path.stat().st_mtime_ns), before)

    def test_without_claude_on_this_computer_nobody_is_at_work(self):
        with patch.object(feeds, "CLAUDE", self.projects / "gone"):
            self.assertEqual(self.look(), [])


if __name__ == "__main__":
    unittest.main()
