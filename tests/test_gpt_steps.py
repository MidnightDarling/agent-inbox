"""What GPT did on its way to a reply, and what it is doing now, read from a made-up Codex."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("APPDATA", tempfile.gettempdir())
import feeds
import gpt_steps
import way

NOW = 1_800_000_000


def command(*kinds, status="completed", **more):
    return {"type": "commandExecution", "command": "a secret command", "aggregatedOutput": "a secret result", "status": status,
            "commandActions": [{"type": kind, "command": "a secret command", **more} for kind in kinds]}


class MadeUp(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (self.root / "sessions").mkdir()
        self.enterContext(patch.object(feeds, "CODEX", self.root))
        self.now, self.count = NOW, 0
        with self.opened("thread_history_1.sqlite") as c:
            c.executescript("""create table thread_turns(thread_id,turn_id,status,started_at,completed_at,rollout_byte_offset,rollout_ordinal);
                create table thread_items(thread_id,turn_id,item_id,rollout_ordinal,item_json,item_type,started_at_ms,completed_at_ms)""")
        with self.opened("state_5.sqlite") as c:
            c.execute("create table threads(id,name,title,archived,source,model,rollout_path)")
        self.thread, self.turn = self.talk(), "turn-1"
        self.begins()

    def opened(self, name):
        c = sqlite3.connect(self.root / name)
        c.execute("pragma synchronous=off")
        self.addCleanup(c.close)
        return c

    def talk(self, title="The shop", source="vscode", archived=0, model="gpt-6.3-astra"):
        thread = str(uuid4())
        with self.opened("state_5.sqlite") as c:
            c.execute("insert into threads values(?,?,?,?,?,?,?)", (thread, "", title, archived, source, model, str(self.root / "sessions" / f"rollout-{thread}.jsonl")))
        return thread

    def begins(self, thread=None, turn=None, model="gpt-6.3-astra"):
        thread, turn = thread or self.thread, turn or self.turn
        path = self.root / "sessions" / f"rollout-{thread}.jsonl"
        offset = path.stat().st_size if path.exists() else 0
        with path.open("a") as file:
            for entry in ({"type": "event_msg", "payload": {"type": "task_started", "turn_id": turn}}, *([{"type": "turn_context", "payload": {"turn_id": turn, "model": model}}] if model else [])):
                file.write(json.dumps(entry) + "\n")
        with self.opened("thread_history_1.sqlite") as c:
            c.execute("insert into thread_turns values(?,?,'inProgress',?,null,?,?)", (thread, turn, int(self.now), offset, offset))

    def does(self, item, seconds=2.0, thread=None, turn=None):
        self.count += 1
        begun, self.now = self.now, self.now + seconds
        with self.opened("thread_history_1.sqlite") as c:
            c.execute("insert into thread_items values(?,?,?,?,?,?,?,?)", (thread or self.thread, turn or self.turn, f"i{self.count}", self.count,
                      item if isinstance(item, str) else json.dumps(item), "" if isinstance(item, str) else item["type"], int(begun * 1000), int(self.now * 1000)))

    def ends(self, status="completed", turn=None):
        with self.opened("thread_history_1.sqlite") as c:
            c.execute("update thread_turns set status=?, completed_at=? where turn_id=?", (status, self.now, turn or self.turn))
        return "g:" + (turn or self.turn)

    @staticmethod
    def stages(work):
        return [(stage["kind"], stage["does"], stage["what"], stage["count"]) for stage in work["stages"]]


class Behind(MadeUp):
    def test_the_steps_behind_a_reply_are_told_with_the_model_that_took_them(self):
        self.does({"type": "userMessage", "content": []})
        self.does(command("read", name="shop.py"))
        self.does(command("unknown"), seconds=60)
        self.does({"type": "webSearch", "query": "a secret query"})
        self.does({"type": "agentMessage", "phase": "final_answer", "text": "Done"})
        work = gpt_steps.behind(self.ends())
        self.assertEqual(self.stages(work), [("past", "read", "shop.py", 1), ("past", "run", "", 1), ("past", "web", "", 1)])
        self.assertEqual((work["model"], work["calls"], work["took"], work["stages"][1]["took"]), ("GPT-6.3 Astra", 3, 68, 60))

    def test_no_command_result_query_or_folder_is_told(self):
        self.does(command("unknown"))
        self.does(command("search", query="a secret query", path="/secret/folder"))
        self.does({"type": "webSearch", "query": "a secret query", "action": {"url": "https://secret.example"}})
        self.does({"type": "imageView", "path": "/secret/folder/shop.png"})
        self.does({"type": "mcpToolCall", "server": "codex_apps", "tool": "github.fetch_pr", "status": "completed", "arguments": {"id": "secret"}, "result": "secret"})
        told = json.dumps(gpt_steps.behind(self.ends()))
        self.assertNotIn("secret", told)
        self.assertIn("shop.png", told)
        self.assertIn("fetch pr", told)

    def test_a_command_is_reading_or_searching_only_where_all_of_it_is(self):
        for kinds in (("read", "read"), ("search", "listFiles"), ("read", "unknown"), ()):
            self.does(command(*kinds, name="a.py"))
        self.assertEqual([stage[1] for stage in self.stages(gpt_steps.behind(self.ends()))], ["read", "look", "run"])

    def test_a_change_tells_its_file_and_its_lines(self):
        self.does({"type": "fileChange", "status": "completed", "changes": [
            {"path": "/made/up/shop.py", "kind": {"type": "update"}, "diff": "@@ -1,2 +1,3 @@\n a\n-b\n+c\n+d\n"},
        ]})
        self.does(command("unknown"))
        self.does({"type": "fileChange", "status": "completed", "changes": [{"path": "new.py", "kind": {"type": "add"}, "diff": "one\n+two\nthree\n"}]})
        self.does(command("unknown"))
        self.does({"type": "fileChange", "status": "failed", "changes": [{"path": "bad.py", "kind": {"type": "delete"}, "diff": "one\n"}]})
        found = [(stage["what"], stage["more"], stage["less"], stage["bad"]) for stage in gpt_steps.behind(self.ends())["stages"] if stage["does"] == "edit"]
        self.assertEqual(found, [("shop.py", 2, 1, False), ("new.py", 3, 0, False), ("bad.py", 0, 0, True)])

    def test_the_steps_of_another_turn_are_not_among_them(self):
        self.does(command("read", name="first.py"))
        first = self.ends()
        self.begins(turn="turn-2", model="gpt-6.1-sol")
        self.does(command("read", name="second.py"), turn="turn-2")
        second = self.ends(turn="turn-2")
        self.assertEqual([(self.stages(work)[0][2], work["model"]) for work in map(gpt_steps.behind, (first, second))], [("first.py", "GPT-6.3 Astra"), ("second.py", "GPT-6.1 Sol")])

    def test_where_the_turn_names_no_model_none_is_told(self):
        self.begins(turn="turn-2", model=None)
        self.does(command("unknown"), turn="turn-2")
        self.assertEqual(gpt_steps.behind(self.ends(turn="turn-2"))["model"], "", "the conversation's own may have been changed since")

    def test_the_model_of_another_turn_is_not_taken_for_it(self):
        self.does(command("unknown"))
        path = self.root / "sessions" / f"rollout-{self.thread}.jsonl"
        path.write_text(path.read_text().replace('"model": "gpt-6.3-astra"', '"model": "gpt-5.5"').replace('"turn_context", "payload": {"turn_id": "turn-1"', '"turn_context", "payload": {"turn_id": "turn-0"'))
        self.assertEqual(gpt_steps.behind(self.ends())["model"], "")

    def test_a_browser_is_the_web_and_what_the_user_declined_did_not_work(self):
        self.does({"type": "mcpToolCall", "server": "browser", "tool": "open", "status": "completed"})
        self.does({"type": "mcpToolCall", "server": "shop", "tool": "order", "status": "declined"})
        self.assertEqual([(stage["does"], stage["bad"]) for stage in gpt_steps.behind(self.ends())["stages"]], [("web", False), ("use", True)])

    def test_a_key_that_names_no_reply_and_one_without_steps_have_none(self):
        self.does({"type": "agentMessage", "text": "Hello"})
        for key in (self.ends(), "g:gone", "q:turn-1:call", "c:turn-1", "g:", ""):
            self.assertIsNone(gpt_steps.behind(key), key)

    def test_what_is_damaged_is_passed_over(self):
        for item in ("{", "[]", '{"type":"commandExecution","commandActions":7}', {"type": "commandExecution", "commandActions": [{"type": []}]}, {"type": "fileChange", "changes": [7, {"path": 5, "diff": 6}]}, {"type": "mcpToolCall", "tool": 5}):
            self.does(item)
        self.does(command("read", name="shop.py"))
        self.assertIn(("past", "read", "shop.py", 1), self.stages(gpt_steps.behind(self.ends())))


class Said(MadeUp):
    def says(self, text, phase="commentary"):
        self.does({"type": "agentMessage", "phase": phase, "text": text}, 1)

    def test_what_gpt_says_on_the_way_makes_the_stages_and_its_answer_does_not(self):
        self.does(command("unknown"))
        self.says("I read the shop first. Then I mend it, see https://secret.example.")
        self.does(command("read", name="shop.py"))
        self.does(command("unknown"))
        self.says("**Now I mend it.**")
        self.does(command("unknown"))
        [one] = gpt_steps.Working(clock=lambda: self.now).look()
        self.assertEqual([(stage["kind"], stage["said"], [deed["does"] for deed in stage["deeds"]]) for stage in one["work"]["stages"]],
                         [("past", "I read the shop first", []), ("here", "Now I mend it", ["run"])])
        self.says("All done. The shop is mended.", "final_answer")
        work = gpt_steps.behind(self.ends())
        self.assertEqual(([stage["said"] for stage in work["stages"]], work["calls"], work["earlier"]), (["I read the shop first", "Now I mend it"], 4, 1))
        self.assertNotIn("secret", json.dumps(work))


class Working(MadeUp):
    def actions(self, work):
        [here] = work["stages"]
        self.assertEqual((here["kind"], here["does"]), ("here", "work"))
        return [(d["running"], d["does"], d["what"], d["count"]) for d in here["deeds"]]

    def setUp(self):
        super().setUp()
        self.working = gpt_steps.Working(clock=lambda: self.now)

    def test_live_reads_stay_separate_and_the_whole_turn_is_available(self):
        self.does(command("unknown"))
        self.does({"type": "agentMessage", "phase": "commentary", "text": "Check the cart."})
        for name in ("tax", "price", "cart", "order"):
            self.does(command("read", name=f"/secret/{name}.py"))
        work = self.working.look()[0]["work"]
        [here] = work["stages"]
        self.assertEqual((here["said"], work["calls"]), ("Check the cart", 5))
        self.assertEqual([d["what"] for d in here["deeds"]], ["price.py", "cart.py", "order.py"])
        self.assertEqual([d["what"] for d in work["tools"]], ["", "tax.py", "price.py", "cart.py", "order.py"])
        self.assertTrue(all(not d["running"] and d["took"] == 2 for d in work["tools"]))
        self.assertNotIn("secret", json.dumps(work))
        finished = gpt_steps.behind(self.ends())
        self.assertNotIn("tools", finished)
        self.assertEqual(finished["stages"][0]["deeds"], [])

    def test_a_call_can_be_seen_before_the_first_completed_action(self):
        self.does({"type": "agentMessage", "phase": "commentary", "text": "Look."})
        pending = {(self.thread, self.turn): [(self.now, "exec")]}
        one = self.working.look((), pending)[0]["work"]
        self.assertEqual(one["calls"], 0)
        self.assertTrue(one["stages"][0]["deeds"][0]["running"])
        self.assertEqual(self.working.look(), [])
        self.does(command("read", name="shop.py"))
        work = self.working.look()[0]["work"]
        self.assertEqual((work["calls"], [d["what"] for d in work["tools"]]), (1, ["shop.py"]))
        self.assertEqual(self.working.look({self.turn}, pending), [])

    def test_commands_get_only_known_tool_labels(self):
        for text in ("git status -- secret", "python3 -B -m unittest tests.secret", "not-a-tool secret", "echo 'git status secret'"):
            self.does(command("unknown", command=text))
        work = self.working.look()[0]["work"]
        self.assertEqual([d["what"] for d in work["tools"]], ["Git · status", "Python · unittest", "", ""])
        self.assertNotIn("secret", json.dumps(work))

    def test_known_tools_after_environment_setup_reveal_no_values(self):
        for text in ("X=secret\nexport X\nVALUE=$(python3 - <<'PY'\nsecret\nPY\n)",
                     "PYTHONPATH=secret python3 -B -m unittest secret", "echo secret\npython3 other", "echo $(git status)",
                     "export X='secret'\nVALUE=$(python3 -B - <<'PY'\nsecret\nPY\n)"):
            self.does(command("unknown", command=text))
        work = self.working.look()[0]["work"]
        self.assertEqual([d["what"] for d in work["tools"]], ["Python", "Python · unittest", "", "", "Python"])
        self.assertNotIn("secret", json.dumps(work))

    def test_a_late_call_does_not_belong_to_a_newer_message(self):
        self.does({"type": "agentMessage", "phase": "commentary", "text": "Look."})
        pending = {(self.thread, self.turn): [(self.now, "exec")]}
        self.does({"type": "agentMessage", "phase": "commentary", "text": "Meanwhile."})
        work = self.working.look((), pending)[0]["work"]
        self.assertFalse(any(s["said"] == "Meanwhile" and s["deeds"] for s in work["stages"]))
        self.assertTrue(work["tools"][0]["running"])

    def test_who_is_at_work_is_told_with_what_was_done_last(self):
        self.assertEqual(self.working.look(), [], "nothing was done yet")
        self.does(command("unknown"))
        [one] = self.working.look()
        self.assertEqual((one["id"], one["app"], one["thread"], one["title"], one["at"]), ("live:" + self.thread, "gpt", self.thread, "The shop", self.now))
        self.assertEqual((one["work"]["model"], one["work"]["took"], self.actions(one["work"])), ("GPT-6.3 Astra", None, [(False, "run", "", 1)]))
        self.does(command("read", name="shop.py"))
        self.assertEqual(self.actions(self.working.look()[0]["work"]), [(False, "run", "", 1), (False, "read", "shop.py", 1)])

    def test_once_it_has_answered_or_was_stopped_it_is_at_work_no_longer(self):
        for status in ("completed", "interrupted", "failed"):
            with self.subTest(status):
                turn = f"turn-{status}"
                self.begins(turn=turn)
                self.does(command("unknown"), turn=turn)
                self.assertEqual(len(self.working.look()), 1)
                self.ends(status, turn)
                self.assertEqual(self.working.look(), [])

    def test_a_turn_that_codex_never_ended_is_not_at_work_for_good(self):
        self.does(command("unknown"))
        self.now += gpt_steps.PAUSE
        self.assertEqual(len(self.working.look()), 1)
        self.now += 1
        self.assertEqual(self.working.look(), [])

    def test_a_turn_that_was_cut_off_gives_way_to_the_next_one_of_its_conversation(self):
        self.does(command("unknown"))
        self.begins(turn="turn-2")
        self.assertEqual(self.working.look(), [], "the next one has done nothing yet")
        self.does(command("read", name="new.py"), turn="turn-2")
        self.assertEqual([self.actions(one["work"]) for one in self.working.look()], [[(False, "read", "new.py", 1)]])
        self.ends(turn="turn-2")
        self.assertEqual(self.working.look(), [])

    def test_a_turn_that_goes_on_for_weeks_is_told_of_for_as_long_as_it_does(self):
        for day in range(20):
            self.does(command("unknown"), seconds=day and 86400)
            [one] = self.working.look()
            self.assertEqual((one["work"]["began"], one["work"]["calls"]), (NOW, day + 1))
        self.assertEqual(len(gpt_steps.Working(lambda: self.now).look()), 1, "also by a panel that was opened only now")
        self.ends()
        self.assertEqual(self.working.look(), [])

    def test_a_turn_that_was_left_long_ago_is_not_even_read(self):
        self.does(command("unknown"))
        self.now += gpt_steps.PAUSE + 1
        with patch.object(gpt_steps.Turn, "follow", side_effect=AssertionError("read")):
            self.assertEqual(gpt_steps.Working(lambda: self.now).look(), [])
        self.does(command("unknown"))
        self.assertEqual(len(gpt_steps.Working(lambda: self.now).look()), 1, "unless it goes on")

    def test_a_turn_that_does_not_say_when_it_began_is_passed_over(self):
        self.does(command("unknown"))
        with self.opened("thread_history_1.sqlite") as c:
            c.execute("update thread_turns set started_at=null")
        self.assertEqual(self.working.look(), [])

    def test_thinking_counts_as_being_at_work(self):
        self.does(command("unknown"))
        self.does({"type": "reasoning", "summary": []}, seconds=gpt_steps.PAUSE)
        self.now += gpt_steps.PAUSE
        self.assertEqual(len(self.working.look()), 1)

    def test_a_helper_and_an_archived_conversation_are_not_told(self):
        for more in ({"source": '{"subagent":{}}'}, {"archived": 1}):
            thread = self.talk(**more)
            self.begins(thread, "turn-9")
            self.does(command("unknown"), thread=thread, turn="turn-9")
        self.assertEqual(self.working.look(), [])

    def test_one_that_waits_for_a_choice_has_its_question_in_the_inbox_and_no_line_beside_it(self):
        self.does(command("unknown"))
        self.assertEqual(self.working.look({self.turn}), [])
        self.assertEqual(len(self.working.look()), 1)

    def test_only_what_is_new_is_read(self):
        self.does(command("unknown"))
        self.working.look()
        with self.opened("thread_history_1.sqlite") as c:
            c.execute("update thread_items set item_json='{'")
        self.does(command("read", name="shop.py"))
        self.assertEqual(self.working.look()[0]["work"]["calls"], 2)

    def test_a_turn_that_names_no_model_goes_by_that_of_its_conversation(self):
        thread = self.talk(model="gpt-6-luna")
        self.begins(thread, "turn-2", model=None)
        self.does(command("unknown"), thread=thread, turn="turn-2")
        self.assertEqual(self.working.look()[0]["work"]["model"], "GPT-6 Luna")


if __name__ == "__main__":
    unittest.main()
