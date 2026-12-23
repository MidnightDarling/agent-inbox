"""What the page is given of the plan Hermes runs on, once Hermes may be asked, and of what it did here. A stand-in plays Hermes's command and is really started."""
import json
import os
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service  # first: it puts the modules the panel shares on the path
from test_service import Folder, Quiet

HERMES = service.IDS.index("hermes")
NAME = service.feeds.NAMES[HERMES]
ANSWER = """#!{python}
import datetime, json, sys
if sys.argv[1:] != ["-p", "default", "usage", "--provider", "kimi-coding", "--json"]:
    sys.exit("asked for something else: " + repr(sys.argv[1:]))
now = datetime.datetime.now(datetime.timezone.utc)
rows = [("Current 5h", 7, 2), ("Current week", 10, 28), ("Current month", 40, 117)]
print("a warning for people", file=sys.stderr)
print(json.dumps({{"provider": "kimi-coding", "windows": [
    {{"label": label, "used_percent": used, "resets_at": (now + datetime.timedelta(hours=hours)).isoformat()}} for label, used, hours in rows]}}, indent=2))
"""


class Case(Folder):
    def setUp(self):
        super().setUp()
        # A test must not make a sound, and starts no real player.
        self.enterContext(patch.object(service.alerts, "Player", Quiet))

    def panel(self, tool, did=(), **prefs):
        """A panel for which `tool` is Hermes's command, and `did` what Hermes did on this computer."""
        (self.folder / "panel.json").write_text(json.dumps(prefs), "utf8")
        asking = {HERMES: lambda: service.usage_hermes.ask(tool=tool)}
        return service.Service(self.folder, figures={}, roster=list, asking=asking, tools={HERMES: lambda: tool}, days={},
                               ledgers={HERMES: lambda: did} if did else {})

    def after(self, panel):
        """What the page is given once the question that is out has been answered, or has failed."""
        panel.snapshot()
        end = time.time() + 20
        while any(asked._asking for asked in (*panel._asking.values(), *panel._ledgers.values())) and time.time() < end:
            time.sleep(.01)
        return panel.snapshot()["usage"].get("hermes")


class Plan(Case):
    def test_hermes_is_asked_through_its_own_command(self):
        self.assertIs(service.ASKING[HERMES], service.usage_hermes.ask)
        self.assertIs(service.TOOLS[HERMES], service.usage_hermes.find)

    def test_the_switch_is_offered_only_where_hermes_can_tell(self):
        self.assertIsNone(self.after(self.panel(None, visible=[NAME])))
        panel = self.panel(Path("/hermes"), visible=[NAME])
        self.assertEqual(self.after(panel), {"windows": [], "askable": True})
        self.assertEqual(panel.usage_route("hermes"), "asks")

    @unittest.skipIf(sys.platform == "win32", "Windows does not start a file by its first line")
    def test_with_leave_the_card_has_the_three_limits_of_the_plan(self):
        tool = self.folder / "hermes"
        tool.write_text(ANSWER.format(python=sys.executable), "utf8")
        os.chmod(tool, 0o755)
        entry = self.after(self.panel(tool, visible=[NAME], usage_allowed=[NAME]))
        self.assertEqual([(window["group"], window["kind"], window["used"]) for window in entry["windows"]],
                         [("Kimi", "five_hour", 7), ("Kimi", "seven_day", 10), ("Kimi", "month", 40)])
        self.assertTrue(all(window["resetsAt"] > time.time() and window["span"] for window in entry["windows"]))
        self.assertEqual({file.name for file in self.folder.glob("*usage*.json")}, {"hermes-usage.json"})


class WhatItDidHere(Case):
    """The last seven days, by day and by model. They are read with Hermes's records and need no further leave."""
    DAYS = [{"date": "2026-03-12", "tokens": 0}, {"date": "2026-03-13", "tokens": 5}]
    SUMS = {"steps": 2, "in": 9, "cached": 6, "out": 2, "parts": None, "compacting": None, "spread": True,
            "models": [{"name": "k3.2-flash", "steps": 2, "in": 9, "cached": 6, "out": 2}]}
    DID = ({"days": DAYS, **SUMS},)

    def test_it_is_added_up_from_hermes_own_records(self):
        self.assertIs(service.LEDGERS[HERMES], service.usage_ledger_hermes.hermes)

    def test_without_a_plan_to_ask_for_the_card_has_it_alone(self):
        panel = self.panel(None, self.DID, visible=[NAME])
        self.assertEqual(self.after(panel), {"windows": [], "days": self.DAYS, "onRequest": False, "updatedAt": None, "ledger": self.SUMS})
        self.assertNotIn("hermes", panel.snapshot()["usageAllowed"], "nobody was given leave to ask")
        self.assertEqual(panel.usage_route("hermes"), "here")

    def test_where_the_plan_can_be_asked_for_the_switch_stands_beside_it(self):
        panel = self.panel(Path("/hermes"), self.DID, visible=[NAME])
        entry = self.after(panel)
        self.assertEqual((entry["windows"], entry["askable"], entry["ledger"]), ([], True, self.SUMS))
        self.assertEqual(panel.usage_route("hermes"), "both")

    @unittest.skipIf(sys.platform == "win32", "Windows does not start a file by its first line")
    def test_with_leave_it_stands_under_the_limits_of_the_plan(self):
        tool = self.folder / "hermes"
        tool.write_text(ANSWER.format(python=sys.executable), "utf8")
        os.chmod(tool, 0o755)
        entry = self.after(self.panel(tool, self.DID, visible=[NAME], usage_allowed=[NAME]))
        self.assertEqual(([window["used"] for window in entry["windows"]], entry["days"], entry["ledger"]), ([7, 10, 40], self.DAYS, self.SUMS))


if __name__ == "__main__":
    unittest.main()
