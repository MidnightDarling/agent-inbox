"""What the page is given of Grok's usage: the week as Grok Bot wrote it down on this computer, and what xAI's own tool told once it may be asked."""
import json
from pathlib import Path
import sys
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service  # first: it puts the modules the panel shares on the path
from test_service import Folder, Quiet
from vendor_tool import SignedOut, TooOld

GROK = service.GROK
NAME = service.feeds.NAMES[GROK]
WEEK = service.usage.SPANS["seven_day"]


class Case(Folder):
    def setUp(self):
        super().setUp()
        # A test must not make a sound, and starts no real player.
        self.enterContext(patch.object(service.alerts, "Player", Quiet))
        self.looks = 0

    def panel(self, *windows, visible=(NAME,), tell=None, **prefs):
        """A panel for which `windows` are what Grok Bot wrote down. The tool, where there is one, tells what `tell` returns."""
        def wrote():
            self.looks += 1
            return windows
        (self.folder / "panel.json").write_text(json.dumps({"visible": list(visible), **prefs}), "utf8")
        return service.Service(self.folder, figures={GROK: wrote}, roster=list, asking={GROK: tell} if tell else {},
                               tools={GROK: lambda: "/grok"} if tell else {}, days={}, ledgers={})


class Shown(Case):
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
        self.assertEqual([(window["kind"], window["used"]) for window in panel.snapshot()["usage"]["grok"]["windows"]], [("seven_day", 42)])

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


def week(used, age=0, group=None, kind="seven_day", span=WEEK):
    """An allowance that was looked at `age` seconds ago and ends in a day."""
    now = time.time()
    return service.usage.Window(kind, used, now - age, now + 86400, span, group)


class AskedOfTheTool(Case):
    LEAVE = {"usage_allowed": [NAME]}

    def after(self, panel):
        """What the page is given of Grok once the question that is out has been answered, or has failed."""
        panel.snapshot()
        end = time.time() + 30
        while panel._asking[GROK]._asking and time.time() < end:
            time.sleep(.005)
        return panel.snapshot()["usage"].get("grok")

    @staticmethod
    def figures(entry):
        return [(window["group"], window["kind"], window["used"]) for window in entry["windows"]]

    def test_it_is_xais_own_tool_and_nobody_asks_it_without_leave(self):
        self.assertIs(service.ASKING[GROK], service.usage_grok.ask)
        self.assertIs(service.TOOLS[GROK], service.usage_grok.find)
        asked = []
        panel = self.panel(week(40, 600), tell=lambda: asked.append(1) or ())
        entry = self.after(panel)
        self.assertEqual((asked, entry["askable"], entry["onRequest"], self.figures(entry)), ([], True, False, [(None, "seven_day", 40)]))
        self.assertEqual(panel.usage_route("grok"), "both")

    def test_with_leave_its_figure_takes_the_place_of_an_older_one_of_grok_bot(self):
        entry = self.after(self.panel(week(40, 600), tell=lambda: (week(42.5),), **self.LEAVE))
        self.assertEqual((self.figures(entry), entry["onRequest"]), ([(None, "seven_day", 42.5)], True))
        self.assertLess(time.time() - entry["updatedAt"], 60)

    def test_a_look_of_grok_bot_that_is_newer_counts(self):
        entry = self.after(self.panel(week(43, 5), tell=lambda: (week(42.5, 200),), **self.LEAVE))
        self.assertEqual(self.figures(entry), [(None, "seven_day", 43)])

    def test_two_allowances_stay_two_whichever_was_looked_at_last(self):
        told = (week(40, 900, "Grok Bot"), week(12, 200, "Grok Build", "month", 31 * 86400))
        for age, bot in ((900, 40), (5, 41)):
            with self.subTest(age=age):
                entry = self.after(self.panel(week(bot, age, "Grok Bot"), tell=lambda: told, **self.LEAVE))
                self.assertEqual(self.figures(entry), [("Grok Bot", "seven_day", bot), ("Grok Build", "month", 12)])

    def test_who_uses_only_the_tool_has_a_card_as_well(self):
        entry = self.after(self.panel(tell=lambda: (week(42.5),), **self.LEAVE))
        self.assertEqual(self.figures(entry), [(None, "seven_day", 42.5)])
        self.assertEqual(self.after(self.panel(tell=tuple)), {"windows": [], "askable": True}, "and before that the switch")

    def test_what_only_the_user_can_change_is_said_and_beside_the_figure_there_is(self):
        for kind, word in ((SignedOut, "signedOut"), (TooOld, "tooOld")):
            may_answer = threading.Event()

            def tell():
                may_answer.wait(30)
                raise kind("made up")
            with self.subTest(word=word):
                panel = self.panel(week(40, 600), tell=tell, **self.LEAVE)
                self.assertTrue(self.look(panel), "the figure is there at once")
                may_answer.set()
                entry = self.after(panel)
                self.assertEqual((self.figures(entry), entry[word]), ([(None, "seven_day", 40)], True))
                self.assertTrue(self.look(panel), "the page is told of it")
                self.assertFalse(self.look(panel), "once")
                self.assertEqual(self.after(self.panel(tell=tell, **self.LEAVE)), {"windows": [], "onRequest": True, word: True}, "and without a figure")

    def look(self, panel):
        """One look at the records. Answers whether the page is told of a change."""
        return panel.scan(self.store(panel), tuple(lambda since: () for _ in service.IDS), None, None)


if __name__ == "__main__":
    unittest.main()
