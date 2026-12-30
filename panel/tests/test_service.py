"""The panel's link to the real records, checked on made-up records in a throwaway folder."""
from contextlib import ExitStack, closing, contextmanager
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import panel_first
import service
from at_work import nobody_at_work
from feeds import Note
from panel_asking import THREAD


class Quiet:
    """Stands in for the sound player in every test here: what would have sounded is kept, and nothing is played."""

    rung = []

    def __init__(self, report):
        self.report = report
        self.prepared = set()

    def prepare(self, tones):
        self.prepared |= set(tones)

    def play(self, tone, volume, preview=False):
        Quiet.rung.append((tone, volume))

    def cancel(self):
        pass


def setUpModule():
    # A test must not make a sound. Each one started a real player, and on a machine whose audio service
    # is stuck those players never end: a hundred and eighty of them once brought a whole computer to a crawl.
    silence = unittest.mock.patch.object(service.alerts, "Player", Quiet)
    silence.start()
    unittest.addModuleCleanup(silence.stop)


@contextmanager
def no_history(path):
    """For as long as this lasts, what lies at `path` is no history and cannot be opened as one. Afterwards what was there is back."""
    held = path.read_bytes() if path.exists() else None
    path.write_bytes(b"This is no history. " * 100)
    try:
        yield
    finally:
        path.unlink(missing_ok=True)
        if held is not None:
            path.write_bytes(held)


def answered():
    """Wait for every question that is still out. Its answer is kept in the test's folder, which must not be cleared meanwhile."""
    for thread in threading.enumerate():
        if thread.name == THREAD:
            thread.join(5)


class Folder(unittest.TestCase):
    """A test with a data folder of its own. `visible` names the connected apps, as the old panel saved them."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.addCleanup(answered)
        nobody_at_work(self)

    def service(self, **prefs):
        if prefs:
            (self.folder / "settings.json").write_text(json.dumps(prefs), "utf8")
        return service.Service(self.folder, figures={}, roster=list, asking={})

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
        settings = self.service(visible=["Claude Code", "Kimi", "Hermes"], language="de", volume=30, sound=False,
                                tones=["off", "water", "glass", "drum", "glass"], sync_reads=False).snapshot()["settings"]
        self.assertEqual([name for name, off in settings["hidden"].items() if not off], ["claude", "hermes"])
        self.assertEqual((settings["language"], settings["volume"], settings["sound"], settings["sync"]), ("de", 30, False, False))
        self.assertEqual(settings["tones"]["gpt"], "off")
        self.assertEqual(settings["tones"]["grok"], "glass")
        self.assertEqual(settings["motion"], "calm")

    def test_the_old_panels_settings_are_left_as_they_were(self):
        before = json.dumps({"visible": ["Kimi"], "volume": 30})
        (self.folder / "settings.json").write_text(before, "utf8")
        service.Service(self.folder, figures={}, asking={}).save({"volume": 80})
        self.assertEqual((self.folder / "settings.json").read_text("utf8"), before)

    def test_saved_settings_come_back_on_the_next_run(self):
        self.service().save({"language": "zh-CN", "motion": "rich", "sync": False, "sound": False, "volume": 80,
                             "tones": {"claude": "wood"}, "hidden": {"claude": False, "gpt": True}})
        settings = service.Service(self.folder, figures={}, asking={}).snapshot()["settings"]
        self.assertEqual((settings["language"], settings["motion"], settings["sync"], settings["sound"], settings["volume"]),
                         ("zh-CN", "rich", False, False, 80))
        self.assertEqual(settings["tones"]["claude"], "wood")
        self.assertEqual([name for name, off in settings["hidden"].items() if not off], ["claude"])

    def test_the_wake_screen_is_on_until_it_is_switched_off(self):
        subject = self.service()
        self.assertIs(subject.snapshot()["settings"]["wake"], True)
        subject.save({"wake": False})
        subject.save({"wake": "yes"})
        self.assertIs(service.Service(self.folder, figures={}, asking={}).prefs()["wake"], False)

    def test_the_figure_on_top_stands_there_until_it_is_sent_away(self):
        # Settings saved before the figure could be sent away say nothing of it: there it stands, as it always did.
        (self.folder / "panel.json").write_text('{"visible": ["Claude Code"], "wake": false, "volume": 30}', "utf8")
        subject = self.service()
        self.assertIs(subject.snapshot()["settings"]["perch"], True)
        subject.save({"perch": False})
        subject.save({"perch": "no"})
        kept = service.Service(self.folder, figures={}, asking={})
        self.assertIs(kept.snapshot()["settings"]["perch"], False)
        self.assertEqual([kept.prefs()[name] for name in ("visible", "wake", "volume")], [["Claude Code"], False, 30])

    def test_what_was_read_is_shown_until_the_user_hides_it(self):
        # Settings saved before it could be hidden say nothing of it: everything is shown, as it always was.
        (self.folder / "panel.json").write_text('{"visible": ["Claude Code"], "sync_reads": false, "volume": 30}', "utf8")
        subject = self.service()
        self.assertIs(subject.snapshot()["settings"]["hideRead"], False)
        subject.save({"hideRead": True})
        subject.save({"hideRead": "no"})
        kept = service.Service(self.folder, figures={}, asking={})
        self.assertIs(kept.snapshot()["settings"]["hideRead"], True)
        self.assertEqual([kept.prefs()[name] for name in ("visible", "sync_reads", "volume")], [["Claude Code"], False, 30])

    def test_questions_without_an_answer_stay_until_the_user_decides_otherwise(self):
        subject = self.service(visible=["GPT"])
        self.assertIs(subject.snapshot()["settings"]["keepAsked"], True)
        subject.save({"keepAsked": False})
        subject.save({"keepAsked": 1})
        self.assertIs(service.Service(self.folder, figures={}, asking={}).snapshot()["settings"]["keepAsked"], False)

    def test_a_tone_taken_back_on_the_page_goes_back_to_the_apps_own(self):
        # "Reset sounds" on the page drops every choice: the page then shows each app's own sound, and so must the next run.
        subject = self.service()
        subject.save({"tones": {"claude": "wood", "gpt": "off", "hermes": "drum"}})
        subject.save({"tones": {"claude": None, "gpt": None}})
        saved = service.Service(self.folder, figures={}, asking={}).snapshot()
        self.assertEqual({name: saved["settings"]["tones"][name] for name in ("claude", "gpt", "hermes")},
                         {"claude": saved["defaults"]["tones"]["claude"], "gpt": saved["defaults"]["tones"]["gpt"], "hermes": "drum"})
        subject.save({"tones": {name: None for name in service.IDS}})
        self.assertEqual(subject.snapshot()["settings"]["tones"], subject.snapshot()["defaults"]["tones"])

    def test_settings_saved_without_tones_leave_the_tones_alone(self):
        subject = self.service()
        subject.save({"tones": {"claude": "wood"}})
        subject.save({"volume": 80})
        subject.save({"volume": 70, "tones": "none"})
        self.assertEqual(subject.snapshot()["settings"]["tones"]["claude"], "wood")

    def test_a_tone_that_makes_no_sense_leaves_the_saved_one(self):
        subject = self.service()
        subject.save({"tones": {"claude": "wood"}})
        subject.save({"tones": {"claude": "siren"}})
        self.assertEqual(subject.snapshot()["settings"]["tones"]["claude"], "wood")

    def test_the_panel_is_solid_until_the_user_lets_something_through(self):
        subject = self.service(volume=30)
        self.assertEqual(subject.snapshot()["settings"]["clear"], 0)
        subject.save({"clear": 8})
        for nonsense in (11, -1, 5.5, True, "10", None):
            subject.save({"clear": nonsense})
        self.assertEqual((subject.snapshot()["settings"]["clear"], self.service().snapshot()["settings"]["clear"]), (8, 8))
        for held in (90, "much", True):
            with self.subTest(held=held):
                (self.folder / "panel.json").write_text(json.dumps({"clear": held}), "utf8")
                self.assertEqual(self.service().snapshot()["settings"]["clear"], 0)

    def test_values_that_make_no_sense_are_not_saved(self):
        subject = self.service(visible=["Hermes"], volume=30, language="de")
        subject.save({"language": "klingon", "motion": 3, "sync": "yes", "sound": None, "volume": 900,
                      "tones": {"claude": "siren", "nobody": "wood", "hermes": "drum"}, "hidden": {"hermes": "no", "nobody": False}})
        settings = subject.snapshot()["settings"]
        self.assertEqual((settings["language"], settings["motion"], settings["sync"], settings["sound"], settings["volume"]),
                         ("de", "calm", True, True, 30))
        self.assertEqual((settings["tones"]["claude"], settings["tones"]["hermes"]), ("hammer", "drum"))
        self.assertEqual(settings["hidden"]["hermes"], False)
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
        self.assertEqual(replies[0], {"id": "c:new", "app": "claude", "thread": "target", "title": "newest", "body": "said this", "full": "said this",
                                      "at": now - 5, "unread": False, "agent": None, "bot": None, "question": False})

    def test_a_reply_that_names_no_conversation_belongs_to_none(self):
        self.assertIsNone(service.reply(Note(2, "c:alone", "", "title", "body", 1.0, 0))["thread"])
        self.assertEqual(service.reply(Note(2, "c:in", "local_1", "title", "body", 1.0, 0))["thread"], "local_1")

    def test_a_question_waiting_for_the_user_is_marked_as_one(self):
        self.note(0, "q:turn", time.time())
        self.assertEqual([reply["question"] for reply in self.service(visible=["GPT"]).snapshot()["replies"]], [True])

    def test_the_page_is_told_which_sounds_this_program_can_play(self):
        self.assertEqual(self.service().snapshot()["tones"], list(service.alerts.TONE_NAMES))

    def unread_shown(self, subject):
        return [reply["id"] for reply in subject.snapshot()["replies"] if reply["unread"]]

    def test_an_unread_reply_is_handed_over_however_many_newer_ones_there_are(self):
        # The page counts the unread replies it is handed, and opens only those: one left out is neither counted nor found.
        now = time.time()
        for count in (50, 51, 105):
            with self.subTest(replies=count):
                self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
                for at in range(count):
                    self.note(2, f"c:{at}", now - at, unread=at == count - 1, title=f"conversation {at}")
                subject = self.service(visible=["Claude Code"])
                self.assertEqual(self.unread_shown(subject), [f"c:{count - 1}"])
                self.assertEqual(len(subject.snapshot()["replies"]), min(count, service.NEWEST) + (count > service.NEWEST))

    def test_every_unread_reply_is_counted_when_there_are_more_than_the_newest_handed_over(self):
        now = time.time()
        for at in range(105):
            self.note(2, f"c:{at}", now - at, title=f"conversation {at}")
        subject = self.service(visible=["Claude Code"])
        self.assertEqual(len(self.unread_shown(subject)), 105)
        self.assertEqual(len({reply["id"] for reply in subject.snapshot()["replies"]}), 105, "each once")

    def test_an_old_unread_reply_that_is_read_is_no_longer_handed_over_and_nothing_is_left_to_count(self):
        now = time.time()
        for at in range(51):
            self.note(2, f"c:{at}", now - at, unread=at == 50, title=f"conversation {at}")
        self.note(0, "g:other", now - 400, title="another app")
        subject = self.service(visible=["Claude Code", "GPT"])
        self.assertEqual(sorted(self.unread_shown(subject)), ["c:50", "g:other"])
        subject.read("c:50")
        self.assertEqual(self.unread_shown(subject), ["g:other"])
        self.assertEqual(len([reply for reply in subject.snapshot()["replies"] if reply["app"] == "claude"]), service.NEWEST)

    def test_a_read_reply_stays_read(self):
        self.note(2, "c:one", time.time())
        subject = self.service(visible=["Claude Code"])
        subject.read("c:one")
        self.assertEqual([reply["unread"] for reply in subject.snapshot()["replies"]], [False])

    def test_a_key_that_is_not_text_is_refused(self):
        for key in (None, 7, "", "x" * 600, ["c:one"]):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.service().read(key)


class Range(Folder):
    """How far back the conversations of a chosen app go."""

    def filled(self, **prefs):
        """An app with 60 read replies of today in one conversation, and one older conversation for each of some days back."""
        now = time.time()
        store = service.feeds.Store(self.folder / "inbox.sqlite")
        row = "insert into notes values(2,?,?,'title','body',?,0)"
        with store.c:
            store.c.executemany(row, [(f"today:{at}", "today", now - 60 - at) for at in range(60)])
            for days in (2, 6, 20, 100):
                store.c.executemany(row, [(f"{days}:{at}", f"talk {days}", now - days * 86400 - at) for at in range(5)])
        store.c.close()
        return self.service(visible=["Claude Code"], **prefs)

    def older(self, subject):
        return [reply["id"] for reply in subject.snapshot()["replies"] if not reply["id"].startswith("today")]

    def test_every_conversation_of_the_range_is_handed_over_with_its_last_few_replies(self):
        subject = self.filled()
        lasts = {days: [f"{days}:{at}" for at in range(service.SAID)] for days in (2, 6, 20, 100)}
        self.assertEqual(subject.snapshot()["settings"]["recent"], "7d", "until the user picks another")
        self.assertEqual(self.older(subject), lasts[2] + lasts[6])
        for recent, shown in (("1d", []), ("3d", [2]), ("30d", [2, 6, 20]), ("all", [2, 6, 20, 100]), ("7d", [2, 6])):
            with self.subTest(recent=recent):
                subject.save({"recent": recent})
                self.assertEqual(self.older(subject), [key for days in shown for key in lasts[days]])

    def test_a_conversation_that_crosses_the_edge_of_the_range_keeps_its_last_few_replies(self):
        subject = self.filled()
        store = self.store(subject)
        with store.c:
            store.c.executemany("insert into notes values(2,?,'crossing','title','body',?,0)",
                                [(f"x:{days}", time.time() - days * 86400) for days in (6.5, 8, 9, 10)])
        self.assertEqual([key for key in self.older(subject) if key.startswith("x")], ["x:6.5", "x:8", "x:9"])

    def test_replies_that_name_no_conversation_are_each_one_of_their_own(self):
        now = time.time()
        store = service.feeds.Store(self.folder / "inbox.sqlite")
        with store.c:
            store.c.executemany("insert into notes values(2,?,?,'title','body',?,0)",
                                [(f"t:{at}", "today", now - at) for at in range(50)] + [(f"n:{at}", "", now - 90000 - at) for at in range(5)])
        store.c.close()
        self.assertEqual(self.older(self.service(visible=["Claude Code"]))[50:], [f"n:{at}" for at in range(5)])

    def test_the_choice_is_kept_and_one_that_makes_no_sense_is_left_out(self):
        subject = self.service(visible=["Claude Code"])
        subject.save({"recent": "30d"})
        for wrong in ("2d", 7, None, ["1d"]):
            subject.save({"recent": wrong})
        self.assertEqual(self.service().snapshot()["settings"]["recent"], "30d")
        (self.folder / "panel.json").write_text(json.dumps({"recent": ["1d"]}), "utf8")
        self.assertEqual(self.service().snapshot()["settings"]["recent"], "7d")

    def held(self, recent):
        """What is left of an app's old read replies after the panel looked and a new reply came in."""
        now = time.time()
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for at in range(100):
            self.note(2, f"new:{at}", now - 200 - at, unread=False)
        for days in (20, 40):
            self.note(2, f"old:{days}", now - days * 86400, unread=False)
        subject = self.service(visible=["Claude Code"])
        subject.save({"recent": recent})
        store = self.store(subject)
        fresh = Note(2, "fresh", "talk", "title", "body", now, 1)
        readers = {app: lambda since: [] for app in range(len(service.IDS))} | {2: lambda since: [fresh]}
        subject.scan(store, readers, None, None)
        return [note.key for note in store.items(2) if note.key.startswith("old")]

    def test_a_read_reply_is_held_for_a_month_and_for_good_when_all_are_wanted(self):
        self.assertEqual(self.held("1d"), ["old:20"])
        self.assertEqual(self.held("all"), ["old:20", "old:40"])


class Reading(Folder):
    """An older reply is opened and read, and a new one arrives while it is still open on the page."""

    def opened(self, count):
        """A service with `count` replies of one conversation of which only the oldest is unread, and that one opened on the page."""
        now = time.time()
        for at in range(count):
            self.note(2, f"c:{at}", now - 10 * at - 200, unread=at == count - 1, title="one conversation")
        subject = self.service(visible=["Claude Code"])
        oldest = f"c:{count - 1}"
        self.assertIn(oldest, [reply["id"] for reply in subject.snapshot()["replies"]])
        # As the page does it: it says which reply is open, and that it was read.
        subject.reading(oldest)
        subject.read(oldest)
        return subject, oldest

    def backlog(self):
        """Two conversations of one app: A with 50 old unread replies, B with 110 newer read ones. A's newest is opened.

        Opening it reads all 50, and the 49 others are told to the service after the open one.
        """
        now = time.time()
        for at in range(110):
            self.note(2, f"b:{at}", now - 200 - at, unread=False, title="B")
        for at in range(50):
            store = service.feeds.Store(self.folder / "inbox.sqlite")
            with store.c:
                store.c.execute("insert into notes values(?,?,?,?,?,?,?)", (2, f"a:{at}", "talk A", "A", "body", now - 1000 - at, 1))
            store.c.close()
        subject = self.service(visible=["Claude Code"])
        self.assertEqual(len([reply for reply in subject.snapshot()["replies"] if reply["unread"]]), 50)
        subject.reading("a:0")
        for at in range(50):
            subject.read(f"a:{at}")
        return subject

    def arrive(self, subject, key="c:fresh"):
        """A new reply in another conversation of the same app, taken in as every look takes one in."""
        fresh = Note(2, key, "another conversation", "title", "body", time.time(), 1)
        self.assertIs(self.store(subject).collect(2, lambda since: [fresh], subject.started), True)

    def jumped(self, subject, key):
        """Ask for a reply's conversation as the page does. Answers what the service said, and the replies it went to."""
        went, done = [], service.threading.Event()
        with unittest.mock.patch.object(service, "jump", lambda note: (went.append(note), done.set())):
            answer = subject.open(key)
            if answer:
                self.assertTrue(done.wait(5))
        return answer, [(note.key, note.target, note.app) for note in went]

    def kept(self, subject, key):
        with service.closing(subject.store().c) as connection:
            return connection.execute("select count(*) from notes where k=?", (key,)).fetchone()[0] == 1

    def test_its_conversation_can_still_be_opened_after_a_new_reply_arrived(self):
        # With more than a hundred replies the store drops a read one beyond the newest hundred as the new one comes in.
        # A running panel holds it for a month first; here nothing is held longer, as if that month were over.
        for count, still_kept in ((51, True), (105, False)):
            with self.subTest(replies=count):
                self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
                subject, oldest = self.opened(count)
                self.arrive(subject)
                handed = [reply["id"] for reply in subject.snapshot()["replies"]]
                self.assertEqual((oldest in handed, "c:fresh" in handed), (False, True))
                self.assertIs(self.kept(subject, oldest), still_kept)
                self.assertEqual(self.jumped(subject, oldest), (True, [(oldest, "target", 2)]))
                self.assertEqual([reply["id"] for reply in subject.snapshot()["replies"] if reply["unread"]], ["c:fresh"], "and nothing is unread again")

    def test_the_many_replies_read_with_it_do_not_cost_the_open_one_its_way(self):
        # One press on a reply reads what its conversation said before it: here 49 more, told after the open one.
        subject = self.backlog()
        self.arrive(subject)
        self.assertIs(self.kept(subject, "a:0"), False, "the store has dropped it")
        self.assertEqual(self.jumped(subject, "a:0"), (True, [("a:0", "talk A", 2)]))
        self.assertEqual(self.jumped(subject, "a:0"), (True, [("a:0", "talk A", 2)]), "and again, for as long as it is open")
        self.assertEqual(self.jumped(subject, "a:1"), (False, []), "only the open one: the others read with it are gone")

    def test_shut_it_is_let_go_of(self):
        subject = self.backlog()
        self.arrive(subject)
        subject.reading(None)
        self.assertEqual(self.jumped(subject, "a:0"), (False, []))

    def test_so_it_is_when_another_reply_is_opened_in_its_place(self):
        subject = self.backlog()
        self.arrive(subject)
        subject.reading("b:0")
        self.assertEqual(self.jumped(subject, "a:0"), (False, []))
        self.assertEqual(self.jumped(subject, "b:0"), (True, [("b:0", "target", 2)]))

    def test_and_when_its_app_is_disconnected(self):
        subject = self.backlog()
        self.arrive(subject)
        subject.save({"hidden": {"claude": True}})
        self.assertEqual(self.jumped(subject, "a:0"), (False, []))

    def test_an_app_connected_again_does_not_bring_the_way_back(self):
        # Nothing asks for the conversation while the app is disconnected: it is let go of as the settings change.
        subject = self.backlog()
        self.arrive(subject)
        subject.save({"hidden": {"claude": True}})
        subject.save({"hidden": {"claude": False}})
        self.assertEqual(self.jumped(subject, "a:0"), (False, []))

    def test_nor_does_one_that_another_panel_disconnected_and_connected_again_between_two_looks(self):
        subject = self.backlog()
        self.arrive(subject)
        other = self.service()
        other.save({"hidden": {"claude": True}})
        subject.snapshot()
        other.save({"hidden": {"claude": False}})
        subject.snapshot()
        self.assertEqual(self.jumped(subject, "a:0"), (False, []))

    def test_said_open_once_more_after_the_store_dropped_it_the_reply_keeps_its_way(self):
        subject = self.backlog()
        self.arrive(subject)
        subject.reading("a:0")
        self.assertEqual(self.jumped(subject, "a:0"), (True, [("a:0", "talk A", 2)]))

    def test_a_reply_that_is_neither_open_nor_in_the_store_is_not_opened(self):
        subject = self.service(visible=["Claude Code"])
        self.assertEqual(self.jumped(subject, "c:unknown"), (False, []))
        subject.reading("c:unknown")
        self.assertEqual(self.jumped(subject, "c:unknown"), (False, []))

    def test_a_key_that_is_not_text_is_refused_there_too(self):
        for key in (7, "", "x" * 600, ["c:one"]):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.service().reading(key)


class Ringing(Folder):
    """A new reply rings. Nothing here plays: `Quiet` keeps what would have sounded."""

    def setUp(self):
        super().setUp()
        Quiet.rung.clear()

    def arrives(self, subject, app=3):
        def read(since):
            yield Note(app, f"k{app}", "target", "title", "body", time.time())
        readers = tuple(read if index == app else (lambda since: iter(())) for index in range(len(service.IDS)))
        return subject.scan(self.store(subject), readers, None, None)

    def test_no_test_here_can_reach_the_real_player(self):
        self.assertIs(service.alerts.Player, Quiet)
        self.assertIsInstance(self.service()._player, Quiet)

    def test_the_sounds_of_the_connected_apps_are_prepared_and_none_while_sounds_are_off(self):
        subject = self.service(visible=["GPT", "Hermes"], tones=["drum", "water", "strings", "flute", "pulse"])
        self.arrives(subject)
        self.assertEqual(subject._player.prepared, {"drum", "flute"})
        silent = self.service(visible=["GPT", "Hermes"], sound=False)
        self.arrives(silent)
        self.assertEqual(silent._player.prepared, set())

    def test_a_new_reply_rings_once_in_its_apps_own_tone_at_the_saved_volume(self):
        subject = self.service(visible=["Hermes"], volume=30, sync_reads=False)
        self.assertTrue(self.arrives(subject))
        self.assertEqual(Quiet.rung, [(service.alerts.DEFAULT_TONES[3], 30)])
        self.arrives(subject)
        self.assertEqual(len(Quiet.rung), 1, "the same reply found again does not ring again")

    def test_with_the_sound_switched_off_nothing_rings(self):
        subject = self.service(visible=["Hermes"], sound=False, sync_reads=False)
        self.assertTrue(self.arrives(subject))
        self.assertEqual(Quiet.rung, [])

    def test_a_reply_from_an_app_that_is_not_connected_does_not_ring(self):
        subject = self.service(visible=["Claude Code"], sync_reads=False)
        self.arrives(subject, app=3)
        self.assertEqual(Quiet.rung, [])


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
        subject = self.service(visible=["Claude Code", "Hermes"], sync_reads=False)
        changed = subject.scan(self.store(subject), self.readers(called), None, None)
        self.assertTrue(changed)
        self.assertEqual(called, [2, 3])
        self.assertEqual({reply["app"] for reply in subject.snapshot()["replies"]}, {"claude", "hermes"})

    def test_a_reader_that_fails_does_not_stop_the_others(self):
        def broken(since):
            raise OSError("locked")
        called = []
        readers = list(self.readers(called))
        readers[2] = broken
        subject = self.service(visible=["Claude Code", "Hermes"], sync_reads=False)
        with self.assertLogs(level="WARNING"):
            self.assertTrue(subject.scan(self.store(subject), tuple(readers), None, None))
        self.assertEqual(called, [3])

    def test_nothing_new_means_nothing_changed(self):
        subject = self.service(visible=["Hermes"], sync_reads=False)
        store = self.store(subject)
        readers = self.readers([])
        self.assertTrue(subject.scan(store, readers, None, None))
        self.assertFalse(subject.scan(store, readers, None, None))


class Recorder:
    """Stands in for the read-state and question checks, and says whether it was asked."""

    def __init__(self, fails=False):
        self.asked, self.open = [], set()
        self.fails = fails

    def sync(self, store, app):
        self.asked.append(app)
        if self.fails:
            raise RuntimeError("unexpected")
        return False

    def poll(self, store, auto_read):
        self.asked.append("questions")
        return False

    def unanswered(self):
        return self.open


class Boundaries(Scan):
    def test_with_no_saved_choice_nothing_at_all_is_read(self):
        called, receipts, questions, figures = [], Recorder(), Recorder(), []
        asked = lambda: figures.append(1) or []
        subject = service.Service(self.folder, figures={0: asked, 2: asked}, roster=lambda: figures.append(2) or [], asking={1: asked})
        subject.scan(self.store(subject), self.readers(called), receipts, questions)
        self.assertEqual((called, receipts.asked, questions.asked, figures), ([], [], [], []))
        self.assertEqual(subject.snapshot()["replies"], [])

    def test_the_checks_beside_the_readers_also_leave_unconnected_apps_alone(self):
        (self.folder / "settings.json").write_text(json.dumps({"visible": ["Hermes"]}), "utf8")
        called, receipts, questions, figures = [], Recorder(), Recorder(), []
        asked = lambda: figures.append(1) or []
        subject = service.Service(self.folder, figures={0: asked, 2: asked}, asking={1: asked})
        subject.scan(self.store(subject), self.readers(called), receipts, questions)
        self.assertEqual((called, receipts.asked, questions.asked, figures), ([3], [3], [], []))

    def test_a_question_that_was_read_is_told_as_unanswered_until_it_is_answered(self):
        self.note(0, "q:turn:a", time.time(), unread=False)
        self.note(0, "g:done", time.time(), unread=False)
        subject, questions = self.service(visible=["GPT"]), Recorder()
        store, looks = self.store(subject), []

        def look(*still_open):
            questions.open = set(still_open)
            looks.append(subject.scan(store, self.readers([]), None, questions))
            return {reply["id"] for reply in subject.snapshot()["replies"] if reply.get("unanswered")}
        look()
        self.assertEqual([look("q:turn:a"), look("q:turn:a"), look()], [{"q:turn:a"}, {"q:turn:a"}, set()])
        self.assertEqual(looks[1:], [True, False, True], "the page is told when that changes, though nothing in the history has")

    def test_a_question_that_waits_is_handed_over_however_many_replies_came_after_it(self):
        now = time.time()
        self.note(0, "q:turn:a", now - 2 * 86400, unread=False)
        self.note(0, "q:turn:gone", now - 2 * 86400 - 1, unread=False)
        for at in range(service.NEWEST - 1):
            self.note(0, f"g:{at}", now - at, unread=False)
        subject, questions = self.service(visible=["GPT"], recent="1d"), Recorder()
        store, questions.open = self.store(subject), {"q:turn:a"}

        def asked():
            subject.scan(store, self.readers([]), None, questions)
            return {reply["id"]: reply.get("unanswered", False) for reply in subject.snapshot()["replies"] if reply["id"].startswith("q:")}
        self.assertEqual(asked(), {"q:turn:a": True})
        self.note(0, "g:one more", now, unread=False)
        self.assertEqual(asked(), {"q:turn:a": True}, "its place among the newest is gone, and it still waits")
        questions.open = set()
        self.assertEqual(asked(), {}, "answered, it is as old as any other")
        questions.open = {"q:turn:a"}
        asked()
        subject.save({"hidden": {"gpt": True}})
        self.assertEqual(subject.snapshot()["replies"], [], "of an app that is not connected nothing is handed over")

    def test_a_check_that_fails_does_not_lose_the_reply_that_was_found(self):
        subject = self.service(visible=["Hermes"])
        with self.assertLogs(level="WARNING"):
            self.assertTrue(subject.scan(self.store(subject), self.readers([]), Recorder(fails=True), None))
        self.assertEqual(len(subject.snapshot()["replies"]), 1)

    def test_an_app_connected_again_does_not_flood_in_what_it_said_meanwhile(self):
        said = []

        def claude(since):
            yield from said

        readers = list(self.readers([]))
        readers[2] = claude
        subject = self.service(visible=["Claude Code", "Hermes"], sync_reads=False)
        store = self.store(subject)
        subject.scan(store, tuple(readers), None, None)
        subject.save({"hidden": {"claude": True}})
        subject.scan(store, tuple(readers), None, None)
        said.append(Note(2, "c:meanwhile", "target", "title", "body", time.time() - 5))
        subject.save({"hidden": {"claude": False}})
        subject.scan(store, tuple(readers), None, None)
        self.assertEqual([(reply["id"], reply["unread"]) for reply in subject.snapshot()["replies"] if reply["app"] == "claude"],
                         [("c:meanwhile", False)])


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

    def test_a_history_that_cannot_be_opened_at_first_is_opened_as_soon_as_it_can_be(self):
        subject = self.service(visible=["Hermes"], sync_reads=False)
        looks, pushes, broken = [], [], ExitStack()
        broken.enter_context(no_history(self.folder / "inbox.sqlite"))
        self.addCleanup(broken.close)

        def between(pause):
            looks.append(len(pushes))
            if len(looks) == 3:
                broken.close()
            if pushes or len(looks) > 9:
                subject.stopped.set()

        said = [lambda since: ()] * len(service.IDS)
        said[3] = lambda since: [Note(3, "h:new", "target", "title", "said meanwhile", subject.started + 1)]
        with unittest.mock.patch.object(service, "readers", lambda: said), \
                unittest.mock.patch.object(subject.stopped, "wait", between), self.assertLogs(level="WARNING") as logs:
            subject.watch(pushes.append)
        self.assertEqual(looks, [0, 0, 0, 1])
        self.assertEqual([(reply["id"], reply["unread"]) for reply in pushes[0]["replies"]], [("h:new", True)])
        self.assertEqual(len(logs.output), 1, "it is written down once")

    def test_a_watch_that_never_got_its_history_open_ends_when_it_is_told_to(self):
        subject = self.service(visible=[])
        with no_history(self.folder / "inbox.sqlite"), self.assertLogs(level="WARNING"), \
                unittest.mock.patch.object(subject.stopped, "wait", lambda pause: subject.stopped.set()):
            subject.watch(lambda snapshot: self.fail("there was nothing to hand over"))


class Bots(Folder):
    ROSTER = [{"id": "bot-a", "avatarShape": "cloud", "avatarColor": "violet", "name": "A", "lastMessageId": "m"},
              {"id": "bot-b", "avatarShape": 7, "avatarColor": None, "lastMessageId": "m"}]

    def grok(self, roster, visible=("Grok",)):
        (self.folder / "settings.json").write_text(json.dumps({"visible": list(visible)}), "utf8")
        return service.Service(self.folder, figures={}, roster=roster, asking={})

    def test_a_reply_from_a_bot_carries_the_look_grok_gave_it_under_the_pages_names(self):
        now = time.time()
        self.note(4, "x:bot-a:m1", now, title="A")
        self.note(4, "x:bot-b:m2", now - 1)
        self.note(4, "x:bot-c:m3", now - 2)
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
        self.note(4, "x:bot-a:m1", time.time())
        with self.assertLogs(level="WARNING"):
            replies = self.grok(broken).snapshot()["replies"]
        self.assertEqual([reply["bot"] for reply in replies], [{"id": "target"}])

    def test_a_bot_list_caught_half_written_keeps_the_looks_already_known(self):
        rows = [[{"id": "target", "avatarShape": "heart", "lastMessageId": "m"}, "not a bot", {"id": 7}]]

        def roster():
            if not rows:
                raise ValueError("half written")
            return rows.pop()

        self.note(4, "x:target:m1", time.time())
        subject = self.grok(roster)
        self.assertEqual([reply["bot"] for reply in subject.snapshot()["replies"]], [{"id": "target", "shape": "heart"}])
        with self.assertLogs(level="WARNING"):
            self.assertEqual([reply["bot"] for reply in subject.snapshot()["replies"]], [{"id": "target", "shape": "heart"}])

    def test_a_bot_with_a_photo_names_it_and_the_photo_comes_once(self):
        (self.folder / "settings.json").write_text(json.dumps({"visible": ["Grok"]}), "utf8")
        now, asked = time.time(), []
        photo = {"kind": "file", "key": "0a1b"}
        rows = [{"id": "bot-a", "avatarShape": "cloud", "avatarPhoto": photo}, {"id": "bot-b", "avatarPhoto": {"kind": "file", "key": "../secret"}},
                {"id": "bot-c", "avatarPhoto": {"kind": "url", "key": "0a1b"}}, {"id": "bot-d", "avatarPhoto": None}]
        subject = service.Service(self.folder, figures={}, roster=lambda: rows, asking={},
                                  photos=lambda names: asked.append(set(names)) or {name: {"picture": "data:"} for name in names})
        for at, name in enumerate("aabcd"):
            self.note(4, f"x:bot-{name}:m{at}", now - at)
            with closing(subject.store().c) as connection, connection:
                connection.execute("update notes set target=? where k=?", (f"bot-{name}", f"x:bot-{name}:m{at}"))
        snapshot = subject.snapshot()
        self.assertEqual([reply["bot"].get("face") for reply in snapshot["replies"]], ["grok:0a1b", "grok:0a1b", None, None, None])
        self.assertEqual(snapshot["faces"], {"grok:0a1b": {"picture": "data:"}})
        self.assertEqual(asked, [{"grok:0a1b"}])

    def test_the_bot_list_is_not_read_while_grok_is_not_connected(self):
        asked = []
        self.grok(lambda: asked.append(1) or [], visible=("Hermes",)).snapshot()
        self.assertEqual(asked, [])

    def test_only_replies_of_grok_carry_a_bot(self):
        self.note(3, "h:one", time.time())
        replies = self.grok(lambda: self.ROSTER, visible=("Hermes",)).snapshot()["replies"]
        self.assertEqual([reply["bot"] for reply in replies], [None])


class Agents(Folder):
    """Hermes keeps several agents. A reply says which one spoke, and the page is given each one's face once."""

    FACES = {"scout": {"color": "#7a3ec8", "picture": "data:image/png;base64,AA=="}}

    def hermes(self, asked):
        (self.folder / "settings.json").write_text(json.dumps({"visible": ["Hermes"]}), "utf8")
        return service.Service(self.folder, figures={}, roster=list, asking={},
                               faces=lambda names: asked.append(set(names)) or {n: self.FACES[n] for n in names if n in self.FACES})

    def target(self, key, target):
        store = service.feeds.Store(self.folder / "inbox.sqlite")
        with store.c:
            store.c.execute("update notes set target=? where k=?", (target, key))
        store.c.close()

    def test_a_reply_says_which_agent_spoke_and_the_face_comes_once(self):
        now = time.time()
        for key, target, at in (("h:scout:s1:1", "scout/s1", now), ("h:scout:s1:2", "scout/s1", now - 1),
                                ("h:muse:s2:3", "muse/s2", now - 2), ("h:s3:4", "s3", now - 3)):
            self.note(3, key, at)
            self.target(key, target)
        asked = []
        snapshot = self.hermes(asked).snapshot()
        self.assertEqual([reply["agent"] for reply in snapshot["replies"]],
                         [{"name": "scout", "face": "scout"}, {"name": "scout", "face": "scout"},
                          {"name": "muse", "face": "muse"}, None])
        self.assertEqual(asked, [{"scout", "muse"}])
        self.assertEqual(snapshot["faces"], self.FACES)

    def test_without_another_agent_no_face_is_looked_for(self):
        self.note(3, "h:s3:4", time.time())
        asked = []
        self.assertEqual(self.hermes(asked).snapshot()["faces"], {})
        self.assertEqual(asked, [])

    def test_faces_that_cannot_be_read_leave_the_replies_and_their_names(self):
        def broken(names):
            raise OSError("gone")
        self.note(3, "h:scout:s1:1", time.time())
        self.target("h:scout:s1:1", "scout/s1")
        (self.folder / "settings.json").write_text(json.dumps({"visible": ["Hermes"]}), "utf8")
        subject = service.Service(self.folder, figures={}, roster=list, asking={}, faces=broken)
        with self.assertLogs(level="WARNING"):
            snapshot = subject.snapshot()
        self.assertEqual([reply["agent"]["name"] for reply in snapshot["replies"]], ["scout"])
        self.assertEqual(snapshot["faces"], {})


class Order(Folder):
    def test_the_panel_shows_the_apps_in_the_order_the_first_run_offers_them_in(self):
        shown = [app["id"] for app in self.service().snapshot()["apps"]]
        self.assertEqual([name for name in shown if name not in ("muse", "duet")], ["claude", "gpt", "ag", "grok", "build", "hermes"])
        self.assertEqual(shown, [app["id"] for app in panel_first.offered({}, [True] * len(service.IDS))])

    def test_every_per_app_list_has_one_entry_per_app_in_the_same_order(self):
        sources = service.readers()
        self.assertEqual(len(sources), len(service.feeds.NAMES))
        self.assertEqual(len(service.IDS), len(service.feeds.NAMES))
        self.assertEqual(set(panel_first.SHOWN), set(service.IDS))
        self.assertIs(sources[0], service.feeds.gpt)
        self.assertEqual(sources[service.GROK].__self__.__class__.__name__, "Grok")
        self.assertEqual(service.feeds.NAMES[service.GROK], "Grok")
        self.assertEqual(sources[service.MUSE].__self__.__class__.__name__, "Muse")
        self.assertEqual(service.feeds.NAMES[service.MUSE], "Muse")
        self.assertEqual(len(service.alerts.DEFAULT_TONES), len(service.IDS))


class UsageOfApps(Folder):
    WINDOWS = (service.usage.Window("seven_day", 30.0, 1000.0, 5000.0, 604800),)

    def figures(self, asked):
        return {0: lambda: asked.append(0) or self.WINDOWS, 2: lambda: asked.append(2) or ()}

    def subject(self, visible, asked):
        (self.folder / "settings.json").write_text(json.dumps({"visible": visible}), "utf8")
        return service.Service(self.folder, figures=self.figures(asked), roster=list, asking={})

    def test_each_connected_app_shows_the_usage_it_leaves_on_this_computer(self):
        snapshot = self.subject(["GPT", "Claude Code"], []).snapshot()
        self.assertEqual(list(snapshot["usage"]), ["gpt"], "an app with no figures has no entry")
        self.assertEqual(snapshot["usage"]["gpt"]["windows"], [{"kind": "seven_day", "used": 30.0, "span": 604800, "resetsAt": 5000.0, "group": None}])
        self.assertEqual(snapshot["usageAllowed"], {"gpt": True, "claude": True})

    def test_the_tokens_of_the_last_days_are_added_up_aside_and_stand_with_the_figures(self):
        (self.folder / "settings.json").write_text(json.dumps({"visible": ["GPT"]}), "utf8")
        week, asked = ({"date": "2026-03-13", "tokens": 5},), []
        subject = service.Service(self.folder, figures={0: lambda: self.WINDOWS}, roster=list, asking={},
                                  days={0: lambda: asked.append(0) or week, 2: lambda: asked.append(2) or week})
        self.assertIsNone(subject.snapshot()["usage"]["gpt"]["days"], "the first sum is still to come")
        until = time.time() + 5
        while subject._by_day(0) != week and time.time() < until:
            time.sleep(.01)
        self.assertEqual(subject.snapshot()["usage"]["gpt"]["days"], list(week))
        self.assertEqual(asked, [0], "an app that is not connected is never read, and one sum is enough for a while")

    def test_new_sums_are_a_change_the_page_is_told_of(self):
        (self.folder / "settings.json").write_text(json.dumps({"visible": ["GPT"]}), "utf8")
        subject = service.Service(self.folder, figures={0: lambda: self.WINDOWS}, roster=list, asking={}, days={})
        look = lambda: subject.scan(self.store(subject), tuple(lambda since: () for _ in service.IDS), None, None)
        look()
        self.assertFalse(look())
        subject._by_day = lambda app: ({"date": "2026-03-13", "tokens": 5},)
        self.assertTrue(look())

    def test_the_usage_of_an_app_that_is_not_connected_is_never_read(self):
        asked = []
        subject = self.subject(["Claude Code"], asked)
        subject.snapshot()
        subject.scan(self.store(subject), tuple(lambda since: () for _ in service.IDS), None, None)
        self.assertEqual(set(asked), {2})

    def test_usage_that_cannot_be_read_is_written_down_and_leaves_the_replies_alone(self):
        def broken():
            raise OSError("locked")
        (self.folder / "settings.json").write_text(json.dumps({"visible": ["GPT"]}), "utf8")
        self.note(0, "g:one", time.time())
        subject = service.Service(self.folder, figures={0: broken}, roster=list, asking={})
        with self.assertLogs(level="WARNING"):
            snapshot = subject.snapshot()
        self.assertEqual((snapshot["usage"], len(snapshot["replies"])), ({}, 1))


class Asking(Folder):
    WINDOWS = (service.usage.Window("five_hour", 10.0, time.time(), None, 18000, "third_party"),)

    def subject(self, asked, **prefs):
        (self.folder / "settings.json").write_text(json.dumps(prefs), "utf8")
        return service.Service(self.folder, figures={}, roster=list, asking={1: lambda: asked.append(1) or self.WINDOWS})

    def settle(self, subject):
        """Wait for the question that was put in the background."""
        for _ in range(200):
            if subject.snapshot()["usage"].get("ag", {}).get("windows"):
                return
            time.sleep(0.01)

    def test_a_vendor_is_not_asked_until_the_user_allows_it_and_the_page_offers_the_switch(self):
        asked = []
        subject = self.subject(asked, visible=["Antigravity"])
        snapshot = subject.snapshot()
        subject.scan(self.store(subject), tuple(lambda since: () for _ in service.IDS), None, None)
        self.assertEqual(asked, [])
        self.assertEqual(snapshot["usage"], {"ag": {"windows": [], "askable": True}})
        self.assertNotIn("ag", snapshot["usageAllowed"])

    def test_an_app_that_is_not_connected_is_neither_asked_nor_offered(self):
        asked = []
        subject = self.subject(asked, visible=["Kimi"], usage_allowed=["Antigravity"])
        self.assertEqual(subject.snapshot()["usage"], {})
        self.assertEqual(asked, [])

    def test_once_allowed_the_vendor_is_asked_and_the_answer_is_shown_and_remembered(self):
        asked = []
        subject = self.subject(asked, visible=["Antigravity"])
        self.assertTrue(subject.allow("ag"))
        self.settle(subject)
        snapshot = subject.snapshot()
        self.assertEqual(snapshot["usage"]["ag"]["windows"],
                         [{"kind": "five_hour", "used": 10.0, "span": 18000, "resetsAt": None, "group": "third_party"}])
        self.assertIs(snapshot["usage"]["ag"]["onRequest"], True)
        self.assertIs(snapshot["usageAllowed"]["ag"], True)
        self.assertEqual(asked, [1], "one look after another does not ask again")
        again = service.Service(self.folder, figures={}, roster=list, asking={1: lambda: self.WINDOWS})
        self.assertIs(again.snapshot()["usageAllowed"].get("ag"), True)

    def test_only_an_app_that_asks_for_its_usage_can_be_allowed(self):
        subject = self.subject([], visible=["Antigravity"])
        for name in ("claude", "nobody", None, 1, ["ag"]):
            with self.subTest(name=name), self.assertRaises(ValueError):
                subject.allow(name)

    def test_allowing_an_app_again_does_not_ask_its_vendor_again(self):
        asked = []
        subject = self.subject(asked, visible=["Antigravity"])
        subject.allow("ag")
        self.settle(subject)
        for _ in range(3):
            self.assertTrue(subject.allow("ag"))
            subject.snapshot()
            time.sleep(0.05)
        self.assertEqual(asked, [1])

    def test_an_app_that_is_not_connected_cannot_be_allowed(self):
        subject = self.subject([], visible=["Kimi"])
        with self.assertRaises(ValueError):
            subject.allow("ag")
        self.assertNotIn("Antigravity", subject.prefs().get("usage_allowed", []))

    def test_disconnecting_an_app_ends_its_leave_so_connecting_it_again_asks_the_user_again(self):
        asked = []
        subject = self.subject(asked, visible=["Antigravity"])
        subject.allow("ag")
        self.settle(subject)
        subject.save({"hidden": {"ag": True}})
        subject.save({"hidden": {"ag": False}})
        snapshot = subject.snapshot()
        self.assertEqual(snapshot["usage"], {"ag": {"windows": [], "askable": True}})
        self.assertNotIn("ag", snapshot["usageAllowed"])
        self.assertEqual(asked, [1])

    def test_the_leave_can_be_taken_back_and_the_app_stays_connected(self):
        asked = []
        subject = self.subject(asked, visible=["Antigravity"])
        self.note(1, "a:one", time.time())
        subject.allow("ag")
        self.settle(subject)
        self.assertTrue(subject.take_back("ag"))
        snapshot = subject.snapshot()
        self.assertEqual(snapshot["usage"], {"ag": {"windows": [], "askable": True}}, "what the vendor told is gone, and the switch is offered again")
        self.assertNotIn("ag", snapshot["usageAllowed"])
        self.assertEqual([reply["id"] for reply in snapshot["replies"]], ["a:one"], "its replies are read as before")
        self.assertEqual(subject.on_file()["visible"], ["Antigravity"])
        self.assertEqual(subject.on_file()["usage_allowed"], [])
        for _ in range(3):
            subject.scan(self.store(subject), tuple(lambda since: () for _ in service.IDS), None, None)
            subject.snapshot()
            time.sleep(0.05)
        self.assertEqual(asked, [1], "its vendor is asked no more")
        self.assertFalse(subject.refresh("ag"), "nor when somebody presses for it")
        again = service.Service(self.folder, figures={}, roster=list, asking={1: lambda: asked.append(1) or self.WINDOWS})
        self.assertEqual(again.snapshot()["usage"], {"ag": {"windows": [], "askable": True}}, "and the next start asks nobody either")
        self.assertEqual(asked, [1])

    def test_taken_back_and_given_again_it_starts_from_nothing(self):
        asked = []
        subject = self.subject(asked, visible=["Antigravity"])
        subject.allow("ag")
        self.settle(subject)
        subject.take_back("ag")
        subject.take_back("ag")
        self.assertEqual(subject.snapshot()["usage"], {"ag": {"windows": [], "askable": True}}, "taking it back twice is taking it back")
        subject.allow("ag")
        snapshot = subject.snapshot()
        # The answer from before is not shown again: the tool is asked anew, and no sooner than it may be asked (`Asked`).
        self.assertEqual((snapshot["usage"], snapshot["usageAllowed"]), ({"ag": {"windows": [], "onRequest": True}}, {"ag": True}))
        self.assertEqual(subject.on_file()["usage_allowed"], ["Antigravity"])

    def test_only_an_app_that_asks_for_its_usage_can_have_its_leave_taken_back(self):
        subject = self.subject([], visible=["Antigravity"], usage_allowed=["Antigravity"])
        for name in ("claude", "nobody", None, 1, ["ag"]):
            with self.subTest(name=name), self.assertRaises(ValueError):
                subject.take_back(name)
        self.assertEqual(subject.on_file()["usage_allowed"], ["Antigravity"])

    def test_taking_the_leave_back_from_one_app_leaves_that_of_another_and_what_is_read_on_this_computer(self):
        now = time.time()
        local = (service.usage.Window("five_hour", 20.0, now - 300, now + 3600, 18000),)
        asked = (service.usage.Window("five_hour", 35.0, now - 10, now + 3600, 18000),)
        (self.folder / "settings.json").write_text(json.dumps({"visible": ["GPT", "Antigravity"], "usage_allowed": ["GPT", "Antigravity"]}), "utf8")
        subject = service.Service(self.folder, figures={0: lambda: local}, roster=list, asking={0: lambda: asked, 1: lambda: self.WINDOWS})
        for _ in range(200):
            usage = subject.snapshot()["usage"]
            if usage["gpt"]["windows"][0]["used"] == 35.0 and usage["ag"]["windows"]:
                break
            time.sleep(0.01)
        subject.take_back("gpt")
        snapshot = subject.snapshot()
        self.assertEqual([window["used"] for window in snapshot["usage"]["gpt"]["windows"]], [20.0], "what Codex wrote down here is still shown")
        self.assertIs(snapshot["usage"]["gpt"]["askable"], True)
        self.assertIs(snapshot["usage"]["gpt"]["onRequest"], False)
        self.assertEqual(snapshot["usageAllowed"], {"gpt": True, "ag": True}, "figures left on this computer need no leave")
        self.assertIs(snapshot["usage"]["ag"]["onRequest"], True)
        self.assertEqual(subject.on_file()["usage_allowed"], ["Antigravity"])

    def test_a_window_whose_reset_time_has_passed_is_no_longer_shown(self):
        now = time.time()
        windows = (service.usage.Window("five_hour", 100.0, now - 100, now - 10, 18000),
                   service.usage.Window("seven_day", 40.0, now - 100, now + 1000, 604800))
        (self.folder / "settings.json").write_text(json.dumps({"visible": ["Antigravity"]}), "utf8")
        subject = service.Service(self.folder, figures={}, roster=list, asking={1: lambda: windows})
        subject.allow("ag")
        self.settle(subject)
        self.assertEqual([window["kind"] for window in subject.snapshot()["usage"]["ag"]["windows"]], ["seven_day"])

    def test_the_switch_is_offered_only_where_the_vendors_tool_is(self):
        (self.folder / "settings.json").write_text(json.dumps({"visible": ["Antigravity"]}), "utf8")
        missing = service.Service(self.folder, figures={}, roster=list, asking={1: lambda: self.WINDOWS}, tools={1: lambda: None})
        self.assertEqual(missing.snapshot()["usage"], {})
        with self.assertRaises(ValueError):
            missing.allow("ag")
        there = service.Service(self.folder, figures={}, roster=list, asking={1: lambda: self.WINDOWS}, tools={1: lambda: "tool"})
        self.assertEqual(there.snapshot()["usage"], {"ag": {"windows": [], "askable": True}})

    def test_a_hybrid_app_shows_local_figures_with_an_opt_in_and_prefers_whichever_reading_is_fresher_once_allowed(self):
        now = time.time()
        older_local = (service.usage.Window("five_hour", 20.0, now - 300, now + 3600, 18000),)
        fresher_asked = (service.usage.Window("five_hour", 35.0, now - 10, now + 3600, 18000),)
        (self.folder / "settings.json").write_text(json.dumps({"visible": ["GPT"]}), "utf8")
        subject = service.Service(self.folder, figures={0: lambda: older_local}, roster=list,
                                  asking={0: lambda: fresher_asked}, tools={0: lambda: "/codex"})
        before = subject.snapshot()
        self.assertEqual(before["usage"]["gpt"]["windows"][0]["used"], 20.0)
        self.assertIs(before["usage"]["gpt"]["onRequest"], False)
        self.assertIs(before["usage"]["gpt"].get("askable"), True)
        self.assertIs(before["usageAllowed"]["gpt"], True)
        subject.allow("gpt")
        for _ in range(200):
            after = subject.snapshot()
            if after["usage"]["gpt"]["windows"][0]["used"] == 35.0:
                break
            time.sleep(0.01)
        self.assertEqual(after["usage"]["gpt"]["windows"][0]["used"], 35.0)
        self.assertIs(after["usage"]["gpt"]["onRequest"], True)
        self.assertNotIn("askable", after["usage"]["gpt"])

    def test_refresh_and_a_fresh_reply_ask_the_vendor_ahead_of_schedule(self):
        calls, clock = [], [100.0]
        now = time.time()
        windows = lambda: calls.append(1) or (service.usage.Window("five_hour", float(len(calls)), now, None, 18000),)
        (self.folder / "settings.json").write_text(json.dumps({"visible": ["Antigravity"], "usage_allowed": ["Antigravity"]}), "utf8")
        subject = service.Service(self.folder, figures={}, roster=list, asking={1: windows}, tools={1: lambda: "/agy"})
        subject._asking[1] = service.Asked(windows, every=300, soonest=15, clock=lambda: clock[0])
        self.settle(subject)
        self.assertEqual(len(calls), 1)
        self.assertFalse(subject.refresh("ag"), "too soon after the first question")
        clock[0] = 120.0
        self.assertTrue(subject.refresh("ag"))
        for _ in range(200):
            if len(calls) == 2 and not subject._asking[1]._asking:
                break
            time.sleep(0.01)
        self.assertEqual(len(calls), 2)
        clock[0] = 140.0
        readers = tuple((lambda since: iter([Note(1, "a:new", "target", "title", "body", time.time() + 1)])) if i == 1 else (lambda since: ())
                        for i in range(len(service.IDS)))
        subject.scan(self.store(subject), readers, None, None)
        for _ in range(200):
            if len(calls) == 3 and not subject._asking[1]._asking:
                break
            time.sleep(0.01)
        self.assertEqual(len(calls), 3)
        # Even when read-receipt sync immediately marks a newly finished reply read, usage still refreshes.
        clock[0] = 160.0

        class MarksRead:
            def sync(self, current_store, app):
                with current_store.c:
                    current_store.c.execute("update notes set unread=0 where app=?", (app,))
                return True

        readers = tuple((lambda since: iter([Note(1, "a:viewed", "target", "title", "body", time.time() + 2)])) if i == 1 else (lambda since: ())
                        for i in range(len(service.IDS)))
        subject.scan(self.store(subject), readers, MarksRead(), None)
        for _ in range(200):
            if len(calls) == 4 and not subject._asking[1]._asking:
                break
            time.sleep(0.01)
        self.assertEqual(len(calls), 4)


class AskedTest(unittest.TestCase):
    def wait(self, asked, want):
        for _ in range(200):
            if asked.get() == want:
                return
            time.sleep(0.01)
        self.fail("the answer never arrived")

    def test_an_answer_is_kept_and_asked_for_again_only_when_it_is_old(self):
        clock, calls = [0.0], []
        asked = service.Asked(lambda: calls.append(1) or (len(calls),), every=600, clock=lambda: clock[0])
        self.assertEqual(asked.get(), ())
        self.wait(asked, (1,))
        clock[0] = 599
        self.assertEqual(asked.get(), (1,))
        self.assertEqual(calls, [1])
        clock[0] = 600
        asked.get()
        self.wait(asked, (2,))

    def test_a_reader_that_fails_keeps_the_last_answer_and_is_not_asked_again_at_once(self):
        clock, calls = [0.0], []

        def reader():
            calls.append(1)
            if len(calls) > 1:
                raise OSError("no network")
            return ("first",)

        asked = service.Asked(reader, every=600, clock=lambda: clock[0])
        asked.get()
        self.wait(asked, ("first",))
        clock[0] = 700
        with self.assertLogs(level="WARNING"):
            asked.get()
            for _ in range(200):
                if len(calls) == 2 and not asked._asking:
                    break
                time.sleep(0.01)
        self.assertEqual(asked.get(), ("first",))
        self.assertEqual(len(calls), 2)

    def test_refresh_asks_ahead_of_schedule_but_waits_for_the_short_cooldown(self):
        clock, calls = [0.0], []
        asked = service.Asked(lambda: calls.append(1) or (len(calls),), every=300, soonest=15, clock=lambda: clock[0])
        asked.get()
        self.wait(asked, (1,))
        clock[0] = 10.0
        self.assertFalse(asked.refresh())
        clock[0] = 15.0
        self.assertTrue(asked.refresh())
        self.wait(asked, (2,))

    def settled(self, asked, calls, count):
        """Wait until the question that is out, if any, is answered or has failed, and check how many there have been."""
        end = time.time() + 5
        while asked._asking and time.time() < end:
            time.sleep(0.005)
        self.assertEqual((len(calls), asked._asking), (count, False))

    def looks(self, asked, clock, calls, *expected):
        """What a look every few seconds leads to: at each time given, so many questions have been put in all."""
        for at, count in expected:
            clock[0] = at
            with self.subTest(at=at):
                asked.get()
                self.settled(asked, calls, count)

    def test_a_refresh_that_comes_too_soon_is_made_up_for(self):
        clock, calls = [0.0], []
        asked = service.Asked(lambda: calls.append(1) or (len(calls),), every=300, soonest=15, clock=lambda: clock[0])
        self.looks(asked, clock, calls, (0, 1), (8, 1))
        self.assertFalse(asked.refresh(), "a second reply, eight seconds after the first")
        self.looks(asked, clock, calls, (14, 1), (15, 2), (40, 2), (314, 2), (315, 3))

    def test_what_happened_while_a_question_was_out_is_asked_for_afterwards(self):
        clock, calls, may_answer = [0.0], [], threading.Event()
        self.addCleanup(may_answer.set)
        asked = service.Asked(lambda: calls.append(1) or (may_answer.wait(5), len(calls)), every=300, soonest=15, clock=lambda: clock[0])
        asked.get()
        clock[0] = 20.0
        self.assertFalse(asked.refresh(), "one is out already")
        asked.get()
        self.assertEqual(len(calls), 1, "and it stays the only one")
        may_answer.set()
        self.settled(asked, calls, 1)
        self.looks(asked, clock, calls, (21, 2), (60, 2))

    def test_a_refresh_for_a_leave_that_was_taken_back_is_not_made_up_for(self):
        clock, calls = [0.0], []
        asked = service.Asked(lambda: calls.append(1) or (len(calls),), every=300, soonest=15, clock=lambda: clock[0])
        self.looks(asked, clock, calls, (0, 1))
        clock[0] = 5.0
        self.assertFalse(asked.refresh(asked.turn - 1))
        self.looks(asked, clock, calls, (100, 1), (300, 2))

    def test_a_tool_that_hung_gets_its_pause_as_well(self):
        clock, calls = [0.0], []

        def hangs():
            calls.append(1)
            clock[0] += 30
            raise TimeoutError
        asked = service.Asked(hangs, every=300, soonest=15, clock=lambda: clock[0])
        with self.assertLogs(level="WARNING"):
            self.looks(asked, clock, calls, (0, 1))
            self.assertEqual(clock[0], 30.0)
            self.looks(asked, clock, calls, (33, 1), (59, 1), (60, 2), (149, 2), (150, 3))

    def test_after_a_failure_it_is_asked_again_soon_and_then_ever_more_seldom(self):
        clock, calls, broken = [0.0], [], [True]

        def reader():
            calls.append(1)
            if broken[0]:
                raise OSError("no network yet")
            return ("answer",)

        asked = service.Asked(reader, every=300, soonest=15, clock=lambda: clock[0])
        with self.assertLogs(level="WARNING"):
            self.looks(asked, clock, calls, (0, 1), (29, 1), (30, 2), (89, 2), (90, 3), (209, 3), (210, 4), (449, 4), (450, 5), (749, 5), (750, 6))
            broken[0] = False
            self.looks(asked, clock, calls, (1050, 7))
        self.assertEqual(asked.get(), ("answer",))
        self.looks(asked, clock, calls, (1349, 7), (1350, 8))
        broken[0] = True
        with self.assertLogs(level="WARNING"):
            self.looks(asked, clock, calls, (1650, 9), (1679, 9), (1680, 10))


class Usage(unittest.TestCase):
    def test_a_window_with_a_length_of_its_own_keeps_it(self):
        windows = [service.usage.Window("window", 5.0, 1000.0, None, 2592000),
                   service.usage.Window("spend_limit", 105.0, 1000.0, 5000.0, None)]
        self.assertEqual(service.usage_entry(windows)["windows"], [
            {"kind": "window", "used": 5.0, "span": 2592000, "resetsAt": None, "group": None},
            {"kind": "spend_limit", "used": 105.0, "span": None, "resetsAt": 5000.0, "group": None},
        ])

    def test_claudes_windows_take_the_shape_the_page_draws(self):
        windows = [service.usage.Window("five_hour", 62.0, 1000.0, 5000.0), service.usage.Window("seven_day", 38.0, 900.0)]
        self.assertEqual(service.usage_entry(windows), {
            "windows": [{"kind": "five_hour", "used": 62.0, "span": 18000, "resetsAt": 5000.0, "group": None},
                        {"kind": "seven_day", "used": 38.0, "span": 604800, "resetsAt": None, "group": None, "updatedAt": 900.0}],
            "days": None, "onRequest": False, "updatedAt": 1000.0})

    def test_no_windows_means_no_entry(self):
        self.assertIsNone(service.usage_entry([]))


class Links(unittest.TestCase):
    def test_a_reply_opens_its_conversation_only_through_a_well_formed_address(self):
        uuid = "01234567-89ab-cdef-0123-456789abcdef"
        self.assertEqual(service.address(Note(0, "g:x", uuid, "", "", 0)), "codex://threads/" + uuid)
        self.assertEqual(service.address(Note(2, "c:x", "local_" + uuid, "", "", 0)), "claude://claude.ai/epitaxy/local_" + uuid)
        self.assertEqual(service.address(Note(3, "h:x", "session_1", "", "", 0)), "hermes://open/session_1")
        # Whether Hermes's link can open another agent's conversation is not known, so Hermes is only brought forward.
        self.assertIsNone(service.address(Note(3, "h:scout:session_1:1", "scout/session_1", "", "", 0)))
        self.assertIsNone(service.address(Note(0, "g:x", "../../etc", "", "", 0)))
        self.assertIsNone(service.address(Note(2, "c:x", uuid, "", "", 0)))
        self.assertIsNone(service.address(Note(1, "a:x", uuid, "", "", 0)))
        self.assertEqual(service.address(Note(4, "x:b:m", "bot_1-a", "", "", 0)), "grokbot://app/v1/agent?id=bot_1-a")
        self.assertIsNone(service.address(Note(4, "x:b:m", "bot 1&x=y", "", "", 0)))


if __name__ == "__main__":
    unittest.main()
