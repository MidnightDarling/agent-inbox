"""What Antigravity did in the last seven days, added up from made-up logs in a throwaway folder."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import usage_ledger

NOW = datetime(2026, 3, 13, 15, 0).timestamp()
NEON, CARBON = "gemini-4-neon-xhigh", "gemini-4-carbon-high"


def talk(number):
    return f"00000000-0000-4000-8000-{number:012d}"


def at(days=0, hour=12):
    """A moment some days back, as the log writes one: in UTC, with a Z."""
    moment = datetime(2026, 3, 13, hour, 0) - timedelta(days=days)
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def step(when=None, new=0, cached=0, out=0, model=NEON, **more):
    return {"type": "PLANNER_RESPONSE", "created_at": at() if when is None else when, "model": model, "input_tokens": new,
            "cache_read_tokens": cached, "output_tokens": out, "content": "private words", "thinking": "private words",
            "tool_calls": [{"args": "private words"}], **more}


def compacted(when=None, **more):
    """What the app writes when it has compacted a long conversation by itself: the tokens that took, and no model."""
    return {name: value for name, value in {**step(when, **more), "type": "CHECKPOINT"}.items() if name != "model" or "model" in more}


class Case(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.now = NOW
        self.ledger = self.reader()

    def reader(self):
        return usage_ledger.antigravity(self.root, clock=lambda: self.now, breath=0)

    def log(self, name):
        return self.root / "brain" / (talk(name) if isinstance(name, int) else name) / ".system_generated" / "logs" / "transcript.jsonl"

    def write(self, name, *lines, mode="w", touched=NOW):
        path = self.log(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open(mode, encoding="utf8", newline="") as file:
            file.write("".join(line if isinstance(line, str) else json.dumps(line) + "\n" for line in lines))
        os.utime(path, (touched, touched))
        return path

    def listed(self, *rows):
        """The app's list of conversations: each a number, or a number and how deep it is nested."""
        with closing(sqlite3.connect(self.root / "conversation_summaries.db")) as c, c:
            c.execute("create table if not exists conversation_summaries(conversation_id text, nesting_depth integer)")
            c.execute("delete from conversation_summaries")
            c.executemany("insert into conversation_summaries values(?,?)", [(talk(row), 0) if isinstance(row, int) else (talk(row[0]), row[1]) for row in rows])

    def week(self, ledger=None):
        found = (ledger or self.ledger)()
        self.assertEqual(len(found), 1, "there is something to tell")
        return found[0]

    def tokens(self, ledger=None):
        return [day["tokens"] for day in self.week(ledger)["days"]]


class Sums(Case):
    def test_what_the_model_was_given_is_new_and_cached_together_and_the_cached_part_is_told_apart(self):
        self.write(1, step(new=100, cached=700, out=30, cache_write_tokens=200), step(new=5, cached=15, out=1))
        week = self.week()
        self.assertEqual({name: week[name] for name in ("steps", "in", "cached", "out")}, {"steps": 2, "in": 1020, "cached": 715, "out": 31})

    def test_the_days_leave_out_what_was_read_again_from_the_cache_as_they_do_for_the_other_apps(self):
        self.write(1, step(at(2), new=100, cached=9000, out=30, cache_write_tokens=200), step(at(0), cached=9000, out=7))
        self.assertEqual(self.tokens(), [0, 0, 0, 0, 330, 0, 7])
        self.assertEqual([self.week()["days"][at]["date"] for at in (0, -1)], ["2026-03-07", "2026-03-13"])

    def test_a_step_belongs_to_the_day_it_was_on_here_not_in_utc(self):
        self.write(1, step(at(1, hour=23), out=5), step(at(0, hour=0), out=7))
        self.assertEqual(self.tokens()[-2:], [5, 7])

    def test_each_model_has_its_own_sum_the_one_that_used_most_first(self):
        self.write(1, step(new=30, out=1, model=CARBON), step(new=20, cached=5, out=1, model=CARBON), step(new=5, cached=900, out=2))
        self.write(2, step(new=1, out=1, model=None), step(new=1, model=""), step(out=1, model=7))
        self.assertEqual(self.week()["models"], [
            {"name": CARBON, "steps": 2, "in": 55, "cached": 5, "out": 2},
            {"name": NEON, "steps": 1, "in": 905, "cached": 900, "out": 2},
            {"name": None, "steps": 3, "in": 2, "cached": 0, "out": 2}], "by what the days count: reading a cache again is not using much")

    def test_what_the_app_took_to_compact_a_conversation_counts_like_a_step_and_is_no_models(self):
        self.write(1, step(new=100, cached=50, out=10), compacted(new=40, cached=500, out=6), compacted(at(1), out=4), step(new=1, model=None))
        week = self.week()
        self.assertEqual(self.tokens()[-2:], [4, 157])
        self.assertEqual((week["steps"], week["in"], week["cached"], week["out"]), (4, 691, 550, 20))
        self.assertEqual(week["compacting"], {"steps": 2, "in": 540, "cached": 500, "out": 10})
        self.assertEqual([(model["name"], model["steps"]) for model in week["models"]], [(NEON, 1), (None, 1)], "a step that names no model is something else")

    def test_where_nothing_was_compacted_or_it_took_nothing_there_is_nothing_to_tell_of_it(self):
        self.write(1, step(out=3))
        self.assertIsNone(self.week()["compacting"])
        self.write(1, step(out=3), compacted(), {"type": "CHECKPOINT", "content": "private words"}, touched=NOW + 1)
        self.assertEqual((self.week()["compacting"], self.week()["steps"]), (None, 1))

    def test_compacting_that_names_its_model_is_that_models(self):
        self.write(1, step(out=3), compacted(out=5, model=CARBON))
        self.assertEqual(([model["name"] for model in self.week()["models"]], self.week()["compacting"]), ([CARBON, NEON], None))

    @unittest.skipUnless(hasattr(time, "tzset"), "the zone cannot be changed while a program runs there")
    def test_the_days_are_those_of_this_computers_clock_wherever_it_stands(self):
        self.addCleanup(time.tzset)
        self.now = datetime(2026, 3, 13, 8, 0, tzinfo=timezone.utc).timestamp()
        # The two steps lie on both sides of midnight in Auckland, and in one night in Honolulu, where it is still the day before.
        self.write(1, step("2026-03-12T10:30:00Z", out=5), step("2026-03-12T11:30:00Z", out=7), touched=self.now)
        for zone, today, last in (("Pacific/Auckland", "2026-03-13", [5, 7]), ("Pacific/Honolulu", "2026-03-12", [0, 12])):
            with self.subTest(zone=zone), patch.dict(os.environ, TZ=zone):
                time.tzset()
                days = self.week(self.reader())["days"]
                self.assertEqual((days[-1]["date"], [day["tokens"] for day in days[-2:]]), (today, last))

    def test_a_step_that_took_nothing_is_none(self):
        self.write(1, step(), step(out=3))
        self.assertEqual(self.week()["steps"], 1)

    def test_with_no_records_there_is_nothing(self):
        self.assertEqual(self.ledger(), ())
        self.write(1, step())
        self.write(2, {"type": "USER_INPUT", "created_at": at(), "input_tokens": 9})
        self.assertEqual(self.ledger(), ())


class Parts(Case):
    def test_a_log_the_list_does_not_name_is_the_work_of_a_subagent(self):
        self.listed(1, 2, (4, 1))
        self.write(1, step(new=10, cached=30, out=2))
        self.write(2, step(new=1))
        self.write(3, step(new=5, out=1), step(new=5, out=1))
        self.write(4, step(out=1))
        week = self.week()
        self.assertEqual(week["parts"], {
            "own": {"conversations": 2, "steps": 2, "in": 41, "cached": 30, "out": 2},
            "others": {"conversations": 2, "steps": 3, "in": 10, "cached": 0, "out": 3}})

    def test_what_compacting_took_belongs_to_the_conversation_that_was_compacted(self):
        self.listed(1)
        self.write(1, step(out=2), compacted(new=10, out=1))
        self.write(2, step(out=5), compacted(new=20, out=3))
        parts = self.week()["parts"]
        self.assertEqual([(parts[who]["steps"], parts[who]["in"], parts[who]["out"]) for who in ("own", "others")], [(2, 10, 3), (2, 20, 8)])

    def test_only_conversations_with_something_in_these_days_are_counted(self):
        self.listed(1, 2, 3)
        self.write(1, step(out=1))
        self.write(2, step(at(9), out=1))
        self.assertEqual({name: part["conversations"] for name, part in self.week()["parts"].items()}, {"own": 1, "others": 0})

    def test_an_id_is_the_same_in_large_and_in_small_letters(self):
        one, two = "ABCDEF00-0000-4000-8000-000000000001", "abcdef00-0000-4000-8000-000000000002"
        self.listed()
        with closing(sqlite3.connect(self.root / "conversation_summaries.db")) as c, c:
            c.executemany("insert into conversation_summaries values(?,0)", [(one.lower(),), (two.upper(),)])
        self.write(one, step(out=1))
        self.write(two, step(out=1))
        self.assertEqual(self.week()["parts"]["own"]["conversations"], 2)

    def test_as_long_as_the_list_cannot_be_read_nobody_is_called_a_subagent(self):
        self.write(1, step(out=1))
        self.assertIsNone(self.week()["parts"], "there is no list")
        self.listed(1)
        self.assertEqual(self.week()["parts"]["own"]["steps"], 1)
        (self.root / "conversation_summaries.db").write_bytes(b"not a database, just now")
        self.write(2, step(out=1))
        self.assertEqual({name: part["steps"] for name, part in self.week()["parts"].items()}, {"own": 1, "others": 1}, "the last list stands")

    def test_the_list_is_only_read(self):
        self.listed(1)
        before = (self.root / "conversation_summaries.db").read_bytes()
        self.write(1, step(out=1))
        # `feeds.db` opens another app's database for reading and in no other way.
        with patch.object(usage_ledger.feeds, "db", wraps=usage_ledger.feeds.db) as opened, patch.object(usage_ledger.sqlite3, "connect", wraps=sqlite3.connect) as connected:
            self.week()
        opened.assert_called_once_with(self.root / "conversation_summaries.db")
        self.assertEqual({call.args[0].partition("?")[2].partition("&")[0] for call in connected.call_args_list}, {"mode=ro"})
        self.assertEqual((self.root / "conversation_summaries.db").read_bytes(), before)
        self.assertEqual(sorted(path.name for path in self.root.iterdir()), ["brain", "conversation_summaries.db"])


class Following(Case):
    """A log grows while its conversation runs. What was read is not read again."""

    def test_a_second_look_reads_what_was_added_and_waits_for_a_line_to_be_whole(self):
        whole = json.dumps(step(out=4)) + "\n"
        self.write(1, step(out=2), whole[:40])
        self.assertEqual(self.tokens()[-1], 2)
        self.write(1, whole[40:], mode="a")
        self.assertEqual(self.tokens()[-1], 6)
        self.assertEqual(self.week()["steps"], 2)

    def test_a_log_that_did_not_change_is_not_opened_again(self):
        self.write(1, step(out=2))
        before = self.week()
        with patch.object(Path, "open", side_effect=AssertionError("opened again")):
            self.assertEqual(self.week(), before)

    def read(self):
        """How many lines the next look goes through, and what today comes to then."""
        with patch.object(usage_ledger, "_step", wraps=usage_ledger._step) as lines:
            return lines, self.tokens()[-1]

    def test_only_what_was_added_to_a_log_is_read(self):
        self.write(1, step(out=2), step(out=3))
        self.week()
        self.write(1, step(out=4), mode="a", touched=NOW + 1)
        lines, today = self.read()
        self.assertEqual((lines.call_count, today), (1, 9))

    def test_so_it_is_when_a_line_came_between_the_look_at_a_log_and_its_reading(self):
        self.write(1, step(out=2))
        opening = Path.open

        def grown(place, *how):
            with patch.object(Path, "open", opening):
                self.write(1, step(out=3), mode="a", touched=NOW + 1)
            return opening(place, *how)
        with patch.object(Path, "open", grown):
            self.assertEqual(self.ledger()[0]["out"], 5)
        lines, today = self.read()
        self.assertEqual((lines.call_count, today), (0, 5))

    def test_a_log_that_was_written_anew_at_the_same_length_is_read_from_its_start(self):
        self.write(1, step(out=2), step(out=7))
        self.assertEqual(self.tokens()[-1], 9)
        self.write(1, step(out=5), step(out=7), touched=NOW + 1)
        self.assertEqual((self.tokens()[-1], self.week()["steps"]), (12, 2), "though its last line is as it was")

    def test_another_file_in_the_place_of_a_log_is_read_from_its_start(self):
        path = self.write(1, step(out=2), step(out=7))
        self.assertEqual(self.tokens()[-1], 9)
        os.replace(self.write(2, step(out=5), step(out=7), step(out=1)), path)
        self.assertEqual((self.tokens()[-1], self.week()["steps"]), (13, 3), "though it is longer and the line read last is where it was")

    def test_a_log_that_became_shorter_is_read_from_its_start_and_what_it_held_before_is_gone(self):
        self.write(1, step(out=2), step(out=3))
        self.assertEqual(self.tokens()[-1], 5)
        self.write(1, step(out=9))
        self.assertEqual((self.tokens()[-1], self.week()["steps"]), (9, 1))

    def test_a_log_that_was_cut_back_and_has_grown_past_the_old_mark_is_read_from_its_start(self):
        # The user takes a conversation back to an earlier step and goes on from there, all between two looks.
        self.write(1, step(out=100), step(out=100))
        self.assertEqual(self.tokens()[-1], 200)
        self.write(1, step(out=100), *(step(out=1) for _ in range(5)))
        self.assertEqual((self.tokens()[-1], self.week()["steps"]), (105, 6))
        self.write(1, step(out=1), mode="a")
        self.assertEqual((self.tokens()[-1], self.week()["steps"]), (106, 7), "and from there it goes on as any other")

    def test_a_reading_that_breaks_off_counts_nothing_twice(self):
        self.write(1, step(out=1))
        self.week()
        path = self.write(1, step(out=2), step(out=4), mode="a")
        opening = Path.open

        def breaks_off(place, *how):
            whole = opening(place, *how)

            class Broken:
                seek, read = whole.seek, whole.read

                def __iter__(self):
                    yield whole.readline()
                    raise OSError("the disk went away")

                def __enter__(self):
                    return self

                def __exit__(self, *_):
                    whole.close()
            return Broken()
        with patch.object(Path, "open", breaks_off):
            self.assertEqual(self.tokens()[-1], 1)
        self.assertEqual((self.tokens()[-1], self.week()["steps"], path.exists()), (7, 3, True))

    def test_a_conversation_that_was_deleted_is_no_longer_counted(self):
        self.write(1, step(out=2))
        path = self.write(2, step(out=5))
        self.assertEqual(self.tokens()[-1], 7)
        path.unlink()
        self.assertEqual((self.tokens()[-1], self.week()["steps"]), (2, 1))

    def test_a_log_that_cannot_be_read_just_then_keeps_what_was_read_of_it(self):
        self.write(1, step(out=2))
        self.week()
        self.write(1, step(out=3), mode="a")
        with patch.object(Path, "open", side_effect=PermissionError):
            self.assertEqual(self.tokens()[-1], 2)
        self.assertEqual(self.tokens()[-1], 5)

    def test_the_days_move_on_with_the_clock_and_every_sum_with_them(self):
        self.listed(1)
        self.write(1, step(at(6), new=5, model=CARBON), step(at(0), new=7))
        self.assertEqual(self.tokens(), [5, 0, 0, 0, 0, 0, 7])
        self.now += 86400
        week = self.week()
        self.assertEqual([day["tokens"] for day in week["days"]], [0, 0, 0, 0, 0, 7, 0])
        self.assertEqual((week["in"], week["steps"], week["parts"]["own"]["in"], [model["name"] for model in week["models"]]), (7, 1, 7, [NEON]))

    def test_a_log_last_touched_before_these_days_is_not_opened(self):
        self.write(1, step(out=2), touched=NOW - 8 * 86400)
        self.assertEqual(self.ledger(), ())

    def test_a_step_dated_tomorrow_counts_tomorrow(self):
        self.write(1, step(at(0), out=1), step(at(-1), out=5))
        self.assertEqual((self.tokens()[-1], self.week()["steps"]), (1, 1))
        self.now += 86400
        self.assertEqual((self.tokens()[-2:], self.week()["steps"]), ([1, 5], 2))


class Trust(Case):
    """The logs are another program's. What makes no sense in them is passed over, and nothing but numbers is taken."""

    def test_what_cannot_be_used_is_passed_over(self):
        self.write(1, '{"PLANNER_RESPONSE"\n', '["PLANNER_RESPONSE"]\n', '"PLANNER_RESPONSE"\n', step("no time", out=5), step(7, out=5),
                   {"type": "PLANNER_RESPONSE", "output_tokens": 5}, step(out=6),
                   {**step(out=50), "type": "SYSTEM_MESSAGE", "content": ["PLANNER_RESPONSE"]})
        self.assertEqual((self.tokens()[-1], self.week()["steps"]), (6, 1))

    def test_a_count_that_is_none_is_taken_for_nothing(self):
        self.write(1, step(new=True, cached=-5, out="9", cache_write_tokens=2.5), step(new=3, cached=None, out=1))
        self.assertEqual({name: self.week()[name] for name in ("steps", "in", "cached", "out")}, {"steps": 1, "in": 3, "cached": 0, "out": 1})

    def test_numbers_no_step_can_take_and_names_without_end_do_not_reach_the_page(self):
        # A count of thousands of digits could not even be written down again, and would cost the page every app's usage.
        self.write(1, step(new=int("9" * 4000), out=10 ** 15), step(out=3, model="m" * 5000))
        week = self.week()
        self.assertEqual((week["steps"], week["out"]), (1, 3))
        self.assertEqual(week["models"][0]["name"], "m" * 80)

    def test_nothing_that_was_said_is_kept(self):
        self.listed(1)
        self.write(1, step(out=1))
        self.assertNotIn("private words", repr(self.week()))
        self.assertNotIn("private words", repr(self.ledger._known))

    def test_only_folders_named_like_a_conversation_and_plain_files_are_read(self):
        self.write("notes", step(out=1))
        self.write(talk(1) + "x", step(out=1))
        self.assertEqual(self.ledger(), ())
        self.log(2).mkdir(parents=True)
        (self.root / "brain" / talk(3)).write_text("a file", "utf8")
        self.assertEqual(self.ledger(), ())

    @unittest.skipIf(sys.platform == "win32", "making links takes a right of its own there")
    def test_a_link_is_not_followed(self):
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        (elsewhere / "transcript.jsonl").write_text(json.dumps(step(out=1)) + "\n", "utf8")
        self.log(1).parent.mkdir(parents=True)
        self.log(1).symlink_to(elsewhere / "transcript.jsonl")
        self.write(2, step(out=5))
        (self.root / "brain" / talk(3)).symlink_to(self.root / "brain" / talk(2), target_is_directory=True)
        # Nor is one in between, where a log would be that is a plain file.
        for number, inner in ((4, ".system_generated"), (5, ".system_generated/logs")):
            place = self.root / "brain" / talk(number) / inner
            place.parent.mkdir(parents=True)
            place.symlink_to(self.root / "brain" / talk(2) / inner, target_is_directory=True)
        self.assertEqual((self.tokens()[-1], self.week()["steps"]), (5, 1))

    def test_records_that_may_not_be_looked_at_are_an_error_and_not_a_week_without_work(self):
        self.write(1, step(out=1))
        with patch.object(usage_ledger.os, "scandir", side_effect=PermissionError), self.assertRaises(PermissionError):
            self.ledger()


if __name__ == "__main__":
    unittest.main()
