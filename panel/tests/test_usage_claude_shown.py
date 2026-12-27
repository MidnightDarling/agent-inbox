"""What the page is given of Claude's usage: what Claude's own apps left on this computer, and what `claude` told once it may be asked."""
import json
from pathlib import Path
import sys
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service  # first: it puts the modules the panel shares on the path
from panel_shapes import fresher
from test_service import Folder, Quiet
from vendor_tool import SignedOut

CLAUDE = service.IDS.index("claude")
NAME = service.feeds.NAMES[CLAUDE]
WEEK = service.usage.SPANS["seven_day"]
LEAVE = {"visible": [NAME], "usage_allowed": [NAME]}


def week(used, age=0, left=86400, group=None, span=WEEK, kind="seven_day"):
    """A weekly window that was observed `age` seconds ago and resets in `left` seconds, or at a time nobody knows."""
    now = time.time()
    return service.usage.Window(kind, used, now - age, None if left is None else now + left, span, group)


def hours(used, age=0, left=9000, span=5 * 3600):
    """The same for the window of five hours."""
    return week(used, age, left, None, span, "five_hour")


class Case(Folder):
    def setUp(self):
        super().setUp()
        # A test must not make a sound, and starts no real player.
        self.enterContext(patch.object(service.alerts, "Player", Quiet))

    def panel(self, tell, here=(), **prefs):
        """A panel for which `claude` tells what `tell` returns, beside the figures `here` that lie on this computer."""
        (self.folder / "panel.json").write_text(json.dumps(prefs or LEAVE), "utf8")
        return service.Service(self.folder, figures={CLAUDE: lambda: here}, roster=list, asking={CLAUDE: tell},
                               tools={CLAUDE: lambda: "/claude"}, days={}, ledgers={})

    def after(self, panel):
        """What the page is given once the question that is out has been answered, or has failed."""
        panel.snapshot()
        end = time.time() + 5
        while panel._asking[CLAUDE]._asking and time.time() < end:
            time.sleep(.005)
        return panel.snapshot()["usage"].get("claude")

    def look(self, panel):
        """One look at the records, as the panel takes one every few seconds. Answers whether the page is told of a change."""
        return panel.scan(self.store(panel), tuple(lambda since: () for _ in service.IDS), None, None)

    @staticmethod
    def figures(entry):
        return [(window["group"], window["used"], window["resetsAt"] is not None) for window in entry["windows"]]


class Shown(Case):
    def test_claude_is_asked_through_its_own_tool_and_by_nobody_without_leave(self):
        self.assertIs(service.ASKING[CLAUDE], service.usage_claude.ask)
        self.assertIs(service.TOOLS[CLAUDE], service.usage_claude.find)
        asked = []
        panel = self.panel(lambda: asked.append(1) or (), (week(15, 60000, None, span=None),), visible=[NAME])
        entry = self.after(panel)
        self.look(panel)
        self.assertEqual((asked, entry["askable"], entry["onRequest"]), ([], True, False))
        self.assertEqual(self.figures(entry), [(None, 15, False)], "what lies here is shown as before")
        self.assertEqual(panel.usage_route("claude"), "both")

    def test_with_leave_the_answer_takes_the_place_of_the_old_record_and_tells_the_limit_of_one_model(self):
        panel = self.panel(lambda: (week(41), week(44, group="Fable")), (week(15, 60000, None, span=None),))
        entry = self.after(panel)
        self.assertEqual(self.figures(entry), [(None, 41, True), ("Fable", 44, True)])
        self.assertIs(entry["onRequest"], True)
        self.assertLess(time.time() - entry["updatedAt"], 60)

    def test_a_record_that_is_fresher_than_the_answer_counts_and_loses_nothing_the_answer_knew(self):
        told = (week(41, 200), week(44, 200, group="Fable"))
        entry = self.after(self.panel(lambda: told, (week(42, 5, None, span=None),)))
        self.assertEqual(self.figures(entry), [(None, 42, True), ("Fable", 44, True)], "its reset time and the limit of one model")
        self.assertEqual(entry["windows"][0]["resetsAt"], told[0].resets_at)

    def test_a_reset_time_of_its_own_is_left_to_the_fresher_record(self):
        here = week(42, 5, 9000)
        entry = self.after(self.panel(lambda: (week(41, 200, 5000),), (here,)))
        self.assertEqual(entry["windows"][0]["resetsAt"], here.resets_at)

    def test_what_it_told_is_kept_apart_from_what_the_status_line_records(self):
        self.after(self.panel(lambda: (week(41),)))
        kept = {file.name for file in self.folder.glob("*usage*.json")}
        self.assertEqual(kept, {"claude code-usage.json"})
        self.assertNotIn(service.usage.STATUS.name, kept)


class EachLimitByItself(Case):
    """The records on this computer are of several ages, and so is what is best known of each limit."""

    def shown(self, told, here):
        entry = self.after(self.panel(lambda: told, here))
        return [(window["kind"], window["group"], window["used"]) for window in entry["windows"]], entry

    def test_a_new_record_of_one_limit_brings_back_no_old_figure_of_another(self):
        old = {"left": None, "span": None}
        shown, _ = self.shown((hours(95, 120), week(88, 120)), (hours(96), week(40, 86000, **old)))
        self.assertEqual(shown, [("five_hour", None, 96), ("seven_day", None, 88)])
        shown, _ = self.shown((hours(97, 120), week(88, 120)), (hours(20, 14400, **old), week(89)))
        self.assertEqual(shown, [("five_hour", None, 97), ("seven_day", None, 89)])

    def test_nor_does_it_hide_a_limit_that_only_the_answer_has(self):
        shown, _ = self.shown((hours(97, 120), week(88, 120), week(44, 120, group="Fable")), (week(89),))
        self.assertEqual(shown, [("five_hour", None, 97), ("seven_day", None, 89), ("seven_day", "Fable", 44)])

    def test_a_figure_from_before_a_reset_that_was_announced_is_over_with_it(self):
        told, unknown = (hours(90, 3000, -600), week(88, 3000)), {"left": None, "span": None}
        self.assertEqual(self.shown(told, (hours(96, 900, **unknown),))[0], [("seven_day", None, 88)])
        shown, entry = self.shown(told, (hours(3, 300, **unknown),))
        self.assertEqual(shown, [("five_hour", None, 3), ("seven_day", None, 88)], "one from after it counts, and stands where it always does")
        self.assertIsNone(entry["windows"][0]["resetsAt"], "when that one resets nobody has told")

    def test_a_figure_that_is_older_than_the_card_says_how_old_it_is(self):
        told = (week(80, 259200), week(44, 259200, group="Fable"))
        shown, entry = self.shown(told, (week(88, 600, None, span=None),))
        self.assertEqual(shown, [("seven_day", None, 88), ("seven_day", "Fable", 44)])
        self.assertAlmostEqual(time.time() - entry["updatedAt"], 600, delta=60)
        self.assertNotIn("updatedAt", entry["windows"][0])
        self.assertEqual(entry["windows"][1]["updatedAt"], told[1].seen_at)


class EveryLimitThatWasTold(unittest.TestCase):
    """Putting the two together must not cost an app a limit, and changes nothing where there is nothing newer here."""
    DAY, MONTH = 86400, 30 * 86400

    def used(self, told, here=()):
        return [window.used for window in fresher(here, told, time.time())]

    def test_limits_without_a_name_are_told_apart_by_their_length(self):
        told = (week(97, 60, span=self.DAY, kind="window"), week(30, 60, span=self.MONTH, kind="window"))
        self.assertEqual(self.used(told), [97, 30])
        self.assertEqual(self.used(told, (week(98, 0, span=self.DAY, kind="window"),)), [98, 30])

    def test_two_that_cannot_be_told_apart_are_both_shown(self):
        told = tuple(week(used, 60, group="third_party") for used in (10, 20))
        self.assertEqual(self.used(told), [10, 20])

    def test_an_answer_with_nothing_newer_beside_it_keeps_its_order(self):
        told = (week(5, 60, span=self.MONTH, kind="month"), week(9, 60))
        self.assertEqual((self.used(told), self.used(told, (week(1, 9000),))), ([5, 9], [5, 9]))

    def test_a_reset_time_that_cannot_be_is_not_handed_on(self):
        found, = fresher((week(8, 0, None, span=None),), (week(7, 60, 400 * self.DAY),), time.time())
        self.assertEqual((found.used, found.resets_at), (8, None))


class NoFiguresYet(Case):
    def test_an_app_that_may_ask_has_a_card_before_there_is_an_answer(self):
        panel = self.panel(lambda: ())
        self.assertEqual(self.after(panel), {"windows": [], "onRequest": True})

    def test_what_went_wrong_is_written_down_with_the_name_of_the_app(self):
        def fails():
            raise OSError("no network")
        with self.assertLogs(level="WARNING") as said:
            self.assertEqual(self.after(self.panel(fails)), {"windows": [], "onRequest": True})
        self.assertRegex(said.output[0], f"{NAME}.*OSError")


class NobodySignedIn(Case):
    def tell(self):
        if self.signed_in:
            return (week(41),)
        raise SignedOut("nobody signed in to claude")

    def setUp(self):
        super().setUp()
        self.signed_in = False

    def test_the_card_says_so_under_the_figures_there_are(self):
        with self.assertLogs(level="WARNING") as said:
            entry = self.after(self.panel(self.tell, (week(15, 60000, None, span=None),)))
        self.assertEqual((entry["signedOut"], self.figures(entry)), (True, [(None, 15, False)]))
        self.assertIn("SignedOut", said.output[0])

    def test_and_where_there_are_none(self):
        with self.assertLogs(level="WARNING"):
            self.assertEqual(self.after(self.panel(self.tell)), {"windows": [], "onRequest": True, "signedOut": True})

    def test_the_page_is_told_when_it_turns_out_and_when_it_is_over(self):
        may_answer = threading.Event()

        def tell():
            # Not before the first look is over: that one would tell the page of it already.
            may_answer.wait(30)
            return self.tell()
        panel = self.panel(tell)
        with self.assertLogs(level="WARNING"):
            self.look(panel)
            may_answer.set()
            self.after(panel)
            self.assertTrue(self.look(panel), "nothing but this has changed")
            self.assertFalse(self.look(panel))
        self.signed_in = True
        panel._asking[CLAUDE]._asked_at -= 1000
        entry = self.after(panel)
        self.assertNotIn("signedOut", entry)
        self.assertTrue(self.look(panel))

    def test_another_failure_is_not_taken_for_it(self):
        def fails():
            raise OSError("no network")
        with self.assertLogs(level="WARNING"):
            self.assertNotIn("signedOut", self.after(self.panel(fails, (week(15, 60000, None, span=None),))))

    def test_without_leave_nothing_is_said_of_it(self):
        panel = self.panel(self.tell)
        with self.assertLogs(level="WARNING"):
            self.after(panel)
        panel.save({"hidden": {"claude": True}})
        panel.save({"hidden": {"claude": False}})
        self.assertEqual(panel.snapshot()["usage"]["claude"], {"windows": [], "askable": True})
        panel.allow("claude")
        self.assertEqual(panel.snapshot()["usage"]["claude"], {"windows": [], "onRequest": True}, "nor what was true before, when leave is given again")


if __name__ == "__main__":
    unittest.main()
