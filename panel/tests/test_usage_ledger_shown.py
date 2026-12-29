"""What Antigravity records on this computer reaches the page: once the app is connected, with or without leave to ask its vendor."""
import json
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service  # first: it puts the modules the panel shares on the path
from test_service import Folder, Quiet
import usage_ledger_answers  # noqa: E402

AG = service.IDS.index("ag")
NAME = service.feeds.NAMES[AG]
DAYS = ({"date": "2026-03-13", "tokens": 5},)
SUMS = {"steps": 2, "in": 9, "cached": 6, "out": 2, "parts": None, "models": [{"name": None, "steps": 2, "in": 9, "cached": 6, "out": 2}]}


class Case(Folder):
    def setUp(self):
        super().setUp()
        # A test must not make a sound, and starts no real player.
        self.enterContext(patch.object(service.alerts, "Player", Quiet))
        self.read, self.week = [], ({"days": DAYS, **SUMS},)

    def panel(self, tool="/agy", windows=(), **prefs):
        """A panel on made-up records: `tool` is where the vendor's tool is found, `windows` what it would tell."""
        (self.folder / "panel.json").write_text(json.dumps(prefs), "utf8")
        return service.Service(self.folder, figures={}, roster=list, asking={AG: lambda: windows}, tools={AG: lambda: tool},
                               ledgers={AG: lambda: self.read.append(1) or self.week})

    def settled(self, panel, holds=lambda entry: "ledger" in entry):
        """What the page is given of Antigravity's usage, once what is added up aside is there."""
        end = time.time() + 5
        while not holds(entry := panel.snapshot()["usage"].get("ag", {})):
            self.assertLess(time.time(), end, "it never came")
            time.sleep(.01)
        return entry


class Shown(Case):
    def test_without_the_vendors_tool_there_are_the_days_and_the_ledger_alone(self):
        panel = self.panel(tool=None, visible=[NAME])
        self.assertEqual(self.settled(panel), {"windows": [], "days": list(DAYS), "onRequest": False, "updatedAt": None, "ledger": SUMS})
        self.assertNotIn("ag", panel.snapshot()["usageAllowed"], "nobody was given leave to ask")

    def test_where_the_tool_could_be_asked_the_switch_for_it_stands_with_them(self):
        entry = self.settled(self.panel(visible=[NAME]))
        self.assertEqual((entry["windows"], entry["askable"], entry["ledger"]), ([], True, SUMS))

    def test_with_leave_to_ask_they_stand_beside_the_allowances(self):
        now = time.time()
        windows = (service.usage.Window("five_hour", 27.0, now, now + 60, 18000),)
        entry = self.settled(self.panel(windows=windows, visible=[NAME], usage_allowed=[NAME]), lambda entry: "ledger" in entry and entry["windows"])
        self.assertEqual((entry["windows"][0]["used"], entry["days"], entry["ledger"], entry["onRequest"]), (27.0, list(DAYS), SUMS, True))

    def test_allowed_and_not_answered_yet_what_is_here_is_shown_meanwhile(self):
        entry = self.settled(self.panel(visible=[NAME], usage_allowed=[NAME]))
        self.assertEqual((entry["windows"], entry["onRequest"], entry["ledger"]), ([], True, SUMS))
        self.assertNotIn("askable", entry)

    def test_after_a_week_without_work_all_is_as_it_was_before(self):
        self.week = ()
        self.assertEqual(self.settled(self.panel(visible=[NAME]), lambda entry: self.read), {"windows": [], "askable": True})
        self.assertEqual(self.panel(tool=None, visible=[NAME]).snapshot()["usage"], {})


class OnlyConnected(Case):
    def test_an_app_that_is_not_connected_is_never_read(self):
        panel = self.panel(visible=[service.feeds.NAMES[0]], usage_allowed=[NAME])
        self.look(panel)
        self.assertEqual(panel.snapshot()["usage"], {})
        time.sleep(.05)
        self.assertEqual(self.read, [])

    def look(self, panel):
        """One look at the records, as the panel takes one every few seconds. Answers whether anything changed."""
        return panel.scan(self.store(panel), tuple(lambda since: () for _ in service.IDS), None, None)

    def test_new_sums_are_a_change_the_page_is_told_of(self):
        panel = self.panel(tool=None, visible=[NAME])
        self.settled(panel)
        self.look(panel)
        self.assertFalse(self.look(panel))
        panel._ledgers[AG]._answer = ({"days": DAYS, **SUMS, "out": 3},)
        self.assertTrue(self.look(panel))

    def test_with_made_up_figures_no_real_ledger_is_kept(self):
        self.assertEqual(service.Service(self.folder, figures={}, roster=list, asking={})._ledgers, {})
        self.assertEqual(set(service.Service(self.folder)._ledgers), {service.IDS.index(name) for name in ("gpt", "ag", "claude", "hermes")})

    def test_claude_and_codex_have_their_days_with_the_models_that_took_them(self):
        self.assertIs(service.LEDGERS[service.IDS.index("claude")], usage_ledger_answers.claude)
        self.assertIs(service.LEDGERS[service.IDS.index("gpt")], usage_ledger_answers.codex)
        self.assertEqual(service.DAYS, {}, "no app adds up its days twice")


class Route(Case):
    def test_the_first_run_says_that_connecting_reads_the_usage_kept_here(self):
        self.assertEqual(self.panel(tool=None).usage_route("ag"), "here")
        self.assertEqual(self.panel().usage_route("ag"), "both")


if __name__ == "__main__":
    unittest.main()
