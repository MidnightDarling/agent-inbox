import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("APPDATA", ".")
import usage

HOUR = 3600
DAY = 86400
NOW = 1_800_000_000.0
# Valid JSON that no program should accept: a number too large for a float, and nesting too deep to walk.
HUGE = 10 ** 400
DEEP = "[" * 100_000 + "]" * 100_000


def sample(seconds, five_hour, seven_day, **extra):
    """One record in the shape Claude desktop writes to plan-usage-history.json."""
    return {"t": int(seconds * 1000), "org": "org-do-not-read", "u": {"fh": five_hour, "sd": seven_day, **extra}}


class TestClaudeHistory(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "plan-usage-history.json"

    def write(self, samples):
        self.path.write_text(json.dumps({"version": 1, "samples": samples}), encoding="utf-8")

    def test_newest_sample_wins_whatever_the_order_in_the_file(self):
        self.write([sample(NOW - 60, 62, 38), sample(NOW - 3 * HOUR, 10, 30), sample(NOW - 2 * HOUR, 20, 31)])
        self.assertEqual(usage.claude_history(self.path), (
            usage.Window("five_hour", 62.0, NOW - 60),
            usage.Window("seven_day", 38.0, NOW - 60),
        ))

    def test_history_has_no_reset_time_and_ignores_fields_it_does_not_know(self):
        self.write([sample(NOW, 2, 34, xu=50.075)])
        windows = usage.claude_history(self.path)
        self.assertEqual([w.kind for w in windows], ["five_hour", "seven_day"])
        self.assertTrue(all(w.resets_at is None for w in windows))

    def test_the_organisation_identifier_is_never_carried_out_of_the_file(self):
        self.write([sample(NOW, 2, 34)])
        self.assertNotIn("org-do-not-read", repr(usage.claude_history(self.path)))

    def test_a_missing_file_is_simply_no_usage(self):
        with self.assertNoLogs("root", level="WARNING"):
            self.assertEqual(usage.claude_history(self.path), ())

    def test_a_damaged_file_is_reported_and_gives_no_usage(self):
        for text in ("{not json", "[]", '{"version": 1}', '{"samples": "many"}'):
            with self.subTest(text=text):
                self.path.write_text(text, encoding="utf-8")
                with self.assertLogs("root", level="WARNING"):
                    self.assertEqual(usage.claude_history(self.path), ())

    def test_a_figure_that_is_not_a_percentage_drops_only_that_window(self):
        for bad in (-1, 100.5, "62", None, True, float("nan")):
            with self.subTest(bad=bad):
                self.write([sample(NOW, bad, 38)])
                self.assertEqual(usage.claude_history(self.path), (usage.Window("seven_day", 38.0, NOW),))

    def test_a_sample_without_a_usable_time_is_skipped(self):
        self.write([{"t": "yesterday", "u": {"fh": 99, "sd": 99}}, sample(NOW - HOUR, 5, 6), {"u": {"fh": 98, "sd": 98}}])
        self.assertEqual([w.used for w in usage.claude_history(self.path)], [5.0, 6.0])

    def test_a_number_too_large_to_use_is_skipped_like_any_other_bad_value(self):
        self.write([{"t": HUGE, "u": {"fh": 99, "sd": 99}}, sample(NOW, HUGE, 38)])
        self.assertEqual(usage.claude_history(self.path), (usage.Window("seven_day", 38.0, NOW),))

    def test_a_file_nested_too_deeply_is_reported_and_gives_no_usage(self):
        self.path.write_text(DEEP, encoding="utf-8")
        with self.assertLogs("root", level="WARNING"):
            self.assertEqual(usage.claude_history(self.path), ())


class TestClaudeStatus(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.path = self.folder / "claude-usage.json"

    def payload(self, **limits):
        """What Claude Code pipes to a status line command, with fields this panel has no use for."""
        return json.dumps({
            "session_id": "private-session", "cwd": "/private/project", "model": {"display_name": "Fable"},
            "rate_limits": limits,
        })

    def test_recorded_limits_are_read_back_with_their_reset_times(self):
        text = self.payload(five_hour={"used_percentage": 62.4, "resets_at": NOW + HOUR},
                            seven_day={"used_percentage": 38, "resets_at": NOW + 3 * DAY},
                            spend_limit={"used_percentage": 15.5, "resets_at": NOW + 20 * DAY, "period": "monthly"})
        self.assertTrue(usage.record_status(text, self.path, NOW))
        self.assertEqual(usage.claude_status(self.path), (
            usage.Window("five_hour", 62.4, NOW, NOW + HOUR),
            usage.Window("seven_day", 38.0, NOW, NOW + 3 * DAY),
            usage.Window("spend_month", 15.5, NOW, NOW + 20 * DAY, 31 * DAY),
        ))

    def test_spend_limits_keep_their_period_accept_overage_above_100_and_never_guess_a_span_when_period_is_absent(self):
        # Consecutive daily spend updates: 92% then 105% overage must overwrite 92%, not leave it behind.
        self.assertTrue(usage.record_status(
            self.payload(spend_limit={"used_percentage": 92, "resets_at": NOW + HOUR, "period": "daily"}), self.path, NOW))
        self.assertEqual(usage.claude(NOW, history=self.folder / "none.json", status=self.path),
                         (usage.Window("spend_day", 92.0, NOW, NOW + HOUR, DAY),))
        self.assertTrue(usage.record_status(
            self.payload(spend_limit={"used_percentage": 105, "resets_at": NOW + HOUR, "period": "daily"}), self.path, NOW + 10))
        self.assertEqual(usage.claude(NOW + 10, history=self.folder / "none.json", status=self.path),
                         (usage.Window("spend_day", 105.0, NOW + 10, NOW + HOUR, DAY),))
        # Weekly period gets a weekly span; omitted period keeps span=None instead of guessing 31 days.
        self.assertTrue(usage.record_status(
            self.payload(spend_limit={"used_percentage": 40, "resets_at": NOW + 2 * DAY, "period": "weekly"}), self.path, NOW + 20))
        self.assertEqual(usage.claude_status(self.path),
                         (usage.Window("spend_week", 40.0, NOW + 20, NOW + 2 * DAY, 7 * DAY),))
        self.assertTrue(usage.record_status(
            self.payload(spend_limit={"used_percentage": 112.4, "resets_at": NOW + HOUR}), self.path, NOW + 30))
        self.assertEqual(usage.claude(NOW + 30, history=self.folder / "none.json", status=self.path),
                         (usage.Window("spend_limit", 112.4, NOW + 30, NOW + HOUR, None),))

    def test_only_the_limit_figures_are_kept_on_disk(self):
        usage.record_status(self.payload(five_hour={"used_percentage": 1, "resets_at": NOW + HOUR}), self.path, NOW)
        saved = self.path.read_text(encoding="utf-8")
        for private in ("private-session", "/private/project", "Fable"):
            self.assertNotIn(private, saved)

    def test_input_without_limits_leaves_the_last_record_alone(self):
        usage.record_status(self.payload(seven_day={"used_percentage": 38, "resets_at": NOW + DAY}), self.path, NOW)
        before = self.path.read_text(encoding="utf-8")
        unusable = (json.dumps({"session_id": "x"}), self.payload(), "{broken", "", b'{"rate_limits": "\xff"}', DEEP,
                    self.payload(five_hour={"used_percentage": "many"}), self.payload(five_hour={"used_percentage": HUGE}))
        for text in unusable:
            with self.subTest(text=text[:40]):
                self.assertFalse(usage.record_status(text, self.path, NOW + 60))
                self.assertEqual(self.path.read_text(encoding="utf-8"), before)

    def test_a_window_absent_from_the_input_is_absent_from_the_record(self):
        usage.record_status(self.payload(five_hour={"used_percentage": 3, "resets_at": NOW + HOUR},
                                         seven_day={"used_percentage": 9, "resets_at": NOW + DAY}), self.path, NOW)
        usage.record_status(self.payload(seven_day={"used_percentage": 10, "resets_at": NOW + DAY}), self.path, NOW + 5)
        self.assertEqual(usage.claude_status(self.path), (usage.Window("seven_day", 10.0, NOW + 5, NOW + DAY),))

    def test_recording_creates_the_folder_and_leaves_no_partial_file(self):
        path = self.folder / "AgentInbox" / "claude-usage.json"
        usage.record_status(self.payload(five_hour={"used_percentage": 3, "resets_at": NOW + HOUR}), path, NOW)
        self.assertEqual([p.name for p in path.parent.iterdir()], ["claude-usage.json"])

    def test_a_write_that_fails_leaves_nothing_behind(self):
        text = self.payload(five_hour={"used_percentage": 3, "resets_at": NOW + HOUR})
        with patch("usage.os.replace", side_effect=PermissionError("in use")), self.assertRaises(PermissionError):
            usage.record_status(text, self.path, NOW)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_a_missing_record_is_simply_no_usage(self):
        with self.assertNoLogs("root", level="WARNING"):
            self.assertEqual(usage.claude_status(self.path), ())

    def test_a_damaged_record_is_reported_and_gives_no_usage(self):
        damaged = ("{broken", DEEP, json.dumps({"rate_limits": {}}), json.dumps({"seen_at": NOW, "rate_limits": []}),
                   json.dumps({"seen_at": HUGE, "rate_limits": {}}))
        for text in damaged:
            with self.subTest(text=text[:40]):
                self.path.write_text(text, encoding="utf-8")
                with self.assertLogs("root", level="WARNING"):
                    self.assertEqual(usage.claude_status(self.path), ())


class TestClaude(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.history = Path(folder.name) / "plan-usage-history.json"
        self.status = Path(folder.name) / "claude-usage.json"

    def history_at(self, seconds, five_hour, seven_day):
        self.history.write_text(json.dumps({"version": 1, "samples": [sample(seconds, five_hour, seven_day)]}), encoding="utf-8")

    def status_at(self, seconds, **limits):
        usage.record_status(json.dumps({"rate_limits": limits}), self.status, seconds)

    def read(self):
        return usage.claude(NOW, history=self.history, status=self.status)

    def test_the_fresher_source_wins_for_each_window_separately(self):
        self.history_at(NOW - 60, 70, 40)
        self.status_at(NOW - 10, five_hour={"used_percentage": 71, "resets_at": NOW + HOUR})
        self.assertEqual(self.read(), (
            usage.Window("five_hour", 71.0, NOW - 10, NOW + HOUR),
            usage.Window("seven_day", 40.0, NOW - 60),
        ))

    def test_a_fresher_history_sample_beats_an_older_status_figure(self):
        self.status_at(NOW - 2 * HOUR, five_hour={"used_percentage": 50, "resets_at": NOW + 3 * HOUR})
        self.history_at(NOW - 60, 70, 40)
        self.assertEqual(self.read(), (
            usage.Window("five_hour", 70.0, NOW - 60),
            usage.Window("seven_day", 40.0, NOW - 60),
        ))

    def test_a_reset_time_further_away_than_the_window_lasts_is_not_believed(self):
        self.status_at(NOW - 60, five_hour={"used_percentage": 90, "resets_at": (NOW + HOUR) * 1000})
        self.assertEqual(self.read(), (usage.Window("five_hour", 90.0, NOW - 60),))
        self.status_at(NOW - 6 * HOUR, five_hour={"used_percentage": 90, "resets_at": 1e300})
        self.assertEqual(self.read(), ())

    def test_a_figure_dated_in_the_future_is_not_shown(self):
        self.history_at(NOW + DAY, 70, 40)
        self.status_at(NOW + DAY, five_hour={"used_percentage": 71, "resets_at": NOW + DAY + HOUR})
        self.assertEqual(self.read(), ())

    def test_a_figure_dated_slightly_ahead_by_a_differing_clock_is_still_shown(self):
        self.history_at(NOW + 60, 70, 40)
        self.assertEqual([w.used for w in self.read()], [70.0, 40.0])

    def test_a_figure_recorded_at_the_moment_of_reset_belongs_to_the_new_window(self):
        self.status_at(NOW - 3 * HOUR, five_hour={"used_percentage": 90, "resets_at": NOW - HOUR})
        self.history_at(NOW - HOUR, 0, 41)
        self.assertEqual(self.read()[0], usage.Window("five_hour", 0.0, NOW - HOUR))

    def test_a_window_whose_reset_time_has_passed_is_not_shown(self):
        self.status_at(NOW - 6 * HOUR, five_hour={"used_percentage": 90, "resets_at": NOW - HOUR},
                       seven_day={"used_percentage": 50, "resets_at": NOW + DAY})
        self.assertEqual(self.read(), (usage.Window("seven_day", 50.0, NOW - 6 * HOUR, NOW + DAY),))

    def test_a_figure_recorded_after_its_own_reset_time_is_not_shown(self):
        self.status_at(NOW - 60, five_hour={"used_percentage": 90, "resets_at": NOW - 2 * HOUR})
        self.assertEqual(self.read(), ())

    def test_a_figure_older_than_its_whole_window_is_not_shown(self):
        self.history_at(NOW - 21 * HOUR, 2, 34)
        self.assertEqual(self.read(), (usage.Window("seven_day", 34.0, NOW - 21 * HOUR),))
        self.history_at(NOW - 8 * DAY, 2, 34)
        self.assertEqual(self.read(), ())

    def test_a_reset_known_from_one_source_retires_older_figures_from_the_other(self):
        self.history_at(NOW - 2 * HOUR, 95, 40)
        self.status_at(NOW - 3 * HOUR, five_hour={"used_percentage": 90, "resets_at": NOW - HOUR})
        self.assertEqual(self.read(), (usage.Window("seven_day", 40.0, NOW - 2 * HOUR),))
        self.history_at(NOW - 30 * 60, 4, 41)
        self.assertEqual(self.read(), (
            usage.Window("five_hour", 4.0, NOW - 30 * 60),
            usage.Window("seven_day", 41.0, NOW - 30 * 60),
        ))

    def test_no_sources_means_no_usage(self):
        self.assertEqual(self.read(), ())


class TestStatusLineEntry(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "claude-usage.json"

    def enter(self, payload, console="utf-8", argv=()):
        """Run the entry with this input piped in as UTF-8, on a console that uses the given encoding."""
        piped = io.TextIOWrapper(io.BytesIO(json.dumps(payload, ensure_ascii=False).encode("utf-8")), encoding=console)
        printed = io.StringIO()
        with patch.object(usage, "STATUS", self.path), patch("sys.stdin", piped), \
                patch("sys.stdout", printed), patch("usage.time.time", return_value=NOW):
            code = usage.main(argv)
        return code, printed.getvalue()

    def test_the_entry_records_standard_input_and_prints_nothing(self):
        limits = {"seven_day": {"used_percentage": 12, "resets_at": NOW + DAY}}
        self.assertEqual(self.enter({"rate_limits": limits}), (0, ""))
        self.assertEqual(usage.claude_status(self.path), (usage.Window("seven_day", 12.0, NOW, NOW + DAY),))

    def test_the_entry_reads_utf8_whatever_encoding_the_console_uses(self):
        limits = {"seven_day": {"used_percentage": 12, "resets_at": NOW + DAY}}
        self.assertEqual(self.enter({"cwd": "C:/项目/代理", "rate_limits": limits}, console="cp1252"), (0, ""))
        self.assertEqual(usage.claude_status(self.path), (usage.Window("seven_day", 12.0, NOW, NOW + DAY),))

    def test_the_entry_reports_a_record_it_cannot_write_and_still_succeeds(self):
        limits = {"seven_day": {"used_percentage": 12, "resets_at": NOW + DAY}}
        with patch("usage.os.replace", side_effect=PermissionError("in use")), self.assertLogs("root", level="WARNING"):
            self.assertEqual(self.enter({"rate_limits": limits}), (0, ""))
        self.assertEqual(usage.claude_status(self.path), ())

    def test_an_existing_status_line_command_receives_the_same_input_without_a_shell(self):
        payload = {"model": {"display_name": "Fable"}, "rate_limits": {"five_hour": {"used_percentage": 24, "resets_at": NOW + HOUR}}}
        calls = []

        def fake_run(arguments, **options):
            calls.append((arguments, options))
            return subprocess.CompletedProcess(arguments, 7)

        with patch("usage.subprocess.run", side_effect=fake_run):
            code, printed = self.enter(payload, argv=["--", "/usr/local/bin/my-status", "--color"])
        self.assertEqual((code, printed), (7, ""))
        self.assertEqual(usage.claude_status(self.path), (usage.Window("five_hour", 24.0, NOW, NOW + HOUR),))
        (arguments, options), = calls
        self.assertEqual(arguments, ["/usr/local/bin/my-status", "--color"])
        self.assertNotIn("shell", options)
        self.assertEqual(json.loads(options["input"].decode("utf-8")), payload)


class TestTheCommandTheManualGives(unittest.TestCase):
    """The status line command is typed into Claude Code's settings, outside this repository, from the manual.

    Nothing in the repository holds it, so nothing else notices when the file it names is moved. These read the
    command out of each manual and run it as it is typed there: from another folder, with a home of its own.
    """

    ROOT = Path(__file__).resolve().parent.parent
    MANUALS = ("docs/usage.md", "docs/usage.de.md", "docs/usage.zh-CN.md")
    NAMED = re.compile(r"-B '/path/to/agent-inbox/([^']+)'")

    def named(self, manual):
        return self.NAMED.findall((self.ROOT / manual).read_text("utf8"))

    def test_every_manual_names_one_file_and_it_is_there(self):
        for manual in self.MANUALS:
            with self.subTest(manual=manual):
                names = self.named(manual)
                self.assertEqual(len(names), 1)
                self.assertTrue((self.ROOT / names[0]).is_file(), names[0])

    def test_run_from_another_folder_the_command_records_what_it_is_handed(self):
        entry = self.ROOT / self.named(self.MANUALS[0])[0]
        resets = int(time.time()) + HOUR
        handed = json.dumps({"rate_limits": {"five_hour": {"used_percentage": 76, "resets_at": resets}}}).encode("utf8")
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as elsewhere:
            # A home of its own, by every name a system gives it, so that the record lands nowhere real.
            own = {**os.environ, "HOME": home, "USERPROFILE": home, "APPDATA": home, "LOCALAPPDATA": home}
            done = subprocess.run([sys.executable, "-B", str(entry)], input=handed, cwd=elsewhere, env=own, capture_output=True)
            self.assertEqual((done.returncode, done.stdout, done.stderr), (0, b"", b""))
            written = list(Path(home).rglob("claude-usage.json"))
            self.assertEqual(len(written), 1)
            self.assertEqual([(window.kind, window.used, window.resets_at) for window in usage.claude_status(written[0])],
                             [("five_hour", 76.0, float(resets))])


if __name__ == "__main__":
    unittest.main()
