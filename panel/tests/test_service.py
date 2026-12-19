"""The panel's link to the real records, checked on made-up records in a throwaway folder."""
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service
from feeds import Note


class Folder(unittest.TestCase):
    """A test with a data folder of its own. `visible` names the connected apps, as the old panel saved them."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def service(self, **prefs):
        if prefs:
            (self.folder / "settings.json").write_text(json.dumps(prefs), "utf8")
        return service.Service(self.folder, figures=list, roster=list)

    def store(self, subject):
        store = subject.store()
        self.addCleanup(store.c.close)
        return store

    def note(self, app, key, at, unread=True, title="title", body="body"):
        store = service.feeds.Store(self.folder / "inbox.sqlite")
        with store.c:
            store.c.execute("insert into notes values(?,?,?,?,?,?,?)", (app, key, "target", title, body, at, int(unread)))
        store.c.close()


class Settings(Folder):
    def test_nothing_is_connected_until_the_user_chooses_an_app(self):
        hidden = self.service().snapshot()["settings"]["hidden"]
        self.assertEqual(hidden, {name: True for name in service.IDS})

    def test_the_first_run_takes_over_what_the_old_panel_saved(self):
        settings = self.service(visible=["Claude Code", "Kimi"], language="de", volume=30, sound=False,
                                tones=["off", "water", "glass", "drum", "glass"], sync_reads=False).snapshot()["settings"]
        self.assertEqual([name for name, off in settings["hidden"].items() if not off], ["claude", "kimi"])
        self.assertEqual((settings["language"], settings["volume"], settings["sound"], settings["sync"]), ("de", 30, False, False))
        self.assertEqual(settings["tones"]["gpt"], "off")
        self.assertEqual(settings["tones"]["hermes"], "flute", "an app the old list did not reach keeps its default")
        self.assertEqual(settings["motion"], "calm")

    def test_the_old_panels_settings_are_left_as_they_were(self):
        before = json.dumps({"visible": ["Kimi"], "volume": 30})
        (self.folder / "settings.json").write_text(before, "utf8")
        service.Service(self.folder, figures=list).save({"volume": 80})
        self.assertEqual((self.folder / "settings.json").read_text("utf8"), before)

    def test_saved_settings_come_back_on_the_next_run(self):
        self.service().save({"language": "zh-CN", "motion": "rich", "sync": False, "sound": False, "volume": 80,
                             "tones": {"claude": "wood"}, "hidden": {"claude": False, "gpt": True}})
        settings = service.Service(self.folder, figures=list).snapshot()["settings"]
        self.assertEqual((settings["language"], settings["motion"], settings["sync"], settings["sound"], settings["volume"]),
                         ("zh-CN", "rich", False, False, 80))
        self.assertEqual(settings["tones"]["claude"], "wood")
        self.assertEqual([name for name, off in settings["hidden"].items() if not off], ["claude"])

    def test_values_that_make_no_sense_are_not_saved(self):
        subject = self.service(visible=["Kimi"], volume=30, language="de")
        subject.save({"language": "klingon", "motion": 3, "sync": "yes", "sound": None, "volume": 900,
                      "tones": {"claude": "siren", "nobody": "wood", "kimi": "drum"}, "hidden": {"kimi": "no", "nobody": False}})
        settings = subject.snapshot()["settings"]
        self.assertEqual((settings["language"], settings["motion"], settings["sync"], settings["sound"], settings["volume"]),
                         ("de", "calm", True, True, 30))
        self.assertEqual((settings["tones"]["claude"], settings["tones"]["kimi"]), ("strings", "drum"))
        self.assertEqual(settings["hidden"]["kimi"], False)
        self.assertNotIn("nobody", settings["hidden"])

    def test_what_is_not_a_set_of_settings_is_refused(self):
        for value in (None, "volume=3", [1, 2]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.service().save(value)


class Replies(Folder):
    def test_only_connected_apps_are_shown_newest_first(self):
        now = time.time()
        self.note(2, "c:old", now - 50)
        self.note(2, "c:new", now - 5, unread=False, title="newest", body="said this")
        self.note(0, "g:one", now - 1)
        replies = self.service(visible=["Claude Code"]).snapshot()["replies"]
        self.assertEqual([reply["id"] for reply in replies], ["c:new", "c:old"])
        self.assertEqual(replies[0], {"id": "c:new", "app": "claude", "title": "newest", "body": "said this", "full": "said this",
                                      "steps": [], "at": now - 5, "unread": False, "agent": None, "bot": None, "question": False})

    def test_a_question_waiting_for_the_user_is_marked_as_one(self):
        self.note(0, "q:turn", time.time())
        self.assertEqual([reply["question"] for reply in self.service(visible=["GPT"]).snapshot()["replies"]], [True])

    def test_the_page_is_told_which_sounds_this_program_can_play(self):
        self.assertEqual(self.service().snapshot()["tones"], list(service.alerts.TONE_NAMES))

    def test_a_read_reply_stays_read(self):
        self.note(2, "c:one", time.time())
        subject = self.service(visible=["Claude Code"])
        subject.read("c:one")
        self.assertEqual([reply["unread"] for reply in subject.snapshot()["replies"]], [False])

    def test_a_key_that_is_not_text_is_refused(self):
        for key in (None, 7, "", "x" * 600, ["c:one"]):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.service().read(key)


class Scan(Folder):
    def readers(self, called):
        def reader(app):
            def read(since):
                called.append(app)
                yield Note(app, f"k{app}", "target", "title", "body", time.time())
            return read
        return tuple(reader(app) for app in range(len(service.IDS)))

    def test_an_app_that_is_not_connected_is_never_read(self):
        called = []
        subject = self.service(visible=["Kimi", "Hermes"], sync_reads=False)
        changed = subject.scan(self.store(subject), self.readers(called), None, None)
        self.assertTrue(changed)
        self.assertEqual(called, [4, 5])
        self.assertEqual({reply["app"] for reply in subject.snapshot()["replies"]}, {"kimi", "hermes"})

    def test_a_reader_that_fails_does_not_stop_the_others(self):
        def broken(since):
            raise OSError("locked")
        called = []
        readers = list(self.readers(called))
        readers[4] = broken
        subject = self.service(visible=["Kimi", "Hermes"], sync_reads=False)
        with self.assertLogs(level="WARNING"):
            self.assertTrue(subject.scan(self.store(subject), tuple(readers), None, None))
        self.assertEqual(called, [5])

    def test_nothing_new_means_nothing_changed(self):
        subject = self.service(visible=["Kimi"], sync_reads=False)
        store = self.store(subject)
        readers = self.readers([])
        self.assertTrue(subject.scan(store, readers, None, None))
        self.assertFalse(subject.scan(store, readers, None, None))


class Recorder:
    """Stands in for the read-state and question checks, and says whether it was asked."""

    def __init__(self, fails=False):
        self.asked = []
        self.fails = fails

    def sync(self, store, app):
        self.asked.append(app)
        if self.fails:
            raise RuntimeError("unexpected")
        return False

    def poll(self, store, auto_read):
        self.asked.append("questions")
        return False


class Boundaries(Scan):
    def test_with_no_saved_choice_nothing_at_all_is_read(self):
        called, receipts, questions, figures = [], Recorder(), Recorder(), []
        subject = service.Service(self.folder, figures=lambda: figures.append(1) or [], roster=lambda: figures.append(2) or [])
        subject.scan(self.store(subject), self.readers(called), receipts, questions)
        self.assertEqual((called, receipts.asked, questions.asked, figures), ([], [], [], []))
        self.assertEqual(subject.snapshot()["replies"], [])

    def test_the_checks_beside_the_readers_also_leave_unconnected_apps_alone(self):
        (self.folder / "settings.json").write_text(json.dumps({"visible": ["Kimi"]}), "utf8")
        called, receipts, questions, figures = [], Recorder(), Recorder(), []
        subject = service.Service(self.folder, figures=lambda: figures.append(1) or [])
        subject.scan(self.store(subject), self.readers(called), receipts, questions)
        self.assertEqual((called, receipts.asked, questions.asked, figures), ([4], [4], [], []))

    def test_a_check_that_fails_does_not_lose_the_reply_that_was_found(self):
        subject = self.service(visible=["Kimi"])
        with self.assertLogs(level="WARNING"):
            self.assertTrue(subject.scan(self.store(subject), self.readers([]), Recorder(fails=True), None))
        self.assertEqual(len(subject.snapshot()["replies"]), 1)

    def test_an_app_connected_again_does_not_flood_in_what_it_said_meanwhile(self):
        said = []

        def kimi(since):
            yield from said

        readers = list(self.readers([]))
        readers[4] = kimi
        subject = self.service(visible=["Kimi", "Hermes"], sync_reads=False)
        store = self.store(subject)
        subject.scan(store, tuple(readers), None, None)
        subject.save({"hidden": {"kimi": True}})
        subject.scan(store, tuple(readers), None, None)
        said.append(Note(4, "k:meanwhile", "target", "title", "body", time.time() - 5))
        subject.save({"hidden": {"kimi": False}})
        subject.scan(store, tuple(readers), None, None)
        self.assertEqual([(reply["id"], reply["unread"]) for reply in subject.snapshot()["replies"] if reply["app"] == "kimi"],
                         [("k:meanwhile", False)])


class Watch(Folder):
    def test_a_look_that_fails_is_written_down_and_the_watch_goes_on(self):
        subject = self.service(visible=[])
        pushes = []

        def push(snapshot):
            pushes.append(snapshot)
            if len(pushes) == 1:
                raise RuntimeError("the page is not there yet")
            subject.stopped.set()

        with self.assertLogs(level="WARNING") as logs:
            subject.watch(push, pause=0)
        self.assertEqual(len(pushes), 2, "the snapshot that could not be handed over is handed over again")
        self.assertEqual(len(logs.output), 1)


class Bots(Folder):
    ROSTER = [{"id": "bot-a", "avatarShape": "cloud", "avatarColor": "violet", "name": "A", "lastMessageId": "m"},
              {"id": "bot-b", "avatarShape": 7, "avatarColor": None, "lastMessageId": "m"}]

    def grok(self, roster, visible=("Grok",)):
        (self.folder / "settings.json").write_text(json.dumps({"visible": list(visible)}), "utf8")
        return service.Service(self.folder, figures=list, roster=roster)

    def test_a_reply_from_a_bot_carries_the_look_grok_gave_it_under_the_pages_names(self):
        now = time.time()
        self.note(6, "x:bot-a:m1", now, title="A")
        self.note(6, "x:bot-b:m2", now - 1)
        self.note(6, "x:bot-c:m3", now - 2)
        for key, target in (("x:bot-a:m1", "bot-a"), ("x:bot-b:m2", "bot-b"), ("x:bot-c:m3", "bot-c")):
            store = service.feeds.Store(self.folder / "inbox.sqlite")
            with store.c:
                store.c.execute("update notes set target=? where k=?", (target, key))
            store.c.close()
        replies = self.grok(lambda: self.ROSTER).snapshot()["replies"]
        self.assertEqual([reply["bot"] for reply in replies],
                         [{"id": "bot-a", "shape": "cloud", "color": "violet"}, {"id": "bot-b"}, {"id": "bot-c"}])
        self.assertEqual({reply["app"] for reply in replies}, {"grok"})

    def test_a_bot_list_that_cannot_be_read_still_leaves_every_reply_its_bot(self):
        def broken():
            raise ValueError("unknown format")
        self.note(6, "x:bot-a:m1", time.time())
        with self.assertLogs(level="WARNING"):
            replies = self.grok(broken).snapshot()["replies"]
        self.assertEqual([reply["bot"] for reply in replies], [{"id": "target"}])

    def test_the_bot_list_is_not_read_while_grok_is_not_connected(self):
        asked = []
        self.grok(lambda: asked.append(1) or [], visible=("Kimi",)).snapshot()
        self.assertEqual(asked, [])

    def test_only_replies_of_grok_carry_a_bot(self):
        self.note(4, "k:one", time.time())
        replies = self.grok(lambda: self.ROSTER, visible=("Kimi",)).snapshot()["replies"]
        self.assertEqual([reply["bot"] for reply in replies], [None])


class Usage(unittest.TestCase):
    def test_claudes_windows_take_the_shape_the_page_draws(self):
        windows = [service.usage.Window("five_hour", 62.0, 1000.0, 5000.0), service.usage.Window("seven_day", 38.0, 900.0)]
        self.assertEqual(service.usage_entry(windows), {
            "windows": [{"kind": "five_hour", "used": 62.0, "span": 18000, "resetsAt": 5000.0},
                        {"kind": "seven_day", "used": 38.0, "span": 604800, "resetsAt": None}],
            "week": None, "onRequest": False, "updatedAt": 1000.0})

    def test_no_windows_means_no_entry(self):
        self.assertIsNone(service.usage_entry([]))


class Links(unittest.TestCase):
    def test_a_reply_opens_its_conversation_only_through_a_well_formed_address(self):
        uuid = "01234567-89ab-cdef-0123-456789abcdef"
        self.assertEqual(service.address(Note(0, "g:x", uuid, "", "", 0)), "codex://threads/" + uuid)
        self.assertEqual(service.address(Note(2, "c:x", "local_" + uuid, "", "", 0)), "claude://claude.ai/epitaxy/local_" + uuid)
        self.assertEqual(service.address(Note(5, "h:x", "session_1", "", "", 0)), "hermes://open/session_1")
        self.assertIsNone(service.address(Note(0, "g:x", "../../etc", "", "", 0)))
        self.assertIsNone(service.address(Note(2, "c:x", uuid, "", "", 0)))
        self.assertIsNone(service.address(Note(1, "a:x", uuid, "", "", 0)))
        self.assertEqual(service.address(Note(6, "x:b:m", "bot_1-a", "", "", 0)), "grokbot://app/v1/agent?id=bot_1-a")
        self.assertIsNone(service.address(Note(6, "x:b:m", "bot 1&x=y", "", "", 0)))


if __name__ == "__main__":
    unittest.main()
