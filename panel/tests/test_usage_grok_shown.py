"""What the page is given of Grok's usage: the week as Grok Bot wrote it down on this computer. Nobody is asked for it."""
import json
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service  # first: it puts the modules the panel shares on the path
from test_service import Folder, Quiet

GROK = service.GROK
NAME = service.feeds.NAMES[GROK]
WEEK = service.usage.SPANS["seven_day"]


class Shown(Folder):
    def setUp(self):
        super().setUp()
        # A test must not make a sound, and starts no real player.
        self.enterContext(patch.object(service.alerts, "Player", Quiet))
        self.looks = 0

    def panel(self, *windows, visible=(NAME,)):
        """A panel for which `windows` are what Grok Bot wrote down, with nobody to ask for more."""
        def wrote():
            self.looks += 1
            return windows
        (self.folder / "panel.json").write_text(json.dumps({"visible": list(visible)}), "utf8")
        return service.Service(self.folder, figures={GROK: wrote}, roster=list, asking={}, days={}, ledgers={})

    def test_it_is_read_from_what_grok_bot_wrote_down(self):
        self.assertIs(service.FIGURES[GROK], service.usage_grok.grok_bot)
        self.assertEqual(self.panel().usage_route("grok"), "here")

    def test_the_panel_reads_the_record_itself_and_goes_by_the_time_it_is(self):
        records, now = self.folder / "records", time.time()
        records.mkdir()
        self.enterContext(patch.object(service.grok, "RECORDS", records))

        def keep(name, value):
            service.grok._record(name).write_text(json.dumps({"schemaVersion": 2, "value": value}), "utf8")
        keep(service.grok.SLOT, "me")
        usage = {"percentUsed": 42.5, "nextResetMs": (now + 86400) * 1000, "isSandTrial": False, "hasNonZeroIncludedLimit": True}
        keep("sand.client.slice.account.me.weekly-usage.cache", {"kind": "present", "reading": {"usage": usage, "readAtMs": now * 1000}})
        (self.folder / "panel.json").write_text(json.dumps({"visible": [NAME]}), "utf8")
        panel = service.Service(self.folder, figures={GROK: service.FIGURES[GROK]}, roster=list, asking={}, days={}, ledgers={})
        self.assertEqual([(window["kind"], window["used"]) for window in panel.snapshot()["usage"]["grok"]["windows"]], [("seven_day", 42.5)])

    def test_the_week_has_a_card_and_no_switch(self):
        now = time.time()
        shown = self.panel(service.usage.Window("seven_day", 42.5, now - 300, now + 86400, WEEK)).snapshot()
        self.assertIs(shown["usageAllowed"]["grok"], True)
        self.assertEqual(shown["usage"]["grok"], {
            "windows": [{"kind": "seven_day", "used": 42.5, "span": WEEK, "resetsAt": now + 86400, "group": None}],
            "days": None, "onRequest": False, "updatedAt": now - 300})

    def test_without_a_week_to_tell_of_there_is_no_card(self):
        self.assertNotIn("grok", self.panel().snapshot()["usage"])
        self.assertEqual(self.looks, 1)

    def test_it_is_not_looked_at_until_grok_is_connected(self):
        self.assertNotIn("grok", self.panel(visible=()).snapshot()["usage"])
        self.assertEqual(self.looks, 0)


if __name__ == "__main__":
    unittest.main()
