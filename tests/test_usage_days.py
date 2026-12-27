"""Tokens by day, added up from made-up records."""
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import tempfile
import unittest

import usage_days

NOW = datetime(2026, 3, 13, 15, 0).timestamp()


def at(days=0, hour=12):
    moment = datetime(2026, 3, 13, hour, 0) - timedelta(days=days)
    return moment.astimezone().isoformat()


def moment(seconds):
    return (datetime(2026, 3, 13, 14, 0) + timedelta(seconds=seconds)).astimezone().isoformat()


def said(name, when, new=0, made=0, out=0, cached=0, kind="assistant"):
    return {"type": kind, "timestamp": when, "requestId": f"r-{name}", "message": {"id": name, "content": "never looked at", "usage": {
        "input_tokens": new, "cache_creation_input_tokens": made, "output_tokens": out, "cache_read_input_tokens": cached}}}


def counted(when, total, last=None, cached=0):
    usage = lambda n: {"input_tokens": n + cached, "cached_input_tokens": cached, "output_tokens": 0, "total_tokens": n + cached}
    return {"timestamp": when, "type": "event_msg", "payload": {"type": "token_count", "info": {
        "total_token_usage": usage(total), **({"last_token_usage": usage(last)} if last is not None else {})}}}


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

    def tokens(self, days):
        return [day["tokens"] for day in days()]


class Claude(Case):
    def setUp(self):
        super().setUp()
        self.days = usage_days.claude_days(self.root, clock=lambda: NOW, breath=0)

    def test_answers_are_added_up_by_day_with_today_last(self):
        self.write("p/a.jsonl", said("1", at(2), new=10, made=20, out=5), said("2", at(0), out=7), said("3", at(0), out=1))
        self.assertEqual(self.tokens(self.days), [0, 0, 0, 0, 35, 0, 8])
        self.assertEqual([self.days()[0]["date"], self.days()[-1]["date"]], ["2026-03-07", "2026-03-13"])

    def test_what_is_read_again_from_the_cache_does_not_count(self):
        self.write("p/a.jsonl", said("1", at(), out=3, cached=1_000_000))
        self.assertEqual(self.tokens(self.days)[-1], 3)

    def test_an_answer_written_down_several_times_or_in_two_files_counts_once_and_whole(self):
        self.write("p/a.jsonl", said("1", at(), out=2), said("1", at(), out=9))
        self.write("p/b/subagents/c.jsonl", said("1", at(), out=9), said("2", at(), out=1))
        self.assertEqual(self.tokens(self.days)[-1], 10)

    def test_a_second_look_reads_what_was_added_and_waits_for_a_line_to_be_whole(self):
        whole = json.dumps(said("2", at(), out=4)) + "\n"
        self.write("p/a.jsonl", said("1", at(), out=2), whole[:30])
        self.assertEqual(self.tokens(self.days)[-1], 2)
        self.write("p/a.jsonl", whole[30:], mode="a")
        self.assertEqual(self.tokens(self.days)[-1], 6)

    def test_what_cannot_be_used_is_passed_over(self):
        self.write("p/a.jsonl", '{"usage" "assistant"\n', '["usage","assistant"]\n', said("1", "no time", out=5), said("2", at(), out=True), said("7", at(), out=10 ** 15),
                   said("3", at(), out=-4), said("4", at(), out=6), said("5", at(), out=9, kind="user"), said("6", at(9), out=50))
        self.assertEqual(self.tokens(self.days), [0, 0, 0, 0, 0, 0, 6])

    def test_with_no_records_there_is_nothing(self):
        self.assertEqual(self.days(), ())
        self.assertEqual(usage_days.claude_days(self.root / "gone", clock=lambda: NOW)(), ())

    def test_the_days_move_on_with_the_clock(self):
        now = [NOW]
        days = usage_days.claude_days(self.root, clock=lambda: now[0], breath=0)
        self.write("p/a.jsonl", said("1", at(6), out=5), said("2", at(0), out=7))
        self.assertEqual(self.tokens(days), [5, 0, 0, 0, 0, 0, 7])
        now[0] += 86400
        self.assertEqual(self.tokens(days), [0, 0, 0, 0, 0, 7, 0])


class Codex(Case):
    def setUp(self):
        super().setUp()
        self.days = usage_days.codex_days(self.root, clock=lambda: NOW, breath=0)

    def test_a_session_counts_by_what_its_sum_has_grown_and_a_repeated_note_adds_nothing(self):
        self.write("sessions/2026/03/12/rollout-a.jsonl", counted(at(1), 10, 10), counted(at(1, 13), 10, 10), counted(at(0), 25, 15, cached=500))
        self.assertEqual(self.tokens(self.days)[-2:], [10, 15])

    def test_a_log_that_goes_on_from_another_session_brings_only_its_own_answers(self):
        self.write("sessions/2026/03/13/rollout-b.jsonl", counted(at(0), 9000, 40), counted(at(0, 13), 9010, 10))
        self.assertEqual(self.tokens(self.days)[-1], 50)

    def fork(self, *lines, **meta):
        start = {"timestamp": moment(0), "type": "session_meta", "payload": {"id": "child", "forked_from_id": "parent", **meta}}
        self.write("sessions/2026/03/13/rollout-parent.jsonl", counted(at(2), 10, 10), counted(at(2, 13), 25, 15))
        self.write("sessions/2026/03/13/rollout-child.jsonl", start, *lines)

    def test_a_forked_session_does_not_count_the_history_it_copied_under_new_times(self):
        self.fork(counted(moment(.01), 10, 10), counted(moment(.02), 25, 15))
        self.assertEqual(self.tokens(self.days), [0, 0, 0, 0, 25, 0, 0])

    def test_what_a_forked_session_goes_on_to_say_counts(self):
        self.fork(counted(moment(.01), 10, 10), counted(moment(.02), 25, 15), {"timestamp": moment(8), "type": "event_msg", "payload": {"type": "task_started"}},
                  counted(moment(8.5), 32, 7), counted(moment(20), 40, 8))
        self.assertEqual(self.tokens(self.days), [0, 0, 0, 0, 25, 0, 15])

    def test_a_fork_that_says_where_its_own_part_begins_is_taken_at_its_word(self):
        line = lambda ordinal, when, *sums: {**counted(moment(when), *sums), "ordinal": ordinal}
        self.fork(line(1, .01, 10, 10), line(2, 30, 25, 15), line(3, 30.1, 32, 7), forked_from_ordinal_exclusive=3)
        self.assertEqual(self.tokens(self.days), [0, 0, 0, 0, 25, 0, 7])

    def test_a_session_that_is_no_fork_counts_from_its_first_moment(self):
        start = {"timestamp": moment(0), "type": "session_meta", "payload": {"id": "own"}}
        self.write("sessions/rollout-own.jsonl", start, counted(moment(.1), 6, 6))
        self.assertEqual(self.tokens(self.days)[-1], 6)

    def test_a_sum_that_starts_over_goes_by_the_last_answer(self):
        self.write("sessions/rollout-a.jsonl", counted(at(0), 100, 100), counted(at(0, 13), 5, 5))
        self.assertEqual(self.tokens(self.days)[-1], 105)

    def test_the_sum_is_remembered_between_two_looks(self):
        self.write("sessions/rollout-a.jsonl", counted(at(0), 100, 100))
        self.assertEqual(self.tokens(self.days)[-1], 100)
        self.write("sessions/rollout-a.jsonl", counted(at(0, 13), 130, 30), mode="a")
        self.assertEqual(self.tokens(self.days)[-1], 130)

    def test_two_sessions_that_note_the_same_sum_at_the_same_moment_both_count(self):
        meta = lambda name: {"timestamp": at(), "type": "session_meta", "payload": {"id": name}}
        self.write("sessions/rollout-one.jsonl", meta("one"), counted(at(), 110))
        self.write("sessions/rollout-two.jsonl", meta("two"), counted(at(), 110, cached=50))
        self.assertEqual(self.tokens(self.days)[-1], 220)

    def test_two_sessions_count_apart_even_where_all_their_counts_are_the_same(self):
        meta = lambda name: {"timestamp": at(), "type": "session_meta", "payload": {"id": name}}
        self.write("sessions/rollout-one.jsonl", meta("one"), counted(at(), 110, cached=50))
        self.write("sessions/rollout-two.jsonl", meta("two"), counted(at(), 110, cached=50))
        self.assertEqual(self.tokens(self.days)[-1], 220)

    def test_logs_that_do_not_say_their_session_go_by_their_files_name(self):
        lines = counted(at(), 110, cached=50), counted(at(0, 13), 130, cached=50)
        self.write("sessions/rollout-one.jsonl", *lines)
        self.write("sessions/rollout-two.jsonl", *lines)
        self.write("archived_sessions/rollout-one.jsonl", *lines)
        self.assertEqual(self.tokens(self.days)[-1], 260, "two files, one of them also archived")

    def test_a_session_found_in_two_places_counts_once(self):
        lines = {"timestamp": at(), "type": "session_meta", "payload": {"id": "one"}}, counted(at(), 110, cached=50), counted(at(0, 13), 130, cached=50)
        self.write("sessions/2026/03/13/rollout-one.jsonl", *lines)
        self.write("archived_sessions/rollout-one.jsonl", *lines)
        self.assertEqual(self.tokens(self.days)[-1], 130)

    def test_a_note_without_a_sum_and_other_files_are_passed_over(self):
        self.write("sessions/rollout-a.jsonl", {"timestamp": at(), "type": "event_msg", "payload": {"type": "token_count", "info": None}})
        self.write("sessions/other.jsonl", counted(at(), 10, 10))
        self.assertEqual(self.days(), ())


if __name__ == "__main__":
    unittest.main()
