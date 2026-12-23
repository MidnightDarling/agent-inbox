"""Grok's usage, asked of a made-up `grok` that speaks as the real ones do: the 1.x and the 2.x."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from tests.test_usage_grok import DAY, NOW, WEEK, Week, present
from usage import Window
import usage_grok
import vendor_tool

WINDOWS = sys.platform == "win32"
MONTH = 31 * DAY
RESETS_AT = NOW + 2 * DAY
RESET = "2027-01-17T08:00:00Z"
BEGAN, ENDS = "2027-01-10T08:00:00.000+00:00", "2027-01-17T08:00:00.000+00:00"
ONE, TWO = "grok 1.0.116 (d45bc0d81417)", "grok 2.0.25 (d45bc0d81417, public 1.0.116) [unified]"
# It notes each way it is started and each request it is sent, and says what it is given to say. Before each answer it has
# news of its own, and a question whose number is that of the request.
TOOL = """
import json, sys
how, notes, arguments = json.loads(sys.argv[1]), sys.argv[2], sys.argv[3:]
def note(what):
    with open(notes, "a", encoding="utf-8") as file:
        file.write(json.dumps(what) + chr(10))
note(arguments)
if arguments == ["--version"]:
    print(how["version"])
elif arguments == ["usage", "--json"]:
    code, said, complained = how["prints"]
    sys.stdout.write(said)
    sys.stderr.write(complained)
    sys.exit(code)
elif arguments == ["agent", "--no-leader", "stdio"]:
    print("a line that is no message", flush=True)
    for line in sys.stdin:
        message = json.loads(line)
        note(message)
        for more in ({"method": "_x.ai/settings/update"}, {"id": message["id"], "method": "_x.ai/ask"}, {"id": message["id"], **how["answers"][message["method"]]}):
            print(json.dumps({"jsonrpc": "2.0", **more}), flush=True)
"""
HELLO = {"result": {"protocolVersion": 1, "agentCapabilities": {}, "authMethods": [{"id": "grok.com"}]}}


def billing(used=42.5, period="WEEKLY", **more):
    """What a 1.x answers, in the form a real 1.0.116 did. By the source xAI published the server leaves out a figure that is zero, and so does None here."""
    config = {"creditUsagePercent": used, "currentPeriod": {"type": f"USAGE_PERIOD_TYPE_{period}", "start": BEGAN, "end": ENDS},
              "prepaidBalance": {"val": 0}, "isUnifiedBillingUser": True, "billingPeriodStart": BEGAN, "billingPeriodEnd": ENDS, **more}
    return {"config": {name: value for name, value in config.items() if value is not None}, "subscription_tier": "Made-up"}


def printed(**more):
    """What a 2.x prints, by its guide and by what others recorded of it."""
    return {"status": "ok", "plan": "Made-up", "period": "weekly", "usedPercent": 42.5, "resetsAt": RESET,
            "payAsYouGo": {"mode": "unlimited", "usedCents": 700}, "partialFailure": None, **more}


class Parse(unittest.TestCase):
    """What an answer means, of a 1.x and of a 2.x."""

    def test_the_week_comes_with_its_reset(self):
        for answer in (billing(), printed()):
            self.assertEqual(usage_grok.parse(answer, NOW), Window("seven_day", 42, NOW, RESETS_AT, WEEK))

    def test_a_plan_that_counts_by_the_month_has_a_window_of_a_month(self):
        for answer in (billing(period="MONTHLY"), printed(period="monthly")):
            self.assertEqual(usage_grok.parse(answer, NOW), Window("month", 42, NOW, RESETS_AT, MONTH))

    def test_the_figure_is_the_one_groks_own_screens_show(self):
        for used, whole in {0: 0, 0.2: 1, 49.5775: 49, 99.994: 99, 104.2: 100}.items():
            with self.subTest(used=used):
                self.assertEqual([usage_grok.parse(answer, NOW).used for answer in (billing(used), printed(usedPercent=used))], [whole, whole])

    def test_a_1_x_leaves_out_a_figure_that_is_zero(self):
        self.assertEqual([usage_grok.parse(billing(used), NOW).used for used in (None, 0)], [0, 0])

    def test_one_that_counts_only_in_money_is_not_taken_for_zero(self):
        answer = billing(None, monthlyLimit={"val": 2000})
        for spent, used in (({}, 0), ({"val": 1234}, None)):
            answer["config"]["used"] = spent
            if used is None:
                self.assertRaises(ValueError, usage_grok.parse, answer, NOW)
            else:
                self.assertEqual(usage_grok.parse(answer, NOW).used, used)

    def test_a_2_x_leaves_out_one_it_could_not_fetch(self):
        with self.assertRaises(OSError):
            usage_grok.parse(printed(usedPercent=None, partialFailure="usage"), NOW)

    def test_a_reset_nobody_told_of_is_unknown(self):
        without = {key: value for key, value in printed().items() if key != "resetsAt"}
        for answer in (billing(currentPeriod={"type": "USAGE_PERIOD_TYPE_WEEKLY"}), printed(resetsAt=None), without):
            self.assertEqual(usage_grok.parse(answer, NOW), Window("seven_day", 42, NOW, None, WEEK))

    def test_a_login_without_an_allowance_of_its_own_has_none(self):
        without = [{"config": config} for config in (None, {}, {"prepaidBalance": {"val": 500}})]
        for answer in (*without, *({"status": status} for status in ("managedByTeam", "apiKey", "modelEndpoint", "selfMetered", "noBillingData"))):
            with self.subTest(answer=answer):
                self.assertIsNone(usage_grok.parse(answer, NOW))

    def test_an_answer_in_another_shape_is_refused(self):
        week = "USAGE_PERIOD_TYPE_WEEKLY"
        ones = [billing("42"), billing(""), billing(True), billing(False), billing(-1), billing(period="HOURLY"),
                *(billing(currentPeriod=period) for period in ("weekly", {"end": ENDS}, {"type": week, "end": "soon"}, {"type": week, "end": 5}))]
        for wrong in (None, [], {}, "text", {"config": [1]}, *ones, printed(period="hourly"), printed(usedPercent="42"), printed(resetsAt="soon"), {"status": "ok"}, printed(status="unavailable"), printed(status=None)):
            with self.subTest(wrong=str(wrong)[:110]), self.assertRaises(ValueError):
                usage_grok.parse(wrong, NOW)


class Asked(unittest.TestCase):
    """Asking a real process that runs the made-up tool. There is no Grok Bot on this computer."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        self.enterContext(mock.patch.object(usage_grok.grok, "RECORDS", self.folder / "nowhere"))
        self.notes = self.folder / "notes"

    def ask(self, version, answer=None, prints=(0, "", "")):
        """Ask a tool of this version that answers the question about billing like this, or prints this and ends with that number."""
        how = json.dumps({"version": version, "prints": prints, "answers": {"initialize": HELLO, "_x.ai/billing": answer}})

        def popen(command, **options):
            self.program, self.options, self.nowhere = command[0], options, list(Path(options["cwd"]).iterdir())
            self.process = subprocess.Popen([sys.executable, "-I", "-c", TOOL, how, str(self.notes), *command[1:]], **options)
            return self.process
        return usage_grok.ask(NOW, popen=popen, tool=lambda: Path("/somewhere/grok"))

    def noted(self):
        """How it was started, each time, and what it was asked then."""
        rows = [json.loads(line) for line in self.notes.read_text("utf8").splitlines()]
        return [row for row in rows if isinstance(row, list)], [row for row in rows if isinstance(row, dict)]

    def test_a_1_x_is_asked_what_its_usage_screen_is_made_from_and_never_given_anything_to_do(self):
        # The Dock gives a program no more of a search path than this.
        with mock.patch.dict(os.environ, {"PATH": "/usr/bin"}):
            found, = self.ask(ONE, {"result": billing()})
        self.assertEqual((found.kind, found.used, found.group), ("seven_day", 42, None))
        started, asked = self.noted()
        self.assertEqual(started, [["--version"], ["agent", "--no-leader", "stdio"]])
        self.assertEqual(asked, [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": 1, "clientCapabilities": {}}},
                                 {"jsonrpc": "2.0", "id": 2, "method": "_x.ai/billing", "params": {}}])
        self.assertEqual(self.process.returncode, 0, "and it could end by itself")
        self.assertEqual(self.program, str(Path("/somewhere/grok")))
        self.assertNotIn("shell", self.options)
        self.assertEqual((self.nowhere, Path(self.options["cwd"]).exists()), ([], False), "an empty folder of its own, gone afterwards")
        env = self.options["env"]
        self.assertEqual((env["GROK_DISABLE_AUTOUPDATER"], env["GROK_WORKTREE_AUTO_GC"]), ("1", "0"), "it leaves itself, and its copies of projects, as they are")
        self.assertIn(str(Path.home() / ".local" / "bin"), env["PATH"].split(os.pathsep))

    def test_a_2_x_prints_what_it_has_to_tell(self):
        self.assertEqual([window.used for window in self.ask(TWO, prints=(0, json.dumps(printed()), ""))], [42])
        self.assertEqual(self.noted(), ([["--version"], ["usage", "--json"]], []))

    def test_a_1_x_nobody_signed_in_to_says_so(self):
        with self.assertRaises(vendor_tool.SignedOut):
            self.ask(ONE, {"error": {"code": -32000, "message": "Authentication required", "data": "Authentication required to fetch billing data"}})

    def test_a_login_that_is_not_one_of_xai_has_no_plan_and_nobody_is_told_to_sign_in(self):
        # Of a company of one's own, say. Signing in once more could change who pays.
        why = "Billing data requires auth with grok.com. Run `grok login` to authenticate."
        self.assertEqual(self.ask(ONE, {"error": {"code": -32000, "message": "Authentication required", "data": why}}), ())

    def test_a_1_x_that_cannot_reach_its_server_is_an_error_of_another_kind(self):
        with self.assertRaises(OSError) as raised:
            self.ask(ONE, {"error": {"code": -32603, "message": "Internal error", "data": "Failed to fetch billing data"}})
        self.assertIs(type(raised.exception), OSError)


class WithoutAProcess(unittest.TestCase):
    """What follows from what the tool says to `--version`, and from how a 2.x ends."""

    def ask(self, version, *ended):
        """Ask a tool that says it is this version. If it is started once more it ends like this."""
        self.started = []
        said = [(0, version, ""), *ended]

        def run(command, patience, **options):
            self.started.append(command[1:])
            return subprocess.CompletedProcess(command, *said[len(self.started) - 1])
        with mock.patch.object(usage_grok.vendor_tool, "run", run), mock.patch.object(usage_grok, "_asked", lambda path, options: self.started.append(["talk"]) or billing()), \
                mock.patch.object(usage_grok, "grok_bot", lambda now: ()):
            return usage_grok.ask(NOW, popen=None, tool=Path("/somewhere/grok"))

    def test_a_version_from_before_it_could_tell_is_only_asked_which_it_is(self):
        # 1.0.13 deletes conversations that are older than 30 days as soon as it runs.
        # A 2.x is made out of a public version, so an early one can have come with the same habit.
        for version in ("grok 1.0.13 (5e9a58528b76)", "grok 1.0.115 (0123456789ab)", "grok 0.9.200 (0123456789ab)",
                        "grok 2.0.24 (0123456789ab, public 1.0.115) [unified]", "grok 2.0.0 (0123456789ab, public 1.0.13) [unified]"):
            with self.subTest(version=version), self.assertRaises(vendor_tool.TooOld):
                self.ask(version)
            self.assertEqual(self.started, [["--version"]])

    def test_so_is_another_program_of_that_name(self):
        # One that others made takes every word after its name for a prompt. An older one reads logs and is called the same.
        for version in ("0.0.34", "grok-cli 1.2.3", "", "grok version 2", "grok 1.20110708.1", "grok 2.0.25"):
            with self.subTest(version=version), self.assertRaises(OSError) as raised:
                self.ask(version)
            self.assertEqual((type(raised.exception), self.started), (OSError, [["--version"]]))

    def test_the_versions_after_it_are_asked_as_it_is(self):
        for version in ("grok 1.0.117-alpha.2 (0123456789ab)", "grok 1.1.0 (0123456789ab)"):
            with self.subTest(version=version):
                self.assertEqual(([window.used for window in self.ask(version)], self.started), ([42], [["--version"], ["talk"]]))
        version = "grok 2.1.0 (0123456789ab, public 1.1.0) [unified]"
        self.assertEqual(([window.used for window in self.ask(version, (0, json.dumps(printed()), ""))], self.started), ([42], [["--version"], ["usage", "--json"]]))

    def test_a_2_x_nobody_signed_in_to_says_so_in_words(self):
        for words in ("Error: Not signed in. To authenticate without a browser, run:\n  grok login --device-code\n",
                      "Error: Your sign-in was rejected or has expired. Run `grok login` to sign in again.\n"):
            with self.subTest(words=words), self.assertRaises(vendor_tool.SignedOut):
                self.ask(TWO, (1, "", words))

    def test_any_other_end_without_an_answer_is_an_error_of_another_kind(self):
        with self.assertRaises(OSError) as raised:
            self.ask(TWO, (1, "", "Error: Couldn't load usage: connect ETIMEDOUT\n"))
        self.assertIs(type(raised.exception), OSError)
        for words in ("", "Usage limits are managed by your team.\n"):
            with self.subTest(words=words), self.assertRaises(ValueError):
                self.ask(TWO, (0, words, ""))

    def test_without_the_tool_there_is_simply_no_usage(self):
        self.assertEqual(usage_grok.ask(NOW, popen=None, tool=None), ())
        self.assertEqual(usage_grok.ask(NOW, popen=None, tool=lambda: None), ())


class Find(unittest.TestCase):
    def test_the_folder_of_its_own_installer_goes_before_the_search_path(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))

        def put(*place):
            file = home.joinpath(*place) / ("grok" + ((os.environ.get("PATHEXT") or ".EXE").split(os.pathsep)[0] if WINDOWS else ""))
            file.parent.mkdir(parents=True)
            file.write_text("#!/bin/sh\n", "utf8")
            file.chmod(0o755)
            return file
        self.assertIsNone(usage_grok.find(path="", home=home))
        elsewhere = put("somewhere")
        self.assertEqual(usage_grok.find(path=str(elsewhere.parent), home=home), elsewhere)
        put(".npm-global", "bin")
        self.assertEqual(usage_grok.find(path=str(elsewhere.parent), home=home), elsewhere, "where others may put a program of that name, it is looked for last")
        own = put(".grok", "bin")
        self.assertEqual(usage_grok.find(path=str(elsewhere.parent), home=home), own)


class BesideGrokBot(Week):
    """What the tool tells, where Grok Bot has written down a week as well."""

    def told(self, answer=None):
        with mock.patch.object(usage_grok, "_version", return_value=(1, 0, 116)), mock.patch.object(usage_grok, "_asked", return_value=answer or billing()):
            return [(window.group, window.kind, window.used) for window in usage_grok.ask(NOW, popen=None, tool=Path("/somewhere/grok"))]

    def test_a_plan_for_all_of_grok_has_one_allowance_and_the_tools_figure_is_the_newer_one(self):
        for left, why in ((2 * DAY, "the same moment"), (2 * DAY + 90, "clocks may differ a little"), (None, "one that says nothing of the reset does not speak against it")):
            self.keep(present(40, age=300, left=left))
            self.assertEqual(self.told(), [(None, "seven_day", 42)], why)

    def test_on_an_older_plan_there_are_two_and_each_has_its_name(self):
        self.keep(present(40, unifiedPlanName=None))
        self.assertEqual(self.told(), [("Grok Bot", "seven_day", 40), ("Grok Build", "seven_day", 42)], "also when both end at the same moment")
        self.assertEqual(self.told(billing(12, "MONTHLY")), [("Grok Bot", "seven_day", 40), ("Grok Build", "month", 12)])

    def test_so_there_are_where_somebody_else_is_signed_in(self):
        self.keep(present(40, left=5 * DAY))
        self.assertEqual(self.told(), [(None, "seven_day", 40), ("Grok Build", "seven_day", 42)])

    def test_a_week_and_a_month_are_two_even_where_both_end_at_the_same_moment(self):
        self.keep(present(40))
        self.assertEqual(self.told(billing(12, "MONTHLY")), [(None, "seven_day", 40), ("Grok Build", "month", 12)])

    def test_a_week_that_is_over_or_a_record_that_is_not_understood_leaves_the_tools_figure_alone(self):
        for value in (present(40, age=DAY, left=-1, unifiedPlanName=None), {"kind": "elsewhere"}, None, []):
            with self.subTest(value=str(value)[:60]):
                self.keep(value)
                self.assertEqual(self.told(), [(None, "seven_day", 42)])

    def test_a_tool_without_an_allowance_to_tell_of_says_nothing_of_grok_bots_either(self):
        self.keep(present(40, unifiedPlanName=None))
        self.assertEqual(self.told({"config": None}), [])

    def test_the_week_of_an_older_plan_is_called_grok_bots_wherever_it_is_shown(self):
        for name, group in (("Made-up", None), (None, "Grok Bot"), ("", "Grok Bot")):
            self.keep(present(unifiedPlanName=name))
            self.assertEqual([window.group for window in usage_grok.grok_bot(NOW)], [group])
        older = present()
        del older["reading"]["usage"]["unifiedPlanName"]
        self.keep(older)
        self.assertEqual([window.group for window in usage_grok.grok_bot(NOW)], ["Grok Bot"])


if __name__ == "__main__":
    unittest.main()
