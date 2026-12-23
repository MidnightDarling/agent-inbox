"""Claude's usage, asked of a made-up `claude` that speaks as the real one does."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import usage_claude
import vendor_tool

WINDOWS = sys.platform == "win32"
NOW = 1_800_000_000.0
RESET = "2027-01-17T04:00:00+00:00"
RESETS_AT = 1_800_158_400.0
WEEK = 7 * 86400
# Answers each request with what it is given for that kind of request, after some news of its own, and notes what it was sent.
TOOL = """
import json, sys
answers, notes = json.loads(sys.argv[1]), sys.argv[2]
print("a line that is no message", flush=True)
for line in sys.stdin:
    with open(notes, "a", encoding="utf-8") as file:
        file.write(line)
    message = json.loads(line)
    print(json.dumps({"type": "system", "subtype": "status"}), flush=True)
    answer = {"request_id": message["request_id"], **answers[message["request"]["subtype"]]}
    print(json.dumps({"type": "control_response", "response": answer}), flush=True)
"""
SIGNED_IN = {"apiProvider": "firstParty", "email": "someone@example.com", "organization": "Someone's", "subscriptionType": "max"}
SIGNED_OUT = {"apiProvider": "firstParty", "tokenSource": "none"}


def limit(used, resets=RESET):
    """One window as the answer has it, with fields beside it that nobody here asks for."""
    return {"utilization": used, "utilization_precise": used, "resets_at": resets, "limit_dollars": None}


def report(limits, available=True):
    return {"session": {"total_cost_usd": 0}, "behaviors": None, "subscription_type": "max", "rate_limits_available": available, "rate_limits": limits}


def row(kind, percent, model=None):
    """One of the rows the server sends for every meter there is."""
    return {"kind": kind, "group": "weekly", "percent": percent, "resets_at": RESET, "severity": "normal", "is_active": False,
            "scope": {"model": {"display_name": model}} if model else None}


class Parse(unittest.TestCase):
    def told(self, limits, available=True):
        return [(window.kind, window.group, window.used, window.resets_at, window.span) for window in usage_claude.parse(report(limits, available), NOW)]

    def test_the_windows_of_the_plan_come_first_and_the_limit_of_one_model_after_them(self):
        limits = {"five_hour": limit(12.5), "seven_day": limit(41), "seven_day_opus": None,
                  "model_scoped": [{"display_name": "Fable", **limit(44)}]}
        self.assertEqual(self.told(limits), [("five_hour", None, 12.5, RESETS_AT, 18000), ("seven_day", None, 41.0, RESETS_AT, WEEK),
                                             ("seven_day", "Fable", 44.0, RESETS_AT, WEEK)])
        self.assertEqual({window.seen_at for window in usage_claude.parse(report(limits), NOW)}, {NOW})

    def test_a_plan_without_a_five_hour_limit_has_none(self):
        self.assertEqual([window[:2] for window in self.told({"five_hour": None, "seven_day": limit(41)})], [("seven_day", None)])

    def test_where_the_models_are_not_named_apart_the_rows_of_the_server_tell_them(self):
        rows = [row("weekly_all", 41), row("weekly_scoped", 44, "Fable"), row("weekly_scoped", 9), row("a_new_kind", 3, "Fable"), None]
        expected = [("seven_day", None, 41.0, RESETS_AT, WEEK), ("seven_day", "Fable", 44.0, RESETS_AT, WEEK)]
        self.assertEqual(self.told({"seven_day": limit(41), "limits": rows}), expected)
        self.assertEqual(self.told({"seven_day": limit(41), "limits": rows, "model_scoped": []}), expected[:1], "it is said that there is none")

    def test_the_older_names_for_the_limit_of_a_model_count_as_well_and_none_is_told_twice(self):
        limits = {"seven_day": limit(41), "seven_day_opus": limit(100), "seven_day_sonnet": limit(7),
                  "model_scoped": [{"display_name": "Fable", **limit(44)}, {"display_name": "opus", **limit(99)}]}
        self.assertEqual([window[1:3] for window in self.told(limits)], [(None, 41.0), ("Fable", 44.0), ("opus", 99.0), ("Sonnet", 7.0)])

    def test_a_limit_that_is_passed_is_used_up_and_does_not_disappear(self):
        self.assertEqual([window[2] for window in self.told({"seven_day": limit(103)})], [100.0])

    def test_figures_that_make_no_sense_drop_only_their_window(self):
        for wrong in (None, "41", True, -1, float("nan"), [41]):
            with self.subTest(wrong=wrong):
                self.assertEqual([window[0] for window in self.told({"five_hour": limit(wrong), "seven_day": limit(41)})], ["seven_day"])
        for wrong in ("soon", "", 5, None):
            with self.subTest(reset=wrong):
                self.assertEqual(self.told({"seven_day": limit(41, wrong)}), [("seven_day", None, 41.0, None, WEEK)])
        self.assertEqual(self.told({"seven_day": 41, "model_scoped": [None, {"display_name": "", **limit(1)}, {"display_name": 5, **limit(1)}]}), [])

    def test_a_login_without_a_plan_has_no_limits(self):
        self.assertEqual(self.told(None, available=False), [])

    def test_limits_that_could_not_be_fetched_are_an_error_and_not_an_empty_plan(self):
        with self.assertRaises(OSError):
            self.told(None)

    def test_what_is_no_report_is_refused(self):
        for wrong in (None, [], "text", {}, {"rate_limits_available": True, "rate_limits": []}):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                usage_claude.parse(wrong, NOW)


class Ask(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        self.notes = self.folder / "notes"

    def ask(self, account=None, **usage):
        """Ask a tool that knows this account and answers the question for usage like this."""
        answers = {"initialize": {"subtype": "success", "response": {"account": SIGNED_IN if account is None else account}},
                   "get_usage": usage or {"subtype": "success", "response": report({"seven_day": limit(41)})}}

        def popen(command, **options):
            self.command, self.options, self.nowhere = command, options, list(Path(options["cwd"]).iterdir())
            self.process = subprocess.Popen([sys.executable, "-I", "-c", TOOL, json.dumps(answers), str(self.notes)], **options)
            return self.process
        return usage_claude.ask(NOW, popen=popen, tool=lambda: Path("/somewhere/claude"))

    def sent(self):
        return [json.loads(line)["request"] for line in self.notes.read_text("utf8").splitlines()]

    def settings(self):
        return json.loads(self.command[self.command.index("--settings") + 1])

    def test_it_is_asked_for_the_limits_alone_and_never_given_anything_to_do(self):
        found, = self.ask()
        self.assertEqual((found.kind, found.used, found.seen_at), ("seven_day", 41.0, NOW))
        self.assertEqual([request["subtype"] for request in self.sent()], ["initialize", "get_usage"])
        self.assertIs(self.sent()[1]["skip_behaviors"], True, "it does not read through the conversations of the last week")
        self.assertEqual(self.process.returncode, 0, "and it could end by itself")
        self.assertNotIn("someone", repr(found))

    def test_it_is_started_as_it_was_installed_and_keeps_to_itself(self):
        # The Dock gives a program no more of a search path than this.
        with mock.patch.dict(os.environ, {"PATH": "/usr/bin"}):
            self.ask()
        self.assertEqual(self.command[0], str(Path("/somewhere/claude")))
        self.assertNotIn("shell", self.options)
        for option in ("--print", "--no-session-persistence", "--strict-mcp-config"):
            self.assertIn(option, self.command)
        self.assertEqual(self.settings(), {"disableAllHooks": True, "cleanupPeriodDays": usage_claude.KEEP_DAYS})
        self.assertEqual(self.command[self.command.index("--setting-sources") + 1], "user")
        self.assertEqual((self.nowhere, Path(self.options["cwd"]).exists()), ([], False), "an empty folder of its own, gone afterwards")
        self.assertEqual({name: self.options["env"][name] for name in usage_claude.QUIET}, usage_claude.QUIET)
        self.assertIn(str(Path.home() / ".local" / "bin"), self.options["env"]["PATH"].split(os.pathsep), "also when Howlbox has only the Dock's search path")

    def test_nobody_loses_an_old_conversation_because_it_was_asked(self):
        # The real one deletes those older than 30 days, or than the user chose, once it has run for some five seconds.
        self.ask()
        self.assertGreaterEqual(self.settings()["cleanupPeriodDays"], 3650)

    def test_a_tool_nobody_signed_in_to_says_so_and_is_asked_nothing_more(self):
        with self.assertRaises(vendor_tool.SignedOut):
            self.ask(SIGNED_OUT)
        self.assertEqual([request["subtype"] for request in self.sent()], ["initialize"])

    def test_who_uses_it_in_another_way_than_by_signing_in_is_not_signed_out(self):
        for account in ({**SIGNED_OUT, "apiKeySource": "ANTHROPIC_API_KEY"}, {"apiProvider": "bedrock"}, {**SIGNED_OUT, "apiProvider": "gateway"}, {}):
            with self.subTest(account=account):
                self.assertEqual(self.ask(account, subtype="success", response=report(None, available=False)), ())

    def test_a_version_that_does_not_know_the_question_is_an_error(self):
        with self.assertRaises(OSError) as raised:
            self.ask(subtype="error", error="Unsupported control request subtype: get_usage")
        self.assertNotIsInstance(raised.exception, vendor_tool.SignedOut)

    def test_without_the_tool_there_is_simply_no_usage(self):
        self.assertEqual(usage_claude.ask(NOW, popen=None, tool=None), ())
        self.assertEqual(usage_claude.ask(NOW, popen=None, tool=lambda: None), ())

    def test_the_tool_is_found_where_its_installer_puts_it(self):
        self.assertIsNone(usage_claude.find(path="", home=self.folder))
        place = self.folder / ".local" / "bin" / ("claude" + ((os.environ.get("PATHEXT") or ".EXE").split(os.pathsep)[0] if WINDOWS else ""))
        place.parent.mkdir(parents=True)
        place.write_text("#!/bin/sh\n", "utf8")
        place.chmod(0o755)
        self.assertEqual(usage_claude.find(path="", home=self.folder), place)


if __name__ == "__main__":
    unittest.main()
