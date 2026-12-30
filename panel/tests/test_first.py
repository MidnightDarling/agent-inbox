"""The first run: when its page is shown, what it offers, what connecting does, and that it is shown once."""
import builtins
import json
import logging
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app
import panel_first as first
import panel_gallery
import panel_keys
import panel_wake
import service

SCREEN = Mock(x=0, y=0, width=1440, height=900)
ALL = [True] * len(service.IDS)
NONE = [False] * len(service.IDS)


def setUpModule():
    # Muse and Duet are offered only where the system is known to keep what they said. Here it is, on whatever system this runs.
    for there in (patch.object(service.muse, "CACHE", Path("/made/up/muse")), patch.object(service.duet, "LIBRARY", Path("/made/up/duet"))):
        there.start()
        unittest.addModuleCleanup(there.stop)


class Folder(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def service(self, **prefs):
        if prefs:
            (self.folder / "panel.json").write_text(json.dumps(prefs), "utf8")
        return service.Service(self.folder, figures={}, roster=list, asking={})


class Wanted(unittest.TestCase):
    def test_a_panel_that_was_never_opened_starts_with_the_first_run(self):
        self.assertTrue(first.wanted(False, [], live=True))

    def test_once_seen_it_is_not_shown_again(self):
        self.assertFalse(first.wanted(True, [], live=True))

    def test_it_can_be_asked_for_again(self):
        self.assertTrue(first.wanted(True, ["--first"], live=True))
        self.assertTrue(first.wanted(False, ["--mock", "--first"], live=False))

    def test_made_up_data_goes_straight_to_the_panel(self):
        self.assertFalse(first.wanted(False, ["--mock"], live=False))

    def test_going_straight_to_the_panel_skips_it(self):
        self.assertFalse(first.wanted(False, ["--no-wake"], live=True))


class Seen(Folder):
    def test_that_it_was_seen_is_kept_in_a_file_of_its_own(self):
        self.assertFalse(first.seen(self.folder))
        first.mark(self.folder)
        self.assertTrue(first.seen(self.folder))
        self.assertFalse((self.folder / "panel.json").exists(), "the settings belong to whoever changes them")

    def test_settings_do_not_make_it_seen(self):
        self.service(visible=["Claude Code"], wake=False, welcomed=True)
        self.assertFalse(first.seen(self.folder))

    def test_a_folder_that_cannot_be_looked_at_counts_as_not_seen(self):
        self.assertFalse(first.seen(Mock(__truediv__=Mock(return_value=Mock(is_file=Mock(side_effect=PermissionError()))))))


class Found(unittest.TestCase):
    def places(self, folder, there):
        names = ("gpt", "ag", "claude", "hermes", "grok", "muse", "duet")
        for name in there:
            (folder / name).mkdir()
        return tuple((folder / name,) for name in names)

    def test_an_app_is_found_where_its_records_are_and_nowhere_else(self):
        with tempfile.TemporaryDirectory() as tmp:
            places = self.places(Path(tmp), ("claude", "hermes"))
            self.assertEqual(first.found(places), [False, False, True, True, False, False, False])

    def test_hermes_is_found_by_its_other_agents_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "profiles").mkdir()
            import desktop_feeds
            with patch.object(desktop_feeds, "HERMES_DB", Path(tmp) / "state.db"):
                self.assertTrue(first.found()[service.feeds.NAMES.index("Hermes")])

    def test_any_one_of_an_apps_places_is_enough(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "desktop").mkdir()
            self.assertEqual(first.found(((Path(tmp, "cli"), Path(tmp, "desktop")),)), [True])

    def test_looking_for_an_app_opens_none_of_its_records(self):
        refuse = Mock(side_effect=AssertionError("a record was opened"))
        with tempfile.TemporaryDirectory() as tmp:
            places = self.places(Path(tmp), ("gpt", "claude"))
            (Path(tmp) / "claude" / "session.jsonl").write_text("{}", "utf8")
            with patch.object(builtins, "open", refuse), patch.object(sqlite3, "connect", refuse), \
                    patch.object(Path, "open", refuse), patch.object(Path, "iterdir", refuse):
                self.assertEqual(first.found(places), [True, False, True, False, False, False, False])

    def test_a_place_that_cannot_be_looked_at_counts_as_not_there(self):
        place = Mock(exists=Mock(side_effect=PermissionError()))
        self.assertEqual(first.found(((place,),)), [False])

    def test_there_is_a_place_for_every_app_in_the_readers_order(self):
        self.assertEqual(len(first.places()), len(service.feeds.NAMES))
        self.assertEqual(len(service.IDS), len(service.feeds.NAMES))

    def test_who_uses_grok_only_in_a_terminal_is_offered_it_too(self):
        import grok
        import usage_grok

        with tempfile.TemporaryDirectory() as tmp, patch.object(grok, "RECORDS", Path(tmp) / "nowhere"):
            for tool, there in ((None, False), (Path(tmp), True)):
                with patch.object(usage_grok, "find", return_value=tool):
                    self.assertIs(first.found()[service.GROK], there)

    def test_each_app_is_found_by_its_own_records_and_by_no_other_apps(self):
        import desktop_feeds
        import duet
        import grok
        import muse
        import usage_grok

        feeds = service.feeds
        # Where each app's records are looked for, and what stands there when it has some.
        own = {"gpt": (feeds, "CODEX", "gpt/thread_history_1.sqlite"), "ag": (feeds, "AG", "ag"), "claude": (feeds, "CLAUDE", "claude"),
               "hermes": (desktop_feeds, "HERMES_DB", "hermes"), "grok": (grok, "RECORDS", "grok"),
               "build": (service.grok_build, "RECORD", "build/state.vscdb"), "muse": (muse, "CACHE", "muse/" + muse.TALK), "duet": (duet, "LIBRARY", "duet/Library")}
        self.assertEqual(sorted(own), sorted(service.IDS))
        for name, (_, _, record) in [*own.items(), ("claude", (feeds, "DESKTOP", "desktop"))]:
            with self.subTest(app=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                with patch.multiple(feeds, CODEX=root / "gpt", AG=root / "ag", CLAUDE=root / "claude", DESKTOP=root / "desktop"), \
                        patch.object(desktop_feeds, "HERMES_DB", root / "hermes"), patch.object(service.grok_build, "RECORD", root / "build/state.vscdb"), \
                        patch.object(grok, "RECORDS", root / "grok"), patch.object(muse, "CACHE", root / "muse"), patch.object(duet, "LIBRARY", root / "duet/Library"), \
                        patch.object(usage_grok, "find", return_value=None):
                    self.assertEqual(first.found(), NONE)
                    (root / record).parent.mkdir(parents=True, exist_ok=True)
                    (root / record).touch()
                    self.assertEqual(first.found(), [other == name for other in service.IDS])


class Offered(unittest.TestCase):
    def test_the_everyday_three_come_first_and_grok_and_hermes_after(self):
        self.assertEqual([entry["id"] for entry in first.offered({}, ALL)], ["claude", "duet", "gpt", "ag", "grok", "build", "hermes", "muse"])

    def test_an_app_with_no_record_on_this_computer_is_not_offered(self):
        there = [name in ("gpt", "hermes") for name in service.IDS]
        self.assertEqual([entry["id"] for entry in first.offered({}, there)], ["gpt", "hermes"])
        self.assertEqual(first.offered({}, NONE), [])

    def test_nothing_is_connected_until_the_user_connects_it(self):
        self.assertEqual({entry["connected"] for entry in first.offered({}, ALL)}, {False})

    def test_an_app_connected_before_is_shown_as_connected(self):
        lit = [entry["id"] for entry in first.offered({"visible": ["Claude Code", "Grok"]}, ALL) if entry["connected"]]
        self.assertEqual(lit, ["claude", "grok"])

    def test_an_app_carries_the_name_the_panel_gives_it(self):
        self.assertEqual(first.offered({}, ALL)[0], {"id": "claude", "name": "Claude Code", "connected": False, "usage": None, "asking": False})

    def test_an_app_says_how_its_usage_is_had_and_whether_it_may_already_ask(self):
        apps = first.offered({"usage_allowed": ["Antigravity"]}, ALL, {"claude": "here", "ag": "asks"}.get)
        self.assertEqual([(app["id"], app["usage"], app["asking"]) for app in apps[:4]],
                         [("claude", "here", False), ("duet", None, False), ("gpt", None, False), ("ag", "asks", True)])


class Family(unittest.TestCase):
    """Claude Code and Duet stand under one name, so each is offered where the other is here."""

    def offered(self, *here, prefs=None):
        return {entry["id"]: entry for entry in first.offered(prefs or {}, [name in here for name in service.IDS])}

    def test_one_that_is_not_here_is_offered_as_missing_beside_the_one_that_is(self):
        self.assertEqual({name: (entry.get("within"), entry.get("missing", False)) for name, entry in self.offered("claude").items()},
                         {"claude": (None, False), "duet": ("claude", True)})
        self.assertEqual({name: entry.get("missing", False) for name, entry in self.offered("duet").items()}, {"claude": True, "duet": False})

    def test_where_neither_is_here_there_is_no_claude(self):
        self.assertEqual(list(self.offered("gpt")), ["gpt"])

    def test_where_duet_is_not_known_claude_code_stands_alone(self):
        with patch.object(service.duet, "LIBRARY", None):
            self.assertEqual(self.offered("claude"), {"claude": {"id": "claude", "name": "Claude Code", "connected": False, "usage": None, "asking": False}})
            self.assertEqual(self.offered("duet"), {})


class Bridge(Folder):
    def bridge(self, live, there=ALL, over=lambda: None, arrived=lambda: None, poem="# HOWL\n"):
        return first.FirstBridge(live, poem, lambda: there, arrived, over)

    def test_only_these_requests_can_be_made_from_the_page(self):
        names = sorted(name for name in dir(self.bridge(None)) if not name.startswith("_"))
        self.assertEqual(names, ["allow", "connect", "done", "first", "here"])

    def test_the_page_is_handed_the_poem_as_the_file_has_it(self):
        text = first.poem()
        self.assertEqual(text, (Path(__file__).resolve().parents[2] / "HOWL.md").read_text("utf8"))
        self.assertEqual(self.bridge(None, poem=text).first()["poem"], text)

    def test_the_page_is_told_the_language_the_motion_and_the_apps(self):
        given = self.bridge(self.service(language="de", motion="rich", visible=["Hermes"]), there=[True] * 4 + [False] * (len(service.IDS) - 4)).first()
        self.assertEqual((given["language"], given["motion"]), ("de", "rich"))
        self.assertEqual([(entry["id"], entry["connected"]) for entry in given["apps"]],
                         [("claude", False), ("duet", False), ("gpt", False), ("ag", False), ("hermes", True)])

    def test_connecting_an_app_is_saved_and_is_what_the_panel_then_reads(self):
        live = self.service()
        bridge = self.bridge(live)
        self.assertTrue(bridge.connect("claude", True))
        self.assertTrue(bridge.connect("hermes", True))
        self.assertTrue(bridge.connect("hermes", False))
        again = service.Service(self.folder, figures={}, roster=list, asking={})
        self.assertEqual([name for name, off in again.snapshot()["settings"]["hidden"].items() if not off], ["claude"])

    def test_connecting_leaves_the_other_settings_alone(self):
        live = self.service(language="de", volume=30, sound=False, tones=["off"] * 7, welcomed=False)
        self.bridge(live).connect("gpt", True)
        settings = live.snapshot()["settings"]
        self.assertEqual((settings["language"], settings["volume"], settings["sound"], settings["tones"]["gpt"]), ("de", 30, False, "off"))

    def test_an_app_that_is_not_offered_cannot_be_connected(self):
        live = self.service()
        bridge = self.bridge(live, there=[name == "claude" for name in service.IDS])
        for wrong in ("gpt", "nothing", None, 3, ["claude"]):
            with self.assertRaises(ValueError):
                bridge.connect(wrong, True)
        with self.assertRaises(ValueError):
            bridge.connect("claude", "yes")
        self.assertEqual(live.prefs().get("visible"), None)

    def asking(self, tool=lambda: "/tool"):
        """A service where Antigravity's usage has to be asked for, and Claude's is read here."""
        return service.Service(self.folder, figures={2: lambda: ()}, roster=list, asking={1: lambda: ()}, tools={1: tool})

    def test_the_page_is_told_how_each_apps_usage_is_had(self):
        routes = {app["id"]: app["usage"] for app in self.bridge(self.asking()).first()["apps"]}
        self.assertEqual((routes["claude"], routes["ag"], routes["gpt"]), ("here", "asks", None))
        missing = {app["id"]: app["usage"] for app in self.bridge(self.asking(tool=lambda: None)).first()["apps"]}
        self.assertIsNone(missing["ag"], "where the vendor's tool is not on this computer there is nothing to switch on")
        both = service.Service(self.folder, figures={0: lambda: ()}, roster=list, asking={0: lambda: ()}, tools={0: lambda: "/codex"})
        self.assertEqual({app["id"]: app["usage"] for app in self.bridge(both).first()["apps"]}["gpt"], "both")
        self.assertEqual(self.bridge(both).connect("gpt", True, True), {"connected": True, "asking": True, "saved": True})

    def test_asking_a_vendor_is_a_line_of_its_own_and_only_for_a_connected_app(self):
        live = self.asking()
        bridge = self.bridge(live)
        self.assertEqual(bridge.allow("ag"), {"connected": False, "asking": False, "saved": True})
        self.assertEqual(live.prefs().get("usage_allowed", []), [], "an app that is not connected is not allowed anything")
        bridge.connect("ag", True)
        self.assertEqual(live.prefs().get("usage_allowed"), [], "connecting alone does not let the vendor be asked")
        self.assertEqual(bridge.allow("ag"), {"connected": True, "asking": True, "saved": True})
        self.assertEqual(live.prefs()["usage_allowed"], ["Antigravity"])

    def test_the_choice_to_ask_a_vendor_is_kept_with_the_connection_it_was_made_for(self):
        live = self.asking()
        bridge = self.bridge(live)
        self.assertEqual(bridge.connect("ag", True, True), {"connected": True, "asking": True, "saved": True})
        self.assertEqual(live.prefs()["usage_allowed"], ["Antigravity"])
        self.assertEqual(bridge.connect("ag", False), {"connected": False, "asking": False, "saved": True})
        self.assertEqual(bridge.connect("ag", True), {"connected": True, "asking": False, "saved": True})
        self.assertEqual(live.prefs()["usage_allowed"], [], "a new connection made with the line off may not ask")

    def test_the_choice_to_ask_is_ignored_where_there_is_nothing_to_ask(self):
        live = self.asking(tool=lambda: None)
        bridge = self.bridge(live)
        self.assertEqual(bridge.connect("ag", True, True), {"connected": True, "asking": False, "saved": True})
        self.assertEqual(bridge.connect("claude", True, True), {"connected": True, "asking": False, "saved": True})
        self.assertEqual(live.prefs().get("usage_allowed"), [])
        with self.assertRaises(ValueError):
            bridge.connect("claude", True, "yes")

    def test_only_an_app_whose_usage_has_to_be_asked_for_can_be_allowed(self):
        bridge = self.bridge(self.asking())
        bridge.connect("claude", True)
        for wrong in ("claude", "gpt", "nothing", None, 2):
            with self.assertRaises(ValueError):
                bridge.allow(wrong)

    def test_with_made_up_data_nothing_is_saved(self):
        bridge = self.bridge(None)
        self.assertEqual(bridge.connect("claude", True), {"connected": True, "asking": False, "saved": True})
        self.assertEqual(bridge.connect("ag", True, True), {"connected": True, "asking": True, "saved": True})
        self.assertEqual(bridge.connect("ag", False), {"connected": False, "asking": False, "saved": True})
        self.assertEqual(bridge.allow("ag"), {"connected": True, "asking": True, "saved": True})
        self.assertTrue(bridge.done())
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_leaving_the_page_marks_it_seen_and_gives_way_once(self):
        live, over = self.service(), []
        bridge = self.bridge(live, over=lambda: over.append(1))
        self.assertFalse(first.seen(self.folder))
        bridge.done()
        bridge.done()
        self.assertEqual(over, [1])
        self.assertTrue(first.seen(self.folder))

    def test_leaving_the_page_leaves_the_settings_to_whoever_changed_them_last(self):
        # Another panel on the same folder disconnects an app after this one read the settings.
        self.service(visible=["Claude Code", "Antigravity"], usage_allowed=["Antigravity"])
        mine = service.Service(self.folder, figures={}, roster=list, asking={})
        other = service.Service(self.folder, figures={}, roster=list, asking={})
        other.save({"hidden": {"ag": True}})
        saved = (self.folder / "panel.json").read_text("utf8")
        self.bridge(mine).done()
        self.assertEqual((self.folder / "panel.json").read_text("utf8"), saved, "what the other panel decided is not written over")

    def test_the_panel_follows_even_when_it_cannot_be_written_down_that_the_page_was_seen(self):
        live, over = self.service(), []
        bridge = self.bridge(live, over=lambda: over.append(1))
        with patch.object(first, "mark", side_effect=OSError("full")), self.assertLogs(level="WARNING"):
            self.assertTrue(bridge.done())
        self.assertEqual(over, [1])

    def test_a_poem_that_is_not_set_as_the_page_reads_it_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            for text in ("words\n\n---\n\nmore\n\n---\n\n*me*\n", "# HOWL\n\nwords\n", "# HOWL\n\n---\n\na\n\n---\n\nb\n\n---\n"):
                Path(tmp, "poem.md").write_text(text, "utf8")
                with patch.object(first, "POEM", Path(tmp, "poem.md")), self.assertRaises(ValueError):
                    first.poem()

    def test_a_page_that_never_got_as_far_as_leaving_is_shown_again(self):
        bridge = self.bridge(self.service())
        bridge.first()
        bridge.connect("claude", True)
        self.assertFalse(first.seen(self.folder))

    def test_an_app_that_is_not_here_cannot_be_connected_and_can_be_disconnected(self):
        live = self.service(visible=["Claude Duet"])
        bridge = self.bridge(live, there=[name == "claude" for name in service.IDS])
        self.assertFalse(bridge.connect("duet", False)["connected"])
        with self.assertRaises(ValueError):
            bridge.connect("duet", True)

    def test_with_made_up_data_the_page_speaks_as_the_made_up_panel_does(self):
        given = first.FirstBridge(None, "", lambda: ALL, lambda: None, lambda: None, motion="rich").first()
        self.assertEqual((given["language"], given["motion"], len(given["apps"])), ("zh-CN", "rich", 8))
        self.assertEqual(self.bridge(None).first()["motion"], "calm")

    def test_apps_that_cannot_be_looked_for_leave_the_poem_and_offer_none(self):
        bridge = first.FirstBridge(None, "# HOWL\n", Mock(side_effect=OSError("gone")), lambda: None, lambda: None)
        with self.assertLogs(level="WARNING"):
            given = bridge.first()
        self.assertEqual((given["poem"], given["apps"]), ("# HOWL\n", []))

    def test_the_page_says_when_it_can_be_seen(self):
        seen = []
        self.assertTrue(self.bridge(None, arrived=lambda: seen.append(1)).here())
        self.assertEqual(seen, [1])


class Event:
    """Stands in for the window library's events: handlers are added with += and run by `happen`."""

    def __init__(self):
        self.handlers = []

    def __iadd__(self, handler):
        self.handlers.append(handler)
        return self

    def happen(self):
        for handler in self.handlers:
            handler()


class Start(Folder):
    """Starting the program with the window library and the pages' own windows replaced."""

    def start(self, arguments, **firsts):
        # Which apps are there is made up too: a test must not depend on what the person running it has installed.
        firsts.setdefault("found", lambda where=None: ALL)
        window = Mock(evaluate_js=Mock(return_value=600))
        window.events.loaded, window.events.closed = Event(), Event()
        webview = Mock(screens=[SCREEN], settings={}, create_window=Mock(return_value=window))
        self.wake = Mock()
        self.webview = webview
        # The watch is left out: it would look at whatever is connected, and nothing real is read in a test.
        self.enterContext(patch.object(service.Service, "watch"))
        # What Tab reaches is asked of the system's web engine, and there is none here.
        self.enterContext(patch.object(panel_keys, "watch"))
        with patch.dict(sys.modules, webview=webview), patch.multiple(first, **firsts), \
                patch.object(panel_wake, "open_window", self.wake), patch.object(panel_gallery, "added", lambda: self.folder / "none"):
            written = list(logging.root.handlers)
            app.create(list(arguments))
        # Started on real records, the program writes its log into the test's folder and keeps the file open.
        # It is closed again when the test ends: Windows cannot clear a folder that holds an open file.
        for handler in [handler for handler in logging.root.handlers if handler not in written]:
            self.addCleanup(handler.close)
            self.addCleanup(logging.root.removeHandler, handler)
        return window

    def opened(self, *arguments):
        over = []
        window = self.start(arguments, open_window=lambda bridge, screen, then: over.append((bridge, then)))
        return window, over

    def test_the_first_run_takes_the_place_of_the_wake_screen(self):
        window, over = self.opened(f"--data={self.folder}")
        self.assertEqual(len(over), 1)
        self.wake.assert_not_called()
        self.assertFalse((self.folder / panel_wake.LAST).exists(), "no piece has had its turn")

    def test_from_the_second_start_on_the_wake_screen_is_back(self):
        first.mark(self.folder)
        window, over = self.opened(f"--data={self.folder}")
        self.assertEqual(over, [])
        self.wake.assert_called_once()

    def test_the_panel_waits_for_the_first_run_and_loads_its_page_again_to_show_what_was_connected(self):
        window, over = self.opened(f"--data={self.folder}")
        make, then = over[0]
        bridge = make(lambda: None, lambda: None)
        with patch.dict(sys.modules, webview=self.webview):
            window.events.loaded.happen()
            window.show.assert_not_called()
            bridge.connect("claude", True)
            then()
            window.show.assert_not_called()
            self.assertIn("location.reload()", [call.args[0] for call in window.evaluate_js.call_args_list])
            window.events.loaded.happen()
        window.show.assert_called_once()

    def test_a_first_run_that_ends_before_the_panels_page_has_loaded_does_not_load_it_twice(self):
        window, over = self.opened(f"--data={self.folder}")
        with patch.dict(sys.modules, webview=self.webview):
            over[0][1]()
            self.assertNotIn("location.reload()", [call.args[0] for call in window.evaluate_js.call_args_list])
            window.show.assert_not_called()
            window.events.loaded.happen()
        window.show.assert_called_once()

    def failing_reload(self, window):
        window.evaluate_js.side_effect = lambda script: (_ for _ in ()).throw(RuntimeError("gone")) if "reload" in script else 600

    def test_a_page_that_cannot_be_asked_to_load_again_is_loaded_by_its_address(self):
        window, over = self.opened(f"--data={self.folder}")
        with patch.dict(sys.modules, webview=self.webview):
            window.events.loaded.happen()
            self.failing_reload(window)
            with self.assertLogs(level="WARNING"):
                over[0][1]()
            window.load_url.assert_called_once()
            window.show.assert_not_called()
            window.events.loaded.happen()
        window.show.assert_called_once()

    def test_a_page_that_cannot_be_loaded_again_at_all_is_shown_as_it_is(self):
        window, over = self.opened(f"--data={self.folder}")
        with patch.dict(sys.modules, webview=self.webview):
            window.events.loaded.happen()
            self.failing_reload(window)
            window.load_url.side_effect = RuntimeError("gone")
            with self.assertLogs(level="WARNING"):
                over[0][1]()
        window.show.assert_called_once()

    def test_with_made_up_data_the_panel_follows_at_once(self):
        window, over = self.opened("--mock", "--first")
        with patch.dict(sys.modules, webview=self.webview):
            window.events.loaded.happen()
            window.show.assert_not_called()
            over[0][1]()
        window.show.assert_called_once()
        self.assertNotIn("location.reload()", [call.args[0] for call in window.evaluate_js.call_args_list])

    def test_whatever_goes_wrong_with_the_first_run_the_panel_is_shown(self):
        for part in ("open_window", "poem"):
            with self.subTest(part=part), self.assertLogs(level="WARNING"):
                window = self.start(["--mock", "--first", "--no-wake"], **{"open_window": Mock(), part: Mock(side_effect=OSError("gone"))})
                with patch.dict(sys.modules, webview=self.webview):
                    window.events.loaded.happen()
                window.show.assert_called_once()


class Window(unittest.TestCase):
    def test_the_page_fits_the_screen_and_is_never_larger_than_it_needs(self):
        self.assertEqual(first.size(Mock(width=2560, height=1440)), (first.WIDEST, first.TALLEST))
        width, height = first.size(Mock(width=1100, height=700))
        self.assertLessEqual(width, 1100 * first.SHARE)
        self.assertLessEqual(height, 700 * first.SHARE)

    def test_a_page_that_never_appears_is_given_up_and_one_that_did_is_not(self):
        asked = {}

        def guest(page, bridge, size, screen, over, patience, stuck, focus):
            asked.update(bridge=bridge(lambda: None), stuck=stuck, page=page)

        with patch.object(first.panel_guest, "open_window", guest):
            first.open_window(lambda arrived, end: first.FirstBridge(None, "", lambda: ALL, arrived, end), SCREEN, lambda: None)
        self.assertTrue(asked["page"].is_file())
        self.assertTrue(asked["stuck"]())
        asked["bridge"].here()
        self.assertFalse(asked["stuck"]())


class GrokBuild(unittest.TestCase):
    def test_old_grok_choice_and_history_do_not_enable_build(self):
        import panel_prefs
        old = {"visible": ["Grok"], "usage_allowed": ["Grok"], "more_tones": ["drum", "water"]}
        apps = {app["id"]: app for app in first.offered(old, ALL)}
        self.assertTrue(apps["grok"]["connected"])
        self.assertFalse(apps["build"]["connected"])
        self.assertEqual(apps["build"]["within"], "grok")
        self.assertEqual(next(x for x in service.listed() if x["id"] == "grok")["label"], "Grok Bot")
        saved = panel_prefs.merged(old, {"hidden": {"build": False}})
        self.assertEqual(saved["visible"], ["Grok", "Grok Build"])
        self.assertEqual(saved["usage_allowed"], ["Grok"])
        self.assertEqual(saved["more_tones"][:2], ["drum", "water"])
        self.assertEqual(panel_prefs.merged(saved, {"hidden": {"grok": True}})["visible"], ["Grok Build"])


if __name__ == "__main__":
    unittest.main()
