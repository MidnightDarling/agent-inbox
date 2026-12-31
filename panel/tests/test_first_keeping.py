"""What the first run keeps: one app's choice at a time, written into the settings as their file holds them now,
and answered as it was really kept. Leave to ask a vendor that was taken back must never come back by the way."""
from contextlib import nullcontext
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service  # first: it puts the modules the panel shares with the old one on the path
import panel_first as first
import panel_keeping
import panel_prefs
from at_work import nobody_at_work
from test_service import Quiet

GPT, AG = service.feeds.NAMES[service.IDS.index("gpt")], service.feeds.NAMES[service.IDS.index("ag")]
ALL = [True] * len(service.IDS)
KEPT = {"connected": True, "asking": True, "saved": True}


class Keeping(unittest.TestCase):
    """A folder of settings, and panels on it where Antigravity's usage has to be asked of its vendor's tool."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.wanted = []
        # Asking a vendor is stood in for: every time an answer is wanted is counted, and no tool is run.
        asked = Mock(get=lambda turn: self.wanted.append(1) or (), failed_with=lambda kind: False)
        self.enterContext(patch.object(service, "Asked", lambda reader, **kept: asked))
        nobody_at_work(self)
        # A test must not make a sound: a reply that arrives here rings the stand-in, and no player is started.
        self.enterContext(patch.object(service.alerts, "Player", Quiet))
        # Nor may it depend on which language the computer it runs on speaks: here none is told.
        self.enterContext(patch.object(service.system, "preferred_languages", return_value=[]))

    def saved(self, **prefs):
        (self.folder / "panel.json").write_text(json.dumps(prefs), "utf8")

    def panel(self):
        return service.Service(self.folder, figures={}, roster=list, asking={1: tuple}, tools={1: lambda: "/tool"})

    def history(self, panel):
        """The panel's history, closed again when the test ends: Windows cannot clear a folder that holds an open file."""
        store = panel.store()
        self.addCleanup(store.c.close)
        return store

    def bridge(self, live, there=ALL):
        return first.FirstBridge(live, "# HOWL\n", lambda: there, lambda: None, lambda: None)

    def after_a_restart(self):
        """What a panel started afresh goes by: the apps connected, those that may ask, and how often its first look asked."""
        again = self.panel()
        again.snapshot()
        return again.prefs().get("visible"), again.prefs().get("usage_allowed"), len(self.wanted)

    def unreadable(self):
        """The settings' file is there and cannot be read, as when another program holds it."""
        read = Path.read_bytes

        def refuse(path):
            if path.name == "panel.json":
                raise PermissionError("the settings cannot be read")
            return read(path)
        return patch.object(Path, "read_bytes", refuse)

    def failing(self, writes):
        """Writing the settings fails for the first `writes` of them."""
        replace, left = panel_keeping.os.replace, [writes]

        def refuse(source, target):
            if left[0] > 0:
                left[0] -= 1
                raise PermissionError("the settings cannot be replaced")
            return replace(source, target)
        return patch.object(panel_keeping.os, "replace", refuse)


class OneChoice(unittest.TestCase):
    def test_one_apps_choice_leaves_every_other_app_and_setting_as_it_was(self):
        before = {"visible": [AG, "Grok"], "usage_allowed": [AG], "language": "de", "volume": 30}
        after = panel_prefs.choosing(before, service.IDS.index("gpt"), True, False)
        self.assertEqual(after, {**before, "visible": [GPT, AG, "Grok"]})
        self.assertEqual(before["visible"], [AG, "Grok"], "the settings handed in are not changed")

    def test_a_connection_made_without_leave_to_ask_takes_an_old_leave_away(self):
        after = panel_prefs.choosing({"visible": [AG], "usage_allowed": [AG]}, service.IDS.index("ag"), True, False)
        self.assertEqual((after["visible"], after["usage_allowed"]), ([AG], []))

    def test_leave_to_ask_is_only_kept_with_a_connection(self):
        app = service.IDS.index("ag")
        self.assertEqual(panel_prefs.choosing({}, app, False, True)["usage_allowed"], [])
        self.assertEqual(panel_prefs.choosing({"usage_allowed": [AG, "Grok"]}, app, True, True)["usage_allowed"], [AG])


class Changing(Keeping):
    def test_a_change_is_made_to_the_settings_as_their_file_holds_them_now(self):
        self.saved(visible=[AG], language="de")
        mine, other = self.panel(), self.panel()
        other.save({"hidden": {"ag": True}, "language": "en"})
        kept = mine.change(lambda prefs: {**prefs, "volume": 20})
        self.assertEqual((kept["visible"], kept["language"], kept["volume"]), ([], "en", 20))
        self.assertEqual(mine.prefs(), kept, "from then on this panel goes by them too")
        self.assertEqual(json.loads((self.folder / "panel.json").read_text("utf8")), kept)

    def test_settings_written_while_a_change_is_at_work_are_read_again(self):
        self.saved(visible=[AG], usage_allowed=[AG])
        mine = self.panel()
        seen = []

        def alter(prefs):
            seen.append(prefs["visible"])
            if len(seen) == 1:
                # Written by someone who does not know the lock: panels that do would wait.
                self.saved(visible=[], usage_allowed=[])
            return {**prefs, "volume": 20}
        kept = mine.change(alter)
        self.assertEqual(seen, [[AG], []])
        self.assertEqual((kept["visible"], kept["usage_allowed"]), ([], []), "what the other panel took away stays away")

    def test_settings_that_never_hold_still_are_not_written_over(self):
        self.saved(visible=[AG])
        mine, turns = self.panel(), []

        def alter(prefs):
            turns.append(1)
            self.saved(visible=[AG], turn=len(turns))
            return {**prefs, "volume": 20}
        with self.assertRaises(OSError):
            mine.change(alter)
        self.assertNotIn("volume", json.loads((self.folder / "panel.json").read_text("utf8")))

    def test_a_change_that_cannot_be_written_leaves_everything_as_it_was(self):
        self.saved(visible=[AG])
        mine = self.panel()
        with self.failing(1), self.assertRaises(OSError):
            mine.change(lambda prefs: {**prefs, "visible": []})
        self.assertEqual((mine.prefs()["visible"], mine.on_file()["visible"]), ([AG], [AG]))
        self.assertEqual([path.name for path in self.folder.glob("*.json")], ["panel.json"], "no half-written file is left behind")


class AnotherPanel(Keeping):
    """Two panels on one folder: this one is on its first run while the other takes Antigravity's leave away."""

    def setUp(self):
        super().setUp()
        self.saved(visible=[AG], usage_allowed=[AG])
        self.mine, other = self.panel(), self.panel()
        other.save({"hidden": {"ag": True}})

    def test_connecting_another_app_does_not_bring_back_what_the_other_panel_took_away(self):
        self.assertEqual(self.bridge(self.mine).connect("gpt", True), {"connected": True, "asking": False, "saved": True})
        self.assertEqual(self.after_a_restart(), ([GPT], [], 0))

    def test_only_leaving_the_page_does_not_bring_it_back_either(self):
        self.bridge(self.mine).done()
        self.assertEqual(self.after_a_restart(), ([], [], 0))

    def test_an_app_the_other_panel_disconnected_cannot_be_allowed_to_ask_from_this_one(self):
        self.assertEqual(self.bridge(self.mine).allow("ag"), {"connected": False, "asking": False, "saved": True})
        self.assertEqual(self.after_a_restart(), ([], [], 0))

    def test_the_panel_that_follows_goes_by_what_the_file_says(self):
        self.bridge(self.mine).done()
        self.assertEqual((self.mine.prefs()["visible"], self.mine.prefs()["usage_allowed"]), ([], []))
        self.mine.snapshot()
        self.assertEqual(self.wanted, [], "the vendor the other panel took leave from is not asked by this one")

    def test_what_this_panel_shows_afterwards_is_what_was_kept(self):
        self.bridge(self.mine).connect("gpt", True)
        hidden = self.mine.snapshot()["settings"]["hidden"]
        self.assertEqual([name for name, off in hidden.items() if not off], ["gpt"])


class WhatWasKept(Keeping):
    """Antigravity is connected and may ask. It is disconnected, and connected again with the vendor line off."""

    def again(self, failures):
        self.saved(visible=[AG], usage_allowed=[AG])
        bridge = self.bridge(self.panel())
        with self.failing(failures), self.assertLogs(level="WARNING") if failures else nullcontext():
            return bridge.connect("ag", False), bridge.connect("ag", True, False)

    def test_both_kept(self):
        answers = self.again(0)
        self.assertEqual(answers, ({"connected": False, "asking": False, "saved": True}, {"connected": True, "asking": False, "saved": True}))
        self.assertEqual(self.after_a_restart(), ([AG], [], 0))

    def test_the_disconnect_not_kept_and_the_new_connection_kept(self):
        off, on = self.again(1)
        self.assertEqual(off, {**KEPT, "saved": False}, "the page is told the app is still connected and may still ask")
        self.assertEqual(on, {"connected": True, "asking": False, "saved": True})
        self.assertEqual(self.after_a_restart(), ([AG], [], 0), "the line that was off when connecting is off in the file")

    def test_neither_kept(self):
        off, on = self.again(2)
        self.assertEqual((off, on), ({**KEPT, "saved": False}, {**KEPT, "saved": False}), "the page is told what the file still says")
        self.assertEqual(self.after_a_restart(), ([AG], [AG], 1))

    def test_leave_to_ask_is_kept_in_the_same_writing_as_its_connection(self):
        live = self.panel()
        writes = []
        with patch.object(live, "_keep", side_effect=lambda prefs: writes.append(prefs) or service.Service._keep(live, prefs)):
            self.assertEqual(self.bridge(live).connect("ag", True, True), KEPT)
        self.assertEqual([(prefs["visible"], prefs["usage_allowed"]) for prefs in writes], [([AG], [AG])])


class Unreadable(Keeping):
    """The settings' file is there and cannot be read just now. It is never taken for empty settings."""

    def setUp(self):
        super().setUp()
        self.saved(visible=[AG, "Grok"], usage_allowed=[AG], language="de", volume=30)
        self.text = (self.folder / "panel.json").read_text("utf8")
        self.bridge_ = self.bridge(self.panel())

    def test_connecting_another_app_writes_nothing_over_settings_it_could_not_read(self):
        with self.unreadable(), self.assertLogs(level="WARNING"), self.assertRaises(OSError):
            self.bridge_.connect("gpt", True)
        self.assertEqual((self.folder / "panel.json").read_text("utf8"), self.text)

    def test_a_disconnect_is_not_answered_as_kept_when_nothing_could_be_read_or_written(self):
        with self.unreadable(), self.failing(1), self.assertLogs(level="WARNING"), self.assertRaises(OSError):
            self.bridge_.connect("ag", False)
        self.assertEqual(self.after_a_restart(), ([AG, "Grok"], [AG], 1), "and the page, given no answer, shows it as it last knew it")

    def test_allowing_writes_nothing_either(self):
        with self.unreadable(), self.assertLogs(level="WARNING"), self.assertRaises(OSError):
            self.bridge_.allow("ag")
        self.assertEqual((self.folder / "panel.json").read_text("utf8"), self.text)

    def test_a_file_that_holds_no_settings_is_started_afresh_as_when_the_panel_starts(self):
        (self.folder / "panel.json").write_text("{ not settings", "utf8")
        with self.assertLogs(level="WARNING"):
            live = self.panel()
        self.assertEqual(self.bridge(live).connect("gpt", True), {"connected": True, "asking": False, "saved": True})
        self.assertEqual(self.after_a_restart(), ([GPT], [], 0))


class Unsure(Keeping):
    """This panel leaves its first run just when the settings cannot be read, so it does not know what another panel decided."""

    def test_no_vendor_is_asked_until_the_settings_could_be_read_again(self):
        self.saved(visible=[AG], usage_allowed=[AG])
        mine, other = self.panel(), self.panel()
        other.save({"hidden": {"ag": True}})
        with self.unreadable(), self.assertLogs(level="WARNING"):
            self.bridge(mine).done()
            mine.snapshot()
            self.assertEqual(self.wanted, [], "the leave may have been taken back, so it is not used")
            self.assertEqual(mine.prefs()["visible"], [AG], "the settings it had are kept, not emptied")
        mine.snapshot()
        self.assertEqual((mine.prefs()["visible"], mine.prefs()["usage_allowed"], self.wanted), ([], [], []))

    def test_leave_that_still_stands_is_used_again_once_it_was_read(self):
        self.saved(visible=[AG], usage_allowed=[AG])
        mine = self.panel()
        with self.unreadable(), self.assertLogs(level="WARNING"):
            self.bridge(mine).done()
            mine.snapshot()
            self.assertEqual(self.wanted, [])
        mine.snapshot()
        self.assertEqual(self.wanted, [1])

    def test_a_look_that_began_unsure_asks_no_vendor_even_when_the_settings_are_read_meanwhile(self):
        self.saved(visible=[AG], usage_allowed=[AG])
        mine, other = self.panel(), self.panel()
        other.save({"hidden": {"ag": True}})
        unreadable = self.unreadable()
        unreadable.start()
        self.addCleanup(unreadable.stop)
        with self.assertLogs(level="WARNING"):
            self.bridge(mine).done()

        def reader(since):
            # While the watch is looking at the records, the file can be read again and the page asks for everything anew.
            unreadable.stop()
            mine.snapshot()
            return ()
        mine.scan(self.history(mine), [reader] * len(service.IDS), None, None)
        self.assertEqual(self.wanted, [], "leave read before the settings were sure is not used after they are")
        self.assertEqual(mine.prefs()["usage_allowed"], [])

    def test_a_look_under_way_when_the_leave_was_taken_back_asks_by_what_holds_just_before_asking(self):
        self.saved(visible=[AG], usage_allowed=[AG])
        mine, other = self.panel(), self.panel()

        def reader(since):
            # While this look reads the replies, the other panel takes the leave back and this one leaves its first run unable to read that.
            other.save({"hidden": {"ag": True}})
            with self.unreadable(), self.assertLogs(level="WARNING"):
                self.bridge(mine).done()
            return ()
        mine.scan(self.history(mine), [reader] * len(service.IDS), None, None)
        self.assertEqual(self.wanted, [], "leave read when the look began is not what the vendor is asked by")

    def test_a_look_under_way_asks_no_vendor_once_the_settings_read_anew_took_the_leave_away(self):
        self.saved(visible=[AG], usage_allowed=[AG])
        mine, other = self.panel(), self.panel()

        def reader(since):
            other.save({"hidden": {"ag": True}})
            self.bridge(mine).done()
            return ()
        mine.scan(self.history(mine), [reader] * len(service.IDS), None, None)
        self.assertEqual(self.wanted, [])

    def test_the_watch_asks_no_vendor_either(self):
        self.saved(visible=[AG], usage_allowed=[AG])
        mine = self.panel()
        with self.unreadable(), self.assertLogs(level="WARNING"):
            self.bridge(mine).done()
            mine.scan(self.history(mine), [lambda since: ()] * len(service.IDS), None, None)
        self.assertEqual(self.wanted, [])


class RecordsGone(Keeping):
    def test_an_app_whose_records_are_gone_can_still_be_disconnected_and_loses_its_leave(self):
        self.saved(visible=[AG, GPT], usage_allowed=[AG])
        bridge = self.bridge(self.panel(), there=[False] * len(service.IDS))
        self.assertEqual(bridge.connect("ag", False), {"connected": False, "asking": False, "saved": True})
        self.assertEqual(self.after_a_restart(), ([GPT], [], 0))

    def test_it_cannot_be_connected_and_nothing_else_is_taken_for_an_app(self):
        bridge = self.bridge(self.panel(), there=[False] * len(service.IDS))
        for name, on in (("ag", True), ("nothing", False), (None, False), (["ag"], False), (1, False)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                bridge.connect(name, on)
        self.assertFalse((self.folder / "panel.json").exists())


class Silent(Keeping):
    def test_a_panel_made_here_rings_a_stand_in_and_never_a_real_player(self):
        self.assertIsInstance(self.panel()._player, Quiet)


if __name__ == "__main__":
    unittest.main()
