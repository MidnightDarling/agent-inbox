"""What Claude Code and Codex did in the last seven days, by model, added up from made-up records in a throwaway folder."""
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import tempfile
import unittest

import usage_days
import usage_ledger_answers

NOW = datetime(2026, 3, 13, 15, 0).timestamp()
QUARTZ, SLATE = "claude-quartz-9-1", "claude-slate-9-0"
LOOM, LOOM_MINI = "gpt-9.2-loom", "gpt-9.2-loom-mini"


def at(days=0, hour=12):
    moment = datetime(2026, 3, 13, hour, 0) - timedelta(days=days)
    return moment.astimezone().isoformat()


def moment(seconds):
    return (datetime(2026, 3, 13, 14, 0) + timedelta(seconds=seconds)).astimezone().isoformat()


def said(name, when=None, new=0, made=0, out=0, cached=0, model=QUARTZ, kind="assistant"):
    """An answer as Claude Code writes it down, with words of its own that are never looked at."""
    message = {"id": name, "content": [{"type": "text", "text": "private words"}], "usage": {
        "input_tokens": new, "cache_creation_input_tokens": made, "output_tokens": out, "cache_read_input_tokens": cached}}
    return {"type": kind, "timestamp": at() if when is None else when, "requestId": f"r-{name}",
            "message": {**message, **({"model": model} if model is not None else {})}}


def counted(when, new, out=0, cached=0, last=None):
    """A note of Codex's: the sum of the session so far and, where given, what the last answer took, each as (new, out, cached)."""
    usage = lambda n, o, c: {"input_tokens": n + c, "cached_input_tokens": c, "output_tokens": o, "reasoning_output_tokens": 0, "total_tokens": n + c + o}
    return {"timestamp": when, "type": "event_msg", "payload": {"type": "token_count", "info": {
        "total_token_usage": usage(new, out, cached), **({"last_token_usage": usage(*last)} if last is not None else {})}}}


def turn(when, model=LOOM):
    """What Codex writes at the beginning of a turn, with the model that takes it and the user's words, which are never looked at."""
    return {"timestamp": when, "type": "turn_context", "payload": {"cwd": "/private/words", "model": model, "user_instructions": "private words"}}


class Case(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def write(self, name, *lines, mode="w"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open(mode, encoding="utf8") as file:
            file.write("".join(line if isinstance(line, str) else json.dumps(line) + "\n" for line in lines))
        os.utime(path, (NOW, NOW))
        return path

    def week(self):
        found = self.ledger()
        self.assertEqual(len(found), 1, "there is something to tell")
        self.assertNotIn("private", json.dumps(found), "only numbers, times and names are taken")
        return found[0]

    def models(self):
        return [(model["name"], model["steps"], model["in"], model["cached"], model["out"]) for model in self.week()["models"]]

    def same_days(self, days):
        """The days of the ledger are those that the card of the app had before it had a ledger."""
        self.assertEqual(self.week()["days"], days())


class Claude(Case):
    def setUp(self):
        super().setUp()
        self.ledger = usage_ledger_answers.claude(self.root, clock=lambda: NOW, breath=0)

    def test_each_model_has_its_own_sum_the_one_that_used_most_first(self):
        self.write("p/a.jsonl", said("1", new=10, made=20, out=5, cached=300, model=SLATE), said("2", new=1, out=100), said("3", out=2, cached=40))
        self.assertEqual(self.models(), [(QUARTZ, 2, 41, 40, 102), (SLATE, 1, 330, 300, 5)])
        week = self.week()
        self.assertEqual((week["steps"], week["in"], week["cached"], week["out"], week["compacting"], week["parts"]), (3, 371, 340, 107, None, None))

    def test_the_days_are_those_the_card_had_before(self):
        self.write("p/a.jsonl", said("1", at(2), new=10, made=20, out=5, cached=9), said("2", at(0), out=7, model=SLATE), said("1", at(2), new=10, made=20, out=6))
        self.write("p/b/subagents/c.jsonl", said("3", at(6), out=4), said("4", at(9), out=50))
        self.same_days(usage_days.claude_days(self.root, clock=lambda: NOW, breath=0))
        self.assertEqual([day["tokens"] for day in self.week()["days"]], [4, 0, 0, 0, 36, 0, 7])

    def test_an_answer_written_down_several_times_or_in_two_files_counts_once_and_whole(self):
        self.write("p/a.jsonl", said("1", out=2), said("1", out=9))
        self.write("p/b/subagents/c.jsonl", said("1", out=9), said("2", out=1, model=SLATE))
        self.assertEqual(self.models(), [(QUARTZ, 1, 0, 0, 9), (SLATE, 1, 0, 0, 1)])

    def test_an_answer_copied_into_a_conversation_taken_up_later_counts_once_and_on_the_day_the_days_have_it(self):
        self.write("p/a.jsonl", said("1", at(3), out=5, model=SLATE), said("1", at(3), out=9, model=SLATE))
        self.write("p/b.jsonl", said("1", at(1), out=7, model=SLATE))
        self.same_days(usage_days.claude_days(self.root, clock=lambda: NOW, breath=0))
        self.assertEqual(sum(day["tokens"] for day in self.week()["days"]), 9)
        self.assertEqual(self.models(), [(SLATE, 1, 0, 0, 9)])

    def test_a_copy_that_took_nothing_moves_an_answer_to_its_day_as_the_days_do(self):
        self.write("p/a.jsonl", said("3", at(3), new=7, made=7, cached=1, out=30), said("3", at(0)))
        self.same_days(usage_days.claude_days(self.root, clock=lambda: NOW, breath=0))
        self.assertEqual(self.models(), [(QUARTZ, 1, 15, 1, 30)])

    def test_an_answer_that_names_no_model_stands_under_none(self):
        self.write("p/a.jsonl", said("1", out=3, model=None), said("2", out=2, model="<synthetic>"), said("3", out=1, model=7))
        self.assertEqual(self.models(), [(None, 3, 0, 0, 6)])

    def test_two_long_models_that_differ_anywhere_have_a_line_each_under_their_whole_names(self):
        a, b = ("claude-" + "region-west-" * 6 + variant + "-deployment-v1" for variant in "AB")
        c, d = ("claude-" + "q" * 90 + end for end in ("-a", "-b"))
        self.write("p/a.jsonl", said("1", out=110, model=a), said("2", out=220, model=b), said("3", out=10, model=c), said("4", out=20, model=d))
        self.assertEqual(self.models(), [(b, 1, 0, 0, 220), (a, 1, 0, 0, 110), (d, 1, 0, 0, 20), (c, 1, 0, 0, 10)])

    def test_what_cannot_be_used_or_took_nothing_is_passed_over(self):
        self.write("p/a.jsonl", '{"usage" "assistant"\n', said("1", "no time", out=5), said("2", out=True), said("3", out=0, model=SLATE),
                   said("4", out=6), said("5", out=9, kind="user"), said("6", at(9), out=50))
        self.assertEqual(self.models(), [(QUARTZ, 1, 0, 0, 6)])

    def test_a_second_look_reads_what_was_added(self):
        whole = json.dumps(said("2", out=4, model=SLATE)) + "\n"
        self.write("p/a.jsonl", said("1", out=2), whole[:30])
        self.assertEqual(self.models(), [(QUARTZ, 1, 0, 0, 2)])
        self.write("p/a.jsonl", whole[30:], mode="a")
        self.assertEqual(self.models(), [(SLATE, 1, 0, 0, 4), (QUARTZ, 1, 0, 0, 2)])

    def test_with_no_records_or_nothing_within_the_week_there_is_nothing(self):
        self.assertEqual(self.ledger(), ())
        self.write("p/a.jsonl", said("1", at(8), out=5))
        self.assertEqual(self.ledger(), ())
        self.assertEqual(usage_ledger_answers.claude(self.root / "gone", clock=lambda: NOW)(), ())

    def test_the_week_moves_on_with_the_clock(self):
        now = [NOW]
        self.ledger = usage_ledger_answers.claude(self.root, clock=lambda: now[0], breath=0)
        self.write("p/a.jsonl", said("1", at(6), out=5, model=SLATE), said("2", at(0), out=7))
        self.assertEqual(self.models(), [(QUARTZ, 1, 0, 0, 7), (SLATE, 1, 0, 0, 5)])
        now[0] += 86400
        self.assertEqual(self.models(), [(QUARTZ, 1, 0, 0, 7)])


class Codex(Case):
    def setUp(self):
        super().setUp()
        self.ledger = usage_ledger_answers.codex(self.root, clock=lambda: NOW, breath=0)
        self.days = usage_days.codex_days(self.root, clock=lambda: NOW, breath=0)

    def test_each_answer_goes_to_the_model_of_its_turn_by_what_the_sum_has_grown(self):
        self.write("sessions/2026/03/13/rollout-a.jsonl", turn(at(0, 9)), counted(at(0, 9), 10, 2, 100), counted(at(0, 9), 10, 2, 100),
                   turn(at(0, 10), LOOM_MINI), counted(at(0, 10), 15, 3, 160), turn(at(0, 11)), counted(at(0, 11), 40, 9, 400))
        self.assertEqual(self.models(), [(LOOM, 2, 375, 340, 8), (LOOM_MINI, 1, 65, 60, 1)])
        self.same_days(self.days)

    def test_a_log_that_goes_on_from_another_session_brings_only_its_own_answers(self):
        self.write("sessions/2026/03/13/rollout-b.jsonl", turn(at(0)), counted(at(0), 9000, 900, 50, last=(40, 4, 50)), counted(at(0, 13), 9010, 901, 50))
        self.assertEqual(self.models(), [(LOOM, 2, 100, 50, 5)])
        self.same_days(self.days)

    def test_a_sum_that_starts_over_goes_by_the_last_answer(self):
        self.write("sessions/rollout-a.jsonl", turn(at(0)), counted(at(0), 100, 10), counted(at(0, 13), 5, 1, last=(5, 1, 0)))
        self.assertEqual(self.models(), [(LOOM, 2, 105, 0, 11)])
        self.same_days(self.days)

    def fork(self, *lines):
        start = {"timestamp": moment(0), "type": "session_meta", "payload": {"id": "child", "forked_from_id": "parent"}}
        self.write("sessions/2026/03/13/rollout-parent.jsonl", turn(at(2), LOOM_MINI), counted(at(2), 10, 1), counted(at(2, 13), 25, 2))
        self.write("sessions/2026/03/13/rollout-child.jsonl", start, *lines)

    def test_a_forked_session_counts_only_what_it_goes_on_to_say_and_with_its_own_model(self):
        self.fork(turn(moment(.01), LOOM_MINI), counted(moment(.01), 10, 1), counted(moment(.02), 25, 2),
                  turn(moment(8)), counted(moment(8.5), 32, 4), counted(moment(20), 40, 5))
        self.assertEqual(self.models(), [(LOOM_MINI, 2, 25, 0, 2), (LOOM, 2, 15, 0, 3)])
        self.same_days(self.days)

    def test_a_turn_without_its_details_in_a_forks_copy_still_counts_as_copied(self):
        # Each line of the copy is less than a second after the one before; the first and the last are more than a second apart.
        self.fork(counted(moment(.5), 10, 1), {"timestamp": moment(1.2), "type": "turn_context", "payload": []}, counted(moment(1.9), 25, 2),
                  turn(moment(8)), counted(moment(8.5), 32, 4))
        self.assertEqual(self.models(), [(LOOM_MINI, 2, 25, 0, 2), (LOOM, 1, 7, 0, 2)])
        self.same_days(self.days)

    def test_a_turn_that_names_no_model_is_not_named_and_does_not_borrow_the_one_before(self):
        self.write("sessions/rollout-a.jsonl", counted(at(0, 8), 3), turn(at(0, 9)), counted(at(0, 9), 5),
                   turn(at(0, 10), None), counted(at(0, 10), 9), turn(at(0, 11), ""), counted(at(0, 11), 10),
                   {"timestamp": at(0, 12), "type": "turn_context", "payload": {"model": 7}}, counted(at(0, 12), 12))
        self.assertEqual(self.models(), [(None, 4, 10, 0, 0), (LOOM, 1, 2, 0, 0)])

    def test_the_model_a_turn_named_stays_for_the_whole_turn_and_the_next_turn_without_one_is_not_named(self):
        self.write("sessions/rollout-a.jsonl", turn(at(0, 9)), counted(at(0, 9), 100, 10), turn(at(0, 10), None), counted(at(0, 10), 300, 30, 200))
        week = self.week()
        self.assertEqual(self.models(), [(None, 1, 400, 200, 20), (LOOM, 1, 100, 0, 10)])
        self.assertEqual(sum(day["tokens"] for day in week["days"]), 330)

    def test_two_long_models_that_differ_anywhere_have_a_line_each_under_their_whole_names(self):
        a, b = ("gpt-" + "region-west-" * 6 + variant + "-deployment-v1" for variant in "AB")
        c = "gpt-9.2-" + "x" * 90 + "-c"
        self.write("sessions/rollout-a.jsonl", turn(at(0, 9), a), counted(at(0, 9), 100, 10), turn(at(0, 10), b), counted(at(0, 10), 300, 30),
                   turn(at(0, 11), c), counted(at(0, 11), 301, 30))
        self.assertEqual(self.models(), [(b, 1, 200, 0, 20), (a, 1, 100, 0, 10), (c, 1, 1, 0, 0)])
        self.same_days(self.days)

    def test_a_note_without_a_sum_and_other_files_are_passed_over(self):
        self.write("sessions/rollout-a.jsonl", turn(at()), {"timestamp": at(), "type": "event_msg", "payload": {"type": "token_count", "info": None}})
        self.write("sessions/other.jsonl", turn(at()), counted(at(), 10))
        self.assertEqual(self.ledger(), ())

    def test_two_sessions_that_note_the_same_counts_at_the_same_moment_each_have_their_own(self):
        meta = lambda name: {"timestamp": at(0, 9), "type": "session_meta", "payload": {"id": name}}
        self.write("sessions/rollout-one.jsonl", meta("one"), turn(at(0, 9)), counted(at(0, 9), 100, 10))
        self.write("sessions/rollout-two.jsonl", meta("two"), turn(at(0, 9), LOOM_MINI), counted(at(0, 9), 100, 10))
        self.assertEqual(self.models(), [(LOOM, 1, 100, 0, 10), (LOOM_MINI, 1, 100, 0, 10)], "the same tokens; the names decide")
        self.same_days(self.days)
        self.assertEqual(sum(day["tokens"] for day in self.week()["days"]), 220)

    def test_a_session_found_in_two_places_counts_once(self):
        lines = {"timestamp": at(0, 9), "type": "session_meta", "payload": {"id": "one"}}, turn(at(0, 9)), counted(at(0, 9), 100, 10), counted(at(0, 10), 120, 12)
        self.write("sessions/2026/03/13/rollout-one.jsonl", *lines)
        self.write("archived_sessions/rollout-one.jsonl", *lines)
        self.assertEqual(self.models(), [(LOOM, 2, 120, 0, 12)])
        self.same_days(self.days)

    def test_archived_sessions_count_too(self):
        self.write("archived_sessions/rollout-a.jsonl", turn(at(1)), counted(at(1), 6, 1))
        self.assertEqual(self.models(), [(LOOM, 1, 6, 0, 1)])


if __name__ == "__main__":
    unittest.main()
