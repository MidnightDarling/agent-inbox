"""What the page is given of the plan Hermes runs on, once Hermes may be asked. A stand-in plays Hermes's command and is really started."""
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


class Shown(Folder):
    def setUp(self):
        super().setUp()
        # A test must not make a sound, and starts no real player.
        self.enterContext(patch.object(service.alerts, "Player", Quiet))

    def panel(self, tool, **prefs):
        (self.folder / "panel.json").write_text(json.dumps(prefs), "utf8")
        asking = {HERMES: lambda: service.usage_hermes.ask(tool=tool)}
        return service.Service(self.folder, figures={}, roster=list, asking=asking, tools={HERMES: lambda: tool}, days={}, ledgers={})

    def after(self, panel):
        """What the page is given once the question that is out has been answered, or has failed."""
        panel.snapshot()
        end = time.time() + 20
        while panel._asking[HERMES]._asking and time.time() < end:
            time.sleep(.01)
        return panel.snapshot()["usage"].get("hermes")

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


if __name__ == "__main__":
    unittest.main()
