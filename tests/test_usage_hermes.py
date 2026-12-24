"""The usage of a plan that Hermes runs on, parsed from made-up answers of its command. Hermes itself is never run here."""
from datetime import datetime, timezone
import importlib.util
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

import usage_hermes
from usage import present

NOW = datetime(2026, 12, 23, 3, tzinfo=timezone.utc).timestamp()
DAY = 86400
# The plugin for Hermes that we offer. It runs in Hermes, never here.
PLUGIN = Path(__file__).resolve().parents[1] / "integrations" / "hermes" / "kimi-coding-usage"


def row(label, used, resets="2026-12-23T05:21:00+00:00"):
    return {"label": label, "used_percent": used, "resets_at": resets, "detail": "private words"}


ROWS = (row("Current 5h", 7.0), row("Current week", 10.0, "2026-12-24T07:21:00+00:00"), row("Current month", 40.0, "2026-12-28T00:00:00+00:00"))


def answer(*rows, provider="kimi-coding", **more):
    return json.dumps({"provider": provider, "source": "somewhere", "title": "Account limits", "plan": None, "fetched_at": "2026-12-23T03:00:00+00:00",
                       "windows": list(rows), "details": [], "unavailable_reason": None, **more}, indent=2)


class Parse(unittest.TestCase):
    def parse(self, *rows, **more):
        return usage_hermes.parse(answer(*rows, **more), NOW)

    def test_the_five_hours_the_week_and_the_month_carry_the_name_of_the_plan(self):
        found = self.parse(*ROWS)
        self.assertEqual([(window.kind, window.used, window.group) for window in found],
                         [("five_hour", 7.0, "Kimi"), ("seven_day", 10.0, "Kimi"), ("month", 40.0, "Kimi")])
        self.assertEqual([window.resets_at for window in found], [usage_hermes.feeds.stamp(raw["resets_at"]) for raw in ROWS])
        self.assertEqual({window.seen_at for window in found}, {NOW})

    def test_the_shorter_limit_comes_first_however_hermes_orders_them(self):
        self.assertEqual([window.kind for window in self.parse(*reversed(ROWS))], ["five_hour", "seven_day", "month"])

    def test_a_newer_plan_has_no_week(self):
        self.assertEqual([window.kind for window in self.parse(ROWS[0], ROWS[2])], ["five_hour", "month"])

    def test_a_month_began_on_the_same_day_of_the_month_before(self):
        for resets, days in (("2026-12-28T00:00:00+00:00", 30), ("2027-01-28T00:00:00+00:00", 31), ("2027-03-15T09:30:00+00:00", 28),
                             ("2027-03-31T00:00:00+00:00", 31), ("2028-03-15T00:00:00+00:00", 29), (None, 31), ("soon", 31), ("0001-01-01T00:00:00+00:00", 31)):
            with self.subTest(resets=resets):
                self.assertEqual(self.parse(row("Current month", 1, resets))[0].span, days * DAY)

    def test_every_limit_is_still_believed_right_after_its_last_reset(self):
        whole = (row("Current 5h", 1, "2026-12-23T08:00:00+00:00"), row("Current week", 1, "2026-12-30T03:00:00+00:00"), row("Current month", 1, "2027-01-23T03:00:00+00:00"))
        for window in self.parse(*whole):
            with self.subTest(window.kind):
                self.assertEqual(present(window, NOW), window)

    def test_other_names_for_the_same_limits_are_understood(self):
        self.assertEqual([window.kind for window in self.parse(row("5h limit", 1), row("Weekly", 2), row("Monthly", 3))], ["five_hour", "seven_day", "month"])

    def test_a_limit_that_is_passed_is_used_up(self):
        self.assertEqual(self.parse(row("Current 5h", 104.2))[0].used, 100.0)

    def test_a_limit_of_an_unknown_kind_or_with_a_figure_that_makes_no_sense_is_left_out(self):
        odd = (row("Booster", 5), row("Current week", None), row("Current week", "many"), row("Current week", True), row("Current week", -1), row(None, 5), "not a limit", None)
        self.assertEqual([window.used for window in self.parse(*odd, row("Current month", 40))], [40.0])

    def test_an_answer_that_is_not_the_report_of_that_plan_is_refused(self):
        for text in ("", "not json", "[]", "{}", answer(*ROWS, provider="openrouter"), json.dumps({"provider": "kimi-coding"}),
                     json.dumps({"provider": "kimi-coding", "windows": {}})):
            with self.subTest(text=text[:20]), self.assertRaises(ValueError):
                usage_hermes.parse(text, NOW)

    def test_only_the_figures_leave_the_answer(self):
        self.assertNotIn("private", repr(self.parse(*ROWS)))


class Hermes:
    """Hermes's command, played by the test. It says `answer`, or is busy for as long as `busy` is true."""

    def __init__(self, answer="", code=0, busy=False):
        self.answer, self.returncode, self.busy = answer, code, busy
        self.calls = []

    def __call__(self, arguments, **options):
        self.calls.append((arguments, options))
        return self

    def communicate(self, timeout):
        if self.busy:
            raise subprocess.TimeoutExpired("hermes", timeout)
        return self.answer, None

    def poll(self):
        return None if self.busy else self.returncode

    def __getattr__(self, name):
        raise AssertionError(f"Hermes must be left alone, but was told to {name}")


class Ask(unittest.TestCase):
    TOOL = Path("/somewhere/hermes")

    def setUp(self):
        self.enterContext(patch.object(usage_hermes, "_unfinished", None))

    def test_the_main_agent_is_asked_for_that_plan_and_nothing_else_and_never_through_a_shell(self):
        hermes = Hermes(answer(*ROWS))
        self.assertEqual(len(usage_hermes.ask(NOW, popen=hermes, tool=self.TOOL)), 3)
        (arguments, options), = hermes.calls
        self.assertEqual(arguments, [str(self.TOOL), "-p", "default", "usage", "--provider", "kimi-coding", "--json"])
        self.assertNotIn("shell", options)
        self.assertEqual(options["stdin"], subprocess.DEVNULL)
        self.assertIn("PATH", options["env"])

    def test_hermes_is_told_until_when_the_answer_is_waited_for(self):
        hermes, before = Hermes(answer(*ROWS)), time.time()
        usage_hermes.ask(NOW, popen=hermes, tool=self.TOOL)
        until = float(hermes.calls[0][1]["env"]["HOWLBOX_WAITS_UNTIL"])
        self.assertTrue(before + usage_hermes.PATIENCE <= until <= time.time() + usage_hermes.PATIENCE)

    def test_where_hermes_cannot_tell_nothing_is_run_and_there_is_no_usage(self):
        hermes = Hermes(answer(*ROWS))
        for tool in (None, lambda: None):
            self.assertEqual(usage_hermes.ask(NOW, popen=hermes, tool=tool), ())
        self.assertEqual(hermes.calls, [])

    def test_a_tool_that_fails_is_reported_not_passed_over(self):
        with self.assertRaises(OSError):
            usage_hermes.ask(NOW, popen=Hermes(code=1), tool=self.TOOL)

    def test_a_hermes_that_is_busy_is_neither_stopped_nor_asked_again_until_it_is_done(self):
        busy, next_one = Hermes(busy=True), Hermes(answer(*ROWS))
        with self.assertRaises(subprocess.TimeoutExpired):
            usage_hermes.ask(NOW, popen=busy, tool=self.TOOL)
        for _ in range(2):
            with self.assertRaises(OSError):
                usage_hermes.ask(NOW, popen=next_one, tool=self.TOOL)
        self.assertEqual(next_one.calls, [])
        busy.busy = False
        self.assertEqual(len(usage_hermes.ask(NOW, popen=next_one, tool=self.TOOL)), 3)

    @unittest.skipIf(sys.platform == "win32", "Windows does not start a file by its first line")
    def test_a_busy_hermes_lives_on_and_finishes_what_it_was_doing(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        done, tool = folder / "done", folder / "hermes"
        tool.write_text(f"#!/bin/sh\nsleep 1\ntouch '{done}'\n", "utf8")
        tool.chmod(0o755)
        with patch.object(usage_hermes, "PATIENCE", .2), self.assertRaises(subprocess.TimeoutExpired):
            usage_hermes.ask(NOW, tool=tool)
        self.assertFalse(done.exists())
        with usage_hermes._unfinished as left:
            left.wait(timeout=20)
        self.assertTrue(done.exists())


class Find(unittest.TestCase):
    """Hermes is there and can be started, in made-up folders. Whether it can tell Kimi's limits shows in its own folder."""

    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.data = self.home / ".hermes"
        ending = (os.environ.get("PATHEXT") or ".EXE").split(os.pathsep)[0] if sys.platform == "win32" else ""
        self.tool = self.home / ".local" / "bin" / ("hermes" + ending)
        self.tool.parent.mkdir(parents=True)
        self.tool.write_text("#!/bin/sh\n", "utf8")
        self.tool.chmod(0o755)

    def find(self):
        return usage_hermes.find(path="", home=self.home, data=self.data)

    def teach(self, *place):
        plugin = self.data.joinpath("plugins", *place, "__init__.py")
        plugin.parent.mkdir(parents=True)
        plugin.write_text("", "utf8")

    def test_hermes_as_it_comes_cannot_tell_so_there_is_nothing_to_ask(self):
        self.assertIsNone(self.find())
        for place in (("another",), ("model-providers", "another"), ("kimi-coding",)):
            self.teach(*place)
            self.assertIsNone(self.find(), place)

    def test_with_a_provider_for_the_plan_that_was_put_there_by_hand_it_can(self):
        self.teach("model-providers", "kimi-coding")
        self.assertEqual(self.find(), self.tool)

    def test_with_our_plugin_as_hermes_installs_it_it_can(self):
        # Hermes puts a plugin into a folder that goes by the name in its manifest.
        self.teach(re.search(r"(?m)^name: (\S+)$", (PLUGIN / "plugin.yaml").read_text("utf8"))[1])
        self.assertEqual(self.find(), self.tool)

    def test_what_is_left_of_a_plugin_that_was_taken_out_is_none(self):
        (self.data / "plugins" / "kimi-coding-usage" / "__pycache__").mkdir(parents=True)
        self.assertIsNone(self.find())

    def test_a_plugin_without_hermes_is_not_enough(self):
        self.teach("model-providers", "kimi-coding")
        self.tool.unlink()
        self.assertIsNone(self.find())


class Offered(unittest.TestCase):
    """Our plugin and this module have to agree, though they never meet: Hermes stands between them."""

    def test_the_limits_the_plugin_tells_are_the_ones_shown(self):
        spec = importlib.util.spec_from_file_location("limits_of_kimi", PLUGIN / "limits.py")
        limits = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(limits)
        told = limits.windows({
            "limits": [{"window": {"duration": 300, "timeUnit": "TIME_UNIT_MINUTE"}, "detail": {"limit": "100", "used": "7", "resetTime": "2026-12-23T05:21:00Z"}}],
            "usage": {"limit": "100", "used": "10", "resetTime": "2026-12-24T07:21:00Z"},
            "usages": {"limit_month_total": {"used_ratio": 0.4, "reset_time": "2026-12-28T00:00:00Z"}}})
        rows = [row(name, used, resets.isoformat()) for name, used, resets in told]
        self.assertEqual(usage_hermes.parse(answer(*rows), NOW), usage_hermes.parse(answer(*ROWS), NOW))

    def test_the_plugin_goes_by_the_moment_until_which_the_answer_is_waited_for(self):
        self.assertIn(f'UNTIL = "{usage_hermes.UNTIL}"', (PLUGIN / "__init__.py").read_text("utf8"))


if __name__ == "__main__":
    unittest.main()
