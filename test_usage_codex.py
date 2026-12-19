"""Codex usage, read from made-up session logs in a throwaway folder."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock

import usage_codex

NOW = 1_800_000_000.0
THREAD = "01234567-89ab-cdef-0123-456789abcdef"
OTHER = "fedcba98-7654-3210-fedc-ba9876543210"
LATER = "00112233-4455-6677-8899-aabbccddeeff"


def stamp(seconds):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def event(at, primary=None, secondary=None, limit_id="codex", kind="token_count"):
    limits = {"limit_id": limit_id, "primary": primary, "secondary": secondary}
    return {"timestamp": stamp(at), "type": "event_msg", "payload": {"type": kind, "rate_limits": limits, "info": {"secret": "tokens"}}}


def window(used, minutes, resets_at):
    return {"used_percent": used, "window_minutes": minutes, "resets_at": resets_at}


class Records(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.root / "sessions").mkdir()
        with closing(sqlite3.connect(self.root / "state_5.sqlite")) as state, state:
            state.execute("CREATE TABLE threads(id,name,title,archived,source,rollout_path)")
        with closing(sqlite3.connect(self.root / "thread_history_1.sqlite")) as history, history:
            history.execute("CREATE TABLE thread_turns(thread_id,turn_id,status,started_at,completed_at)")

    def turn(self, thread, started_at, completed_at=None, name="turn"):
        """One turn of a session. A turn that is still running has no end yet."""
        status = "inProgress" if completed_at is None else "completed"
        with closing(sqlite3.connect(self.root / "thread_history_1.sqlite")) as history, history:
            history.execute("INSERT INTO thread_turns VALUES(?,?,?,?,?)", (thread, name, status, started_at, completed_at))

    def log(self, thread, lines, name=None):
        path = self.root / "sessions" / (name or f"rollout-demo-{thread}.jsonl")
        path.write_text("".join(json.dumps(line) + "\n" if isinstance(line, dict) else line for line in lines), "utf8")
        with closing(sqlite3.connect(self.root / "state_5.sqlite")) as state, state:
            state.execute("INSERT INTO threads VALUES(?,?,?,?,?,?)", (thread, "private name", "private title", 0, "vscode", str(path)))
        return path

    def thread(self, thread, completed_at, lines, name=None):
        """A session whose one turn has finished."""
        path = self.log(thread, lines, name)
        self.turn(thread, completed_at - 30, completed_at)
        return path

    def running(self, thread, started_at, lines):
        """A session whose one turn is still running."""
        path = self.log(thread, lines)
        self.turn(thread, started_at)
        return path

    def read(self):
        return usage_codex.codex(NOW, self.root)


class Snapshot(Records):
    def test_the_newest_snapshot_gives_one_window_per_limit_with_its_own_length(self):
        self.thread(THREAD, NOW - 60, [
            event(NOW - 900, window(10.0, 300, NOW + 600), window(40.0, 10080, NOW + 86400)),
            event(NOW - 120, window(25.0, 300, NOW + 600), window(41.5, 10080, NOW + 86400)),
        ])
        self.assertEqual(self.read(), (
            usage_codex.Window("five_hour", 25.0, NOW - 120, NOW + 600, 300 * 60),
            usage_codex.Window("seven_day", 41.5, NOW - 120, NOW + 86400, 10080 * 60),
        ))

    def test_a_plan_with_one_window_shows_one(self):
        self.thread(THREAD, NOW - 60, [event(NOW - 120, window(25.0, 10080, NOW + 86400))])
        self.assertEqual([found.kind for found in self.read()], ["seven_day"])

    def test_a_window_of_another_length_keeps_its_length(self):
        self.thread(THREAD, NOW - 60, [event(NOW - 120, window(5.0, 43200, NOW + 86400))])
        self.assertEqual([(found.kind, found.span) for found in self.read()], [("window", 43200 * 60)])

    def test_the_freshest_thread_wins(self):
        self.thread(THREAD, NOW - 5000, [event(NOW - 5000, window(10.0, 10080, NOW + 86400))])
        self.thread(OTHER, NOW - 60, [event(NOW - 100, window(30.0, 10080, NOW + 86400))])
        self.assertEqual([found.used for found in self.read()], [30.0])

    def test_events_without_limits_are_passed_over_for_the_last_one_that_has_them(self):
        self.thread(THREAD, NOW - 60, [
            event(NOW - 300, window(12.0, 10080, NOW + 86400)),
            event(NOW - 200),
            event(NOW - 100, window(99.0, 10080, NOW + 86400), kind="something_else"),
            {"timestamp": stamp(NOW - 50), "type": "response_item", "payload": {"text": "token_count rate_limits in a message"}},
        ])
        self.assertEqual([found.used for found in self.read()], [12.0])

    def test_limits_of_another_allowance_are_left_out(self):
        self.thread(THREAD, NOW - 60, [event(NOW - 100, window(50.0, 10080, NOW + 86400), limit_id="other-model")])
        self.assertEqual(self.read(), ())


class StillRunning(Records):
    def test_a_session_in_its_first_turn_is_read(self):
        self.running(THREAD, NOW - 60, [event(NOW - 30, window(25.0, 300, NOW + 600), window(41.5, 10080, NOW + 86400))])
        self.assertEqual([(found.kind, found.used) for found in self.read()], [("five_hour", 25.0), ("seven_day", 41.5)])

    def test_sessions_are_ordered_by_what_they_did_last_whether_or_not_it_has_ended(self):
        with mock.patch.object(usage_codex, "RECENT", 1):
            self.thread(OTHER, NOW - 5000, [event(NOW - 5000, window(10.0, 10080, NOW + 86400))])
            self.running(THREAD, NOW - 60, [event(NOW - 30, window(30.0, 10080, NOW + 86400))])
            self.assertEqual([found.used for found in self.read()], [30.0], "the running session is the most recent")
            self.thread(LATER, NOW - 20, [event(NOW - 25, window(50.0, 10080, NOW + 86400))])
            self.assertEqual([found.used for found in self.read()], [50.0], "a session that ended later comes first")

    def test_a_new_turn_brings_an_old_session_forward(self):
        with mock.patch.object(usage_codex, "RECENT", 1):
            self.thread(THREAD, NOW - 9000, [event(NOW - 30, window(30.0, 10080, NOW + 86400))])
            self.turn(THREAD, NOW - 60, name="second")
            self.thread(OTHER, NOW - 5000, [event(NOW - 5000, window(10.0, 10080, NOW + 86400))])
            self.assertEqual([found.used for found in self.read()], [30.0])

    def test_a_history_that_keeps_no_start_times_is_read_by_when_turns_ended(self):
        with closing(sqlite3.connect(self.root / "thread_history_1.sqlite")) as history, history:
            history.execute("DROP TABLE thread_turns")
            history.execute("CREATE TABLE thread_turns(thread_id,turn_id,status,completed_at)")
            history.execute("INSERT INTO thread_turns VALUES(?,?,?,?)", (THREAD, "turn", "completed", NOW - 60))
            history.execute("INSERT INTO thread_turns VALUES(?,?,?,?)", (OTHER, "turn", "inProgress", None))
        self.log(THREAD, [event(NOW - 100, window(20.0, 10080, NOW + 86400))])
        self.log(OTHER, [event(NOW - 30, window(30.0, 10080, NOW + 86400))])
        self.assertEqual([found.used for found in self.read()], [20.0])


class OutOfDate(Records):
    def test_a_window_whose_reset_time_has_passed_is_not_shown(self):
        self.thread(THREAD, NOW - 60, [event(NOW - 4000, window(80.0, 300, NOW - 10), window(20.0, 10080, NOW + 86400))])
        self.assertEqual([found.kind for found in self.read()], ["seven_day"])

    def test_without_a_reset_time_a_figure_older_than_its_window_is_not_shown(self):
        self.thread(THREAD, NOW - 60, [event(NOW - 400 * 60, window(80.0, 300, None), window(20.0, 10080, None))])
        self.assertEqual([(found.kind, found.resets_at) for found in self.read()], [("seven_day", None)])

    def test_a_figure_dated_in_the_future_is_not_shown(self):
        self.thread(THREAD, NOW - 60, [event(NOW + 2 * 3600, window(80.0, 300, NOW + 4 * 3600))])
        self.assertEqual(self.read(), ())

    def test_a_snapshot_dated_in_the_future_does_not_hide_the_others(self):
        self.thread(THREAD, NOW - 60, [event(NOW + 2 * 3600, window(80.0, 300, NOW + 4 * 3600))])
        self.thread(OTHER, NOW - 600, [event(NOW - 600, window(30.0, 10080, NOW + 86400))])
        self.assertEqual([found.used for found in self.read()], [30.0])

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs named pipes")
    def test_a_log_that_is_not_an_ordinary_file_is_never_opened(self):
        path = self.thread(THREAD, NOW - 60, [event(NOW - 120, window(25.0, 10080, NOW + 86400))])
        path.unlink()
        os.mkfifo(path)
        self.assertEqual(self.read(), ())


class Damage(Records):
    def test_no_records_at_all_is_simply_no_usage(self):
        self.assertEqual(usage_codex.codex(NOW, self.root / "nowhere"), ())

    def test_figures_that_make_no_sense_drop_only_their_window(self):
        self.thread(THREAD, NOW - 60, [event(NOW - 100, window("lots", 300, NOW + 600), window(20.0, 10080, "soon"))])
        self.assertEqual([(found.kind, found.used, found.resets_at) for found in self.read()], [("seven_day", 20.0, None)])
        self.thread(OTHER, NOW - 30, [event(NOW - 50, window(20.0, -5, NOW + 600), window(True, 300, NOW + 600))])
        self.assertEqual([found.kind for found in self.read()], ["seven_day"], "a thread with nothing usable gives way to the next")

    def test_a_half_written_last_line_and_lines_that_are_not_json_are_skipped(self):
        good = json.dumps(event(NOW - 100, window(20.0, 10080, NOW + 86400)))
        self.thread(THREAD, NOW - 60, [good + "\n", "not json token_count rate_limits\n", good[:40]])
        self.assertEqual([found.used for found in self.read()], [20.0])

    def test_a_session_file_outside_the_sessions_folder_is_never_opened(self):
        outside = self.root / f"rollout-demo-{THREAD}.jsonl"
        outside.write_text(json.dumps(event(NOW - 100, window(20.0, 10080, NOW + 86400))) + "\n", "utf8")
        with closing(sqlite3.connect(self.root / "state_5.sqlite")) as state, state:
            state.execute("INSERT INTO threads VALUES(?,?,?,?,?,?)", (THREAD, "", "", 0, "vscode", str(outside)))
        self.turn(THREAD, NOW - 90, NOW - 60)
        self.assertEqual(self.read(), ())

    def test_only_the_figures_leave_the_log(self):
        self.thread(THREAD, NOW - 60, [event(NOW - 100, window(20.0, 10080, NOW + 86400))])
        found = self.read()
        self.assertNotIn("private", repr(found))
        self.assertNotIn("secret", repr(found))


if __name__ == "__main__":
    unittest.main()
