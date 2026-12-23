"""What Hermes did in the last seven days, added up from made-up records in a throwaway folder."""
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import desktop_feeds
import usage_ledger_hermes

NOW = datetime(2026, 3, 13, 15, 0).timestamp()
FLASH, PRO = "k3.2-flash", "k3.1-pro"


def at(days=0, hour=12):
    """A moment some days back, as Hermes writes one: in seconds."""
    return (datetime(2026, 3, 13, hour, 0) - timedelta(days=days)).timestamp()


class Case(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(desktop_feeds, "HERMES_DB", self.root / "state.db"))
        self.now = NOW
        self.ledger = usage_ledger_hermes.hermes(clock=lambda: self.now, breath=0)

    def record(self, agent=None):
        """The record of one of Hermes's agents, the main one without a name."""
        folder = self.root / "profiles" / agent if agent else self.root
        folder.mkdir(parents=True, exist_ok=True)
        return folder / "state.db"

    def write(self, sql, *rows, agent=None):
        with closing(sqlite3.connect(self.record(agent))) as c, c:
            c.executescript("""CREATE TABLE IF NOT EXISTS session_model_usage(session_id TEXT, model TEXT, task TEXT, api_call_count INTEGER,
                                 input_tokens INTEGER, output_tokens INTEGER, cache_read_tokens INTEGER, cache_write_tokens INTEGER, first_seen REAL, last_seen REAL);
                               CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, session_id TEXT, role TEXT, content TEXT, timestamp REAL);""")
            c.executemany(sql, rows)

    def talk(self, name, *, model=FLASH, calls=1, new=0, cached=0, kept=0, out=0, first=None, last=None, task="", agent=None):
        """The sums of one conversation with one model, all of today's noon unless told otherwise."""
        last = at() if last is None else last
        self.write("INSERT INTO session_model_usage VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (name, model, task, calls, new, out, cached, kept, last if first is None else first, last), agent=agent)

    def replies(self, name, *times, role="assistant", agent=None):
        self.write("INSERT INTO messages(session_id, role, content, timestamp) VALUES (?,?,'private words',?)", *((name, role, time) for time in times), agent=agent)

    def week(self):
        found = self.ledger()
        self.assertEqual(len(found), 1, "there is something to tell")
        return found[0]

    def tokens(self):
        return [day["tokens"] for day in self.week()["days"]]


class Days(Case):
    def test_each_day_has_its_tokens_today_last_without_what_was_read_again_from_a_cache(self):
        self.talk("a", calls=3, new=100, cached=9000, kept=20, out=5)
        self.talk("b", new=40, out=2, last=at(6))
        self.talk("c", new=7, last=at(2, 0))
        self.assertEqual(self.tokens(), [42, 0, 0, 0, 7, 0, 125])
        self.assertEqual(self.week()["days"][0]["date"], "2026-03-07")
        self.assertEqual((self.week()["steps"], self.week()["in"], self.week()["cached"], self.week()["out"]), (5, 9167, 9000, 7))

    def test_what_is_older_than_the_week_or_dated_ahead_is_left_out(self):
        self.talk("old", new=500, last=at(7, 23))
        self.assertEqual(self.ledger(), ())
        self.talk("ahead", new=500, last=at(-1))
        self.assertEqual(self.ledger(), ())
        self.talk("now", new=1)
        self.assertEqual(self.tokens(), [0, 0, 0, 0, 0, 0, 1])

    def test_without_a_record_there_is_nothing_to_tell(self):
        self.assertEqual(self.ledger(), ())
        self.assertFalse(self.record().exists(), "and none is made")

    def test_the_week_moves_on_with_the_clock(self):
        self.talk("a", new=9, last=at(6))
        self.assertEqual(self.tokens()[0], 9)
        self.now += 86400
        self.assertEqual(self.ledger(), ())


class OverSeveralDays(Case):
    """Hermes keeps one sum for a whole conversation. Where that ran over midnight, its replies tell how much belongs to which day."""

    def test_it_is_shared_out_by_the_replies_of_each_day(self):
        self.talk("a", calls=4, new=800, cached=4000, out=80, first=at(2), last=at())
        self.replies("a", at(2), at(2, 13), at(1), at())
        self.assertEqual(self.tokens(), [0, 0, 0, 0, 440, 220, 220])
        self.assertEqual((self.week()["steps"], self.week()["in"], self.week()["cached"], self.week()["out"]), (4, 4800, 4000, 80))
        self.assertIs(self.week()["spread"], True)

    def test_nothing_is_lost_or_made_up_where_it_does_not_come_out_even(self):
        self.talk("a", calls=1, new=100, cached=11, kept=3, out=7, first=at(2), last=at())
        self.replies("a", at(2), at(1), at())
        self.assertEqual(sum(self.tokens()), 110)
        week = self.week()
        self.assertEqual((week["steps"], week["in"], week["cached"], week["out"]), (1, 114, 11, 7))

    def test_only_its_part_in_the_week_counts(self):
        self.talk("a", calls=4, new=400, first=at(8), last=at(5))
        self.replies("a", at(8), at(8, 13), at(7), at(5))
        self.assertEqual(self.tokens(), [0, 100, 0, 0, 0, 0, 0])
        self.assertEqual([(model["name"], model["in"], model["steps"]) for model in self.week()["models"]], [(FLASH, 100, 1)])

    def test_what_the_user_wrote_and_what_another_conversation_said_do_not_count(self):
        self.talk("a", new=100, first=at(1), last=at())
        self.replies("a", at(1))
        self.replies("a", at(), at(0, 13), role="user")
        self.replies("b", at(), at(0, 13))
        self.assertEqual(self.tokens()[-2:], [100, 0])

    def test_replies_from_before_and_after_a_model_was_at_work_are_not_its_own(self):
        self.talk("a", model=PRO, new=9, last=at(5))
        self.talk("a", new=100, first=at(3), last=at(2))
        self.talk("a", model=PRO, new=10, last=at())
        self.replies("a", at(5), at(5, 13), at(3), at(2), at(), at(0, 13))
        self.assertEqual(self.tokens(), [0, 9, 0, 50, 50, 0, 10])

    def test_without_any_reply_left_it_stands_where_it_last_went_on(self):
        self.talk("a", new=100, first=at(3), last=at(1))
        self.assertEqual(self.tokens()[-2:], [100, 0])

    def test_one_that_stayed_within_a_day_is_exact_and_says_so(self):
        self.talk("a", new=100, first=at(0, 1), last=at(0, 14))
        self.assertIs(self.week()["spread"], False)

    def test_midnight_is_the_one_of_this_computer(self):
        self.talk("a", new=100, first=at(1, 23), last=at(0, 0))
        self.replies("a", at(1, 23), at(0, 0))
        self.assertEqual(self.tokens()[-2:], [50, 50])


class Models(Case):
    def names(self):
        return [(model["name"], model["in"] - model["cached"] + model["out"]) for model in self.week()["models"]]

    def test_the_model_that_used_most_comes_first_over_all_conversations_and_agents(self):
        self.talk("a", model=PRO, new=10)
        self.talk("a", new=5, out=1)
        self.talk("b", new=8, agent="scout")
        self.talk("c", model=PRO, new=2, agent="muse")
        self.assertEqual(self.names(), [(FLASH, 14), (PRO, 12)])
        self.assertEqual((self.week()["parts"], self.week()["compacting"]), (None, None))

    def test_a_model_has_one_name_whoever_it_was_had_from(self):
        self.talk("a", model="z-ai/glm-5.2", new=3)
        self.talk("b", model="glm-5.2", new=4)
        self.talk("c", model="/Users/somebody/models/own.gguf", new=1)
        self.talk("d", model="C:\\Users\\somebody\\models\\own.gguf", new=1)
        self.assertEqual(self.names(), [("glm-5.2", 7), ("own.gguf", 2)])

    def test_what_hermes_did_on_the_side_counts_for_the_model_that_did_it(self):
        self.talk("a", new=3)
        self.talk("a", new=4, task="compression")
        self.assertEqual(self.names(), [(FLASH, 7)])

    def test_one_without_a_name_is_kept_apart(self):
        for model in ("", None, "vendor/"):
            self.talk("a", model=model, new=1)
        self.assertEqual(self.names(), [(None, 3)])

    def test_a_name_is_not_taken_at_any_length(self):
        self.talk("a", model="m" * 500, new=1)
        self.assertEqual(len(self.names()[0][0]), usage_ledger_hermes.NAME)


class Records(Case):
    def test_counts_that_make_no_sense_are_left_out(self):
        self.talk("a", new=-5, out="many", cached=None, kept=10 ** 15, calls=1)
        self.assertEqual(self.ledger(), ())
        self.talk("b", new=3, out=-1, calls=None)
        self.assertEqual((self.tokens()[-1], self.week()["steps"]), (3, 1), "what took tokens was a step")

    def test_times_that_make_no_sense_are_left_out(self):
        for first, last in ((None, "soon"), (None, 1e30), (at(1), float("inf"))):
            self.talk("a", new=5, first=first or at(), last=last)
        self.talk("b", new=1, first="soon", last=at())
        self.assertEqual(self.tokens(), [0, 0, 0, 0, 0, 0, 1], "one that began nobody knows when stands where it last went on")

    def test_an_agent_from_an_older_hermes_without_these_sums_does_not_hold_up_the_others(self):
        with closing(sqlite3.connect(self.record("old"))) as c, c:
            c.execute("CREATE TABLE messages(id, session_id, role, timestamp)")
        self.record("broken").write_bytes(b"no database at all, but long enough to be looked at" * 20)
        self.talk("a", new=5, agent="scout")
        self.assertEqual(self.tokens()[-1], 5)

    def test_a_record_that_cannot_be_read_for_once_keeps_what_was_known_of_it(self):
        self.talk("a", new=5)
        self.talk("b", new=7, agent="scout")
        self.assertEqual(self.tokens()[-1], 12)
        real = desktop_feeds.db

        def held(path):
            if path == self.record("scout"):
                raise sqlite3.DatabaseError("held by somebody else")
            return real(path)
        self.talk("a", new=1)
        self.talk("c", new=2, agent="scout")
        with patch.object(usage_ledger_hermes, "db", held):
            self.assertEqual(self.tokens()[-1], 13, "the main agent is up to date, the other as it was")
        self.assertEqual(self.tokens()[-1], 15)

    def test_only_a_record_that_was_written_to_is_read_again(self):
        real, read = usage_ledger_hermes.db, []
        with patch.object(usage_ledger_hermes, "db", lambda path: read.append(path) or real(path)):
            self.talk("a", new=5)
            self.talk("b", new=7, agent="scout")
            self.assertEqual((self.tokens()[-1], len(read)), (12, 2))
            self.assertEqual((self.tokens()[-1], len(read)), (12, 2), "nothing changed")
            self.talk("c", new=1, agent="scout")
            self.assertEqual((self.tokens()[-1], read[2:]), (13, [self.record("scout")]))
            self.now += 86400
            self.assertEqual((self.tokens()[-2:], len(read)), ([13, 0], 5), "a new day looks at another week")

    def test_what_hermes_has_only_put_beside_its_record_so_far_is_noticed(self):
        self.talk("a", new=5)
        with closing(sqlite3.connect(self.record())) as c:
            c.execute("PRAGMA journal_mode=WAL")
            self.assertEqual(self.tokens()[-1], 5)
            size = self.record().stat().st_size
            c.execute("UPDATE session_model_usage SET input_tokens = 6")
            c.commit()
            self.assertEqual((self.record().stat().st_size, self.tokens()[-1]), (size, 6))

    def test_a_record_that_could_not_be_read_is_tried_again_though_it_did_not_change(self):
        def broken(path):
            raise sqlite3.DatabaseError("held by somebody else")
        self.talk("a", new=5)
        with patch.object(usage_ledger_hermes, "db", broken):
            self.assertEqual(self.ledger(), ())
        self.assertEqual(self.tokens()[-1], 5)

    def test_two_agents_may_call_a_conversation_the_same(self):
        self.talk("a", new=5)
        self.talk("a", new=7, agent="scout")
        self.assertEqual(self.tokens()[-1], 12)

    def test_an_agent_that_was_taken_away_counts_no_longer(self):
        self.talk("a", new=5)
        self.talk("b", new=7, agent="scout")
        self.week()
        self.record("scout").unlink()
        self.assertEqual(self.tokens()[-1], 5)

    def test_only_sums_and_names_leave_the_record(self):
        self.talk("a secret name", new=5, first=at(1))
        self.replies("a secret name", at())
        self.assertNotRegex(repr(self.week()), "private|secret")


if __name__ == "__main__":
    unittest.main()
