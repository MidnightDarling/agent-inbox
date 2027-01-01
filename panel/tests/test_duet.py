"""Claude Duet in the panel: its channels, news of Projects, and where it is offered. All of it from made-up records."""
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import service  # noqa: E402  first: it puts the shared modules on the path
import panel_first  # noqa: E402
import panel_links  # noqa: E402
import duet  # noqa: E402
import feeds  # noqa: E402
import muse  # noqa: E402
from test_service import Folder, setUpModule  # noqa: E402,F401

DUET = service.IDS.index("duet")
LOOKS = {"chan_one": {"icon": "globe", "color": "rose", "folder": "Outside"}, "chan_plan": {"icon": "palette", "color": "orange", "project": True}}


class Channels(Folder):
    def note(self, key, target, at, unread=1, app=DUET):
        store = feeds.Store(self.folder / "inbox.sqlite")
        with store.c:
            store.c.execute("insert into notes values(?,?,?,?,?,?,?)", (app, key, target, "garden", "", at, unread))
        store.c.close()

    def duet(self, visible=("Claude Duet",), looks=lambda: LOOKS):
        self.enterContext(patch.object(duet, "looks", looks))
        self.service(visible=list(visible))
        return service.Service(self.folder, figures={}, roster=list, asking={})

    def test_a_reply_carries_the_look_of_its_channel(self):
        now = time.time()
        self.note("d:cmsg_a", "chan_one", now)
        self.note("d:cmsg_b", "chan_two", now - 1)
        shown = self.duet().snapshot()["replies"]
        self.assertEqual([(reply["app"], reply["channel"], reply["news"]) for reply in shown], [("duet", LOOKS["chan_one"], False), ("duet", {}, False)])

    def test_of_a_project_only_the_newest_news_is_handed_over(self):
        now = time.time()
        for at in range(3):
            self.note(f"{duet.NEWS}chan_plan:{at}", "chan_plan", now - at)
        self.note(f"{duet.NEWS}chan_gone:1", "chan_gone", now - 9)
        shown = self.duet().snapshot()["replies"]
        self.assertEqual([(reply["thread"], reply["at"], reply["news"], reply["channel"]) for reply in shown],
                         [("chan_plan", now, True, LOOKS["chan_plan"]), ("chan_gone", now - 9, True, {"project": True})])

    def test_news_that_is_read_takes_the_earlier_news_of_its_project_with_it(self):
        now = time.time()
        for at in range(3):
            self.note(f"{duet.NEWS}chan_plan:{at}", "chan_plan", now - 100 + at)
        self.note(f"{duet.NEWS}chan_other:1", "chan_other", now - 200)
        self.note("d:cmsg_a", "chan_plan", now - 300)
        subject = self.duet()
        subject.read(f"{duet.NEWS}chan_plan:1")
        store = subject.store()
        self.addCleanup(store.c.close)
        self.assertEqual({note.key: note.unread for note in store.items(DUET)},
                         {f"{duet.NEWS}chan_plan:0": 0, f"{duet.NEWS}chan_plan:1": 0, f"{duet.NEWS}chan_plan:2": 1, f"{duet.NEWS}chan_other:1": 1, "d:cmsg_a": 1})

    def test_it_cannot_be_connected_in_setup_where_its_app_is_not(self):
        for there in (False, True):
            with self.subTest(there=there), patch.object(duet, "here", return_value=there):
                subject = self.service(visible=["Claude Code"])
                subject.save({"hidden": {"duet": False}})
                self.assertEqual("Claude Duet" in subject.prefs()["visible"], there)
        with patch.object(duet, "here", return_value=False):
            subject = self.service(visible=["Claude Duet"])
            subject.save({"volume": 30})
            self.assertIn("Claude Duet", subject.prefs()["visible"], "one that is connected stays so until the user ends it")

    def test_replies_of_the_other_apps_carry_nothing_of_it(self):
        self.note("c:a", "local_x", time.time(), app=service.IDS.index("claude"))
        [reply] = self.duet(visible=["Claude Code"]).snapshot()["replies"]
        self.assertNotIn("channel", reply)

    def test_without_its_settings_the_replies_stay(self):
        def broken():
            raise OSError("gone")
        self.note("d:cmsg_a", "chan_one", time.time())
        with self.assertLogs(level="WARNING"):
            self.assertEqual([reply["channel"] for reply in self.duet(looks=broken).snapshot()["replies"]], [{}])

    def test_nothing_of_it_is_read_or_shown_until_it_is_connected(self):
        """Somebody who had connected Claude Code before is not taken to have connected Duet as well."""
        self.note("d:cmsg_a", "chan_one", time.time())
        read = []
        subject = self.duet(visible=["Claude Code"], looks=lambda: read.append("looks"))
        self.assertEqual(subject.snapshot()["replies"], [])
        self.assertTrue(subject.snapshot()["settings"]["hidden"]["duet"])
        store = subject.store()
        self.addCleanup(store.c.close)
        subject.scan(store, tuple((lambda since, app=app: read.append(app) or ()) for app in range(len(service.IDS))), None, None)
        self.assertEqual(read, [service.IDS.index("claude")])

    def test_it_shares_the_tab_of_claude(self):
        with patch.object(duet, "LIBRARY", self.folder):
            apps = {app["id"]: app for app in self.service().snapshot()["apps"]}
        self.assertEqual((apps["duet"]["name"], apps["duet"]["label"], apps["duet"]["within"]), ("Claude Duet", "Duet", "claude"))
        self.assertEqual((apps["claude"]["name"], apps["claude"]["family"]), ("Claude Code", "Claude"))
        self.assertEqual([name for name, app in apps.items() if "within" in app], ["duet", "build"])

    def test_it_is_offered_only_where_the_system_is_known_to_keep_what_it_said(self):
        for there in (True, False):
            with patch.object(duet, "LIBRARY", self.folder if there else None), patch.object(muse, "CACHE", None):
                self.assertEqual("duet" in [app["id"] for app in self.service().snapshot()["apps"]], there)
                self.assertEqual("duet" in [app["id"] for app in panel_first.offered({}, [True] * len(service.IDS))], there)

    def test_to_know_whether_it_is_there_nothing_inside_its_folder_is_looked_at(self):
        """macOS guards what is inside another app's container, and may ask the user about whoever looks there."""
        with patch.object(duet, "LIBRARY", self.folder / "container" / "Library"):
            self.assertEqual(panel_first.places()[DUET], (self.folder / "container",))

    def jumped(self, note, refused=False):
        """What is asked of the system when a note is pressed: the links that are opened, and the apps that are brought forward."""
        failing = {"side_effect": OSError() if refused else None}
        with patch.object(panel_links.system, "foreground") as forward, patch.object(panel_links.system, "open_uri", **failing) as link, \
                patch.object(panel_links.system, "open_in", **failing) as handed:
            panel_links.jump(note)
        return [call.args for call in [*link.call_args_list, *handed.call_args_list]], [call.args[0] for call in forward.call_args_list]

    def test_a_reply_leads_to_its_channel_in_duet_and_never_to_the_browser(self):
        """The address of a channel is one of the web: left to the system, it opens in the browser."""
        note = feeds.Note(DUET, "d:cmsg_a", "chan_01abcDEF", "garden", "Done.", 1.0)
        self.assertEqual(self.jumped(note), ([(DUET, "https://claude.ai/duet/chan_01abcDEF")], []))

    def test_news_leads_to_the_project_in_claude_where_its_words_are(self):
        note = feeds.Note(DUET, duet.NEWS + "chan_01abcDEF:1000", "chan_01abcDEF", "Atlas", "", 1.0)
        self.assertEqual(self.jumped(note), ([("claude://claude.ai/epitaxy/project/chan_01abcDEF",)], []))

    def test_a_target_that_is_no_channel_makes_no_link(self):
        for target in ("", "chan_", "chan_a/../b", "chan_a?x=1", "local_1", "chan_a\n"):
            note = feeds.Note(DUET, "d:cmsg_a", target, "garden", "Done.", 1.0)
            self.assertEqual((panel_links.address(note), self.jumped(note)), (None, ([], [DUET])))

    def test_where_the_link_cannot_be_opened_the_app_comes_forward(self):
        for key, app in (("d:cmsg_a", DUET), (duet.NEWS + "chan_a1:1", service.IDS.index("claude"))):
            with self.subTest(key=key), self.assertLogs(level="WARNING"):
                self.assertEqual(self.jumped(feeds.Note(DUET, key, "chan_a1", "garden", "", 1.0), refused=True)[1], [app])

    def test_the_page_is_told_whether_the_app_is_here(self):
        for there in (True, False):
            with patch.object(duet, "LIBRARY", self.folder / ("container" if there else "nowhere") / "Library"):
                (self.folder / "container").mkdir(exist_ok=True)
                [entry] = [app for app in self.service().snapshot()["apps"] if app["id"] == "duet"]
                self.assertEqual(entry.get("missing", False), not there)

    def test_the_page_is_told_when_the_app_comes_or_goes_while_the_panel_runs(self):
        with patch.object(duet, "LIBRARY", self.folder / "container" / "Library"):
            subject = self.service(visible=[])
            store = subject.store()
            self.addCleanup(store.c.close)
            look = lambda: subject.scan(store, tuple((lambda since: ()) for _ in service.IDS), None, None)
            look()
            self.assertFalse(look())
            (self.folder / "container").mkdir()
            self.assertEqual((look(), look()), (True, False))

    def test_it_rings_with_the_sound_of_claude(self):
        subject = self.service(visible=["Claude Duet"], tones=["wood", "water", "drum", "flute", "pulse"], more_tones=["glass", "wood"])
        played, now = [], time.time() + 5
        subject._player = type("Player", (), {"play": lambda _, tone, volume: played.append(tone)})()
        subject._ring(DUET, [], [feeds.Note(DUET, "d:cmsg_a", "chan_one", "garden", "Done.", now, True)], subject.prefs())
        self.assertEqual(played, ["drum"])

    def test_the_sounds_chosen_before_there_was_duet_are_kept(self):
        subject = self.service(visible=["Muse"], tones=["drum", "drum", "drum", "drum", "drum"], more_tones=["water"])
        tones = subject.snapshot()["settings"]["tones"]
        self.assertEqual((tones["claude"], tones["muse"], tones["duet"]), ("drum", "water", "hammer"))


if __name__ == "__main__":
    unittest.main()
