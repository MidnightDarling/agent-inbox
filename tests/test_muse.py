"""Replies of Muse from a made-up copy of the file its desktop app keeps the main chat in."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import MagicMock, Mock, patch

import feeds
import muse
from receipts import Receipts

MUSE = feeds.NAMES.index("Muse")
DAY = 86400


def when(at):
    return datetime.fromtimestamp(at, timezone.utc).isoformat().replace("+00:00", "Z")


def said(name, at, content="Done.", ended=0, **more):
    """A message of Muse as its app keeps it: begun at `at`, and finished `ended` seconds later, or None where that is not noted yet."""
    more = more if ended is None else {"analytics": {"serverCompletedAtMs": round((at + ended) * 1000)}, **more}
    return {"id": name, "messageId": name, "role": "assistant", "content": content, "createdAt": when(at), "isTextStreaming": False, **more}


def wrote(name, at, **more):
    """A message the user sent from one of their devices."""
    return said(name, at, "And this?", role="user", clientSentAt=when(at), **more)


class Kept(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(muse, "CACHE", self.root))

    def write(self, *messages, **more):
        path = self.root / muse.TALK
        path.write_text(json.dumps({"schemaVersion": 7, "messageIds": [m["id"] for m in messages],
                                    "messagesById": {m["id"]: m for m in messages}, **more}), "utf8")
        return path

    def named(self, **payload):
        (self.root / muse.LOOK).write_text(json.dumps({"payload": payload}), "utf8")

    def store(self):
        store = feeds.Store(self.root / "inbox.sqlite")
        self.addCleanup(store.c.close)
        return store

    def collect(self, store, source, clock, start):
        with patch("feeds.time.time", return_value=clock):
            return store.collect(MUSE, source.scan, start)

    def keys(self, source, since):
        return [note.key for note in source.scan(since)]


class Replies(Kept):
    def test_a_reply_becomes_a_note_of_the_one_conversation_there_is(self):
        self.write(wrote("u1", 90), said("a1", 100, "**Booked** the [table](https://example.com) for two."))
        self.assertEqual(list(muse.Muse().scan(0)),
                         [feeds.Note(MUSE, "m:a1", muse.MAIN, "Muse", "Booked the table for two.", 100)])

    def test_the_conversation_is_called_what_the_user_named_their_muse(self):
        self.write(said("a1", 100))
        for given, title in ({"name": "Biscuit"}, "Biscuit"), ({"name": "  "}, "Muse"), ({"name": 5}, "Muse"), ({}, "Muse"):
            self.named(**given)
            self.assertEqual([note.title for note in muse.Muse().scan(0)], [title])
        self.named(name="**Very** " + "long " * 40)
        [title] = [note.title for note in muse.Muse().scan(0)]
        self.assertTrue(title.startswith("Very long") and len(title) == 96)

    def test_a_name_caught_half_written_is_still_the_one_known_before(self):
        source = muse.Muse()
        self.named(name="Biscuit")
        self.write(said("a1", 100))
        list(source.scan(0))
        (self.root / muse.LOOK).write_text("{half", "utf8")
        self.assertEqual([note.title for note in source.scan(0)], ["Biscuit"])

    def test_a_name_that_cannot_be_read_does_not_hold_the_replies_back(self):
        self.write(said("a1", 100))
        for text in ("{half", "[]", '{"payload": 3}'):
            (self.root / muse.LOOK).write_text(text, "utf8")
            self.assertEqual([note.title for note in muse.Muse().scan(0)], ["Muse"])

    def test_what_is_no_finished_reply_is_left_out(self):
        self.write(wrote("u1", 90), said("card", 91, "  ", presentationCarrier=True), said("going", 92, isTextStreaming=True),
                   said("note", 93, role="system"), said("a1", 94))
        self.assertEqual(self.keys(muse.Muse(), 0), ["m:a1"])

    def test_one_damaged_message_does_not_hide_the_others(self):
        path = self.write(said("no time", 100), said("late", 100, createdAt="soon"), said("bare", 100, createdAt="2026-01-01T00:00:00"),
                          said("odd", 100, content=7), said("a1", 100))
        kept = json.loads(path.read_text("utf8"))
        kept["messageIds"] += ["gone", 5, None]
        kept["messagesById"]["text"] = "text"
        kept["messageIds"].append("text")
        path.write_text(json.dumps(kept), "utf8")
        self.assertEqual(self.keys(muse.Muse(), 0), ["m:a1"])

    def test_a_missing_or_changed_file_is_a_read_error(self):
        with self.assertRaises(FileNotFoundError):
            list(muse.Muse().scan(0))
        path = self.root / muse.TALK
        for text in ("{half", "[]", "{}", '{"messageIds": {}, "messagesById": []}', '{"messageIds": ["a"], "messagesById": {"a": {"renamed": 1}}}'):
            path.write_text(text, "utf8")
            with self.assertRaises(ValueError, msg=text):
                list(muse.Muse().scan(0))

    def test_replies_of_an_unknown_shape_are_a_read_error_though_the_users_own_words_are_not(self):
        self.write(wrote("u1", 90), said("a1", 100, content=[{"text": "Done."}]))
        with self.assertRaises(ValueError):
            list(muse.Muse().scan(0))

    def test_a_reply_is_as_old_as_its_end_and_as_its_beginning_until_the_end_is_noted(self):
        for ended, at in ((300, 400), (None, 100)):
            self.write(said("a1", 100, ended=ended))
            self.assertEqual([note.at for note in muse.Muse().scan(0)], [at])
        for odd in ("soon", True, -5, float("nan"), 10 ** 400):
            self.write(said("a1", 100, analytics={"serverCompletedAtMs": odd}))
            self.assertEqual([note.at for note in muse.Muse().scan(0)], [100], odd)
        self.write(said("a1", 100, analytics="none"))
        self.assertEqual([note.at for note in muse.Muse().scan(0)], [100])

    def test_the_model_that_gave_a_reply_and_the_time_it_took_are_told_and_no_steps(self):
        noted = {"finalModel": "Muse Wonder", "serverStartedAtMs": 100_000, "serverCompletedAtMs": 404_000}
        self.write(said("a1", 100, analytics=noted, ended=None), said("a2", 500, analytics={"finalModel": "Muse Wonder"}, ended=None), said("a3", 600),
                   said("a4", 700, analytics={**noted, "serverStartedAtMs": 500_000}, ended=None), said("a5", 800, analytics={"finalModel": 7}, ended=None))
        self.assertEqual(muse.behind("m:a1"), {"model": "Muse Wonder", "calls": 0, "took": 304, "stages": []})
        self.assertEqual([muse.behind(f"m:{name}") and muse.behind(f"m:{name}")["took"] for name in ("a2", "a4")], [None, None])
        self.assertEqual([muse.behind(key) for key in ("m:a3", "m:a5", "m:gone")], [None] * 3)

    def test_an_empty_chat_is_no_error(self):
        self.write()
        self.assertEqual(list(muse.Muse().scan(0)), [])

    def test_where_the_system_is_not_known_to_keep_it_there_is_nothing_to_read(self):
        with patch.object(muse, "CACHE", None), self.assertRaises(FileNotFoundError):
            list(muse.Muse().scan(0))


class Arriving(Kept):
    def test_what_was_said_while_howlbox_was_off_and_the_app_closed_is_delivered_however_old(self):
        store = self.store()
        self.write(said("a1", 1000))
        self.collect(store, muse.Muse(), 2000, 900)
        self.collect(store, muse.Muse(), 9 * DAY, 900)
        # Howlbox quits here. The app is opened, its file catches up, and Howlbox starts again.
        self.write(said("a1", 1000), said("a2", 5 * DAY))
        self.assertTrue(self.collect(store, muse.Muse(), 9 * DAY + 600, 9 * DAY + 500))
        self.assertEqual([(note.key, note.unread) for note in store.items(MUSE)], [("m:a2", 1), ("m:a1", 1)])

    def test_a_long_reply_that_ends_after_a_later_short_one_is_not_lost(self):
        for seen in (True, False):
            source = muse.Muse()
            self.write(said("a0", 10))
            list(source.scan(0))
            going = [said("long", 60, "", isTextStreaming=True, ended=None)] if seen else []
            self.write(said("a0", 10), *going, said("short", 120, ended=5))
            self.assertIn("m:short", self.keys(source, 9000))
            for ended in (600, None):
                self.write(said("a0", 10), said("long", 60, ended=ended), said("short", 120, ended=5))
                self.assertIn("m:long", self.keys(source, 9000), (seen, ended))

    def test_replies_that_have_nothing_in_common_with_the_last_look_are_new_if_they_are_later(self):
        for at, keys in ((700, ["m:b1"]), (300, [])):
            source = muse.Muse()
            self.write(said("a1", 500))
            list(source.scan(0))
            self.write(said("b1", at))
            self.assertEqual(self.keys(source, 9000), keys)

    def test_no_more_is_remembered_than_the_file_holds(self):
        source = muse.Muse()
        for turn in range(50):
            self.write(said(f"a{turn}", 100 + turn), said(f"a{turn + 1}", 101 + turn))
            list(source.scan(0))
        self.assertEqual((len(source.seen), len(source.held)), (2, 2))

    def test_what_was_said_while_the_app_was_closed_is_delivered_once(self):
        # Muse works on its maker's servers. The file catches up when the app is opened again, with the times of then.
        store, source = self.store(), muse.Muse()
        self.write(said("a1", 1000))
        self.collect(store, source, 2000, 1000)
        self.write(said("a1", 1000), said("a2", 1200))
        self.assertTrue(self.collect(store, source, 9000, 1000))
        self.assertFalse(self.collect(store, source, 9000, 1000))
        self.assertEqual([(note.key, note.unread) for note in store.items(MUSE)], [("m:a2", 1), ("m:a1", 1)])

    def test_it_is_kept_ready_until_the_history_could_be_written(self):
        store, source = self.store(), muse.Muse()
        self.write(said("a1", 1000))
        self.collect(store, source, 5000, 1000)
        self.write(said("a1", 1000), said("a2", 1200))
        locked = Mock(c=MagicMock(execute=store.c.execute))
        locked.c.__enter__.side_effect = sqlite3.OperationalError("database is locked")
        for clock in (5010, 5100):
            with patch("feeds.time.time", return_value=clock), self.assertRaises(sqlite3.OperationalError):
                feeds.Store.collect(locked, MUSE, source.scan, 1000)
        self.assertTrue(self.collect(store, source, 5200, 1000))
        self.assertEqual([note.key for note in store.items(MUSE)], ["m:a2", "m:a1"])

    def test_older_messages_that_come_into_the_file_are_not_new(self):
        source = muse.Muse()
        self.write(said("a5", 500))
        list(source.scan(5000))
        self.write(said("a4", 400), said("a5", 500))
        self.assertEqual(self.keys(source, 6000), [])

    def test_a_file_that_fills_in_later_announces_only_what_is_new(self):
        source = muse.Muse()
        store = self.store()
        self.write()
        self.collect(store, source, 9 * DAY, 9 * DAY)
        self.write(said("old", 7 * DAY), said("a1", 9 * DAY + 5))
        self.collect(store, source, 9 * DAY + 10, 9 * DAY)
        self.assertEqual([(note.key, note.unread) for note in store.items(MUSE)], [("m:a1", 1)])

    def test_a_file_caught_half_written_loses_nothing(self):
        source = muse.Muse()
        self.write(said("a1", 100))
        list(source.scan(0))
        path = self.write(said("a1", 100), said("a2", 200))
        whole = path.read_text("utf8")
        path.write_text(whole[:60], "utf8")
        with self.assertRaises(ValueError):
            list(source.scan(5000))
        path.write_text(whole, "utf8")
        self.assertEqual(self.keys(source, 5000), ["m:a2"])

    def test_the_first_connection_keeps_only_three_earlier_replies(self):
        store, source = self.store(), muse.Muse()
        self.write(*(said(f"a{at}", 1000 + at) for at in range(6)))
        self.assertTrue(self.collect(store, source, 5000, 5000))
        self.assertFalse(self.collect(store, source, 5000, 5000))
        self.assertFalse(self.collect(store, muse.Muse(), 6000, 5900), "nor does the next start bring in the others")
        self.assertEqual([(note.key, note.unread) for note in store.items(MUSE)], [("m:a5", 0), ("m:a4", 0), ("m:a3", 0)])


class Read(Kept):
    def held(self, *messages):
        store = self.store()
        self.write(*messages)
        self.collect(store, muse.Muse(), 150, 60)
        return store

    def unread(self, store):
        return [note.key for note in store.items(MUSE) if note.unread]

    def test_a_reply_is_read_once_the_user_wrote_after_it(self):
        store = self.held(said("a1", 100), said("a2", 120))
        self.assertFalse(Receipts().sync(store, MUSE))
        self.write(said("a1", 100), wrote("u1", 110), said("a2", 120))
        self.assertTrue(Receipts().sync(store, MUSE))
        self.assertEqual(self.unread(store), ["m:a2"])

    def test_what_the_user_adds_while_a_reply_is_being_written_does_not_make_it_read(self):
        store = self.held(said("a1", 100, ended=40), wrote("u1", 120))
        self.assertFalse(Receipts().sync(store, MUSE))
        self.write(said("a1", 100, ended=40), wrote("u1", 120), wrote("u2", 141))
        self.assertTrue(Receipts().sync(store, MUSE))

    def test_until_its_end_is_noted_a_reply_stays_unread(self):
        store = self.held(said("a1", 100, ended=None), wrote("u1", 120))
        self.assertFalse(Receipts().sync(store, MUSE))
        self.write(said("a1", 100, ended=5), wrote("u1", 120))
        self.assertTrue(Receipts().sync(store, MUSE))

    def test_a_reply_that_ended_at_the_very_moment_the_user_wrote_stays_unread(self):
        store = self.held(said("a1", 100), wrote("u1", 100))
        self.assertFalse(Receipts().sync(store, MUSE))

    def test_a_device_whose_clock_is_ahead_marks_nothing_that_came_after_its_words(self):
        store = self.held(said("a1", 100))
        self.write({**wrote("u1", 90), "clientSentAt": when(130)}, said("a1", 100))
        self.assertFalse(Receipts().sync(store, MUSE))

    def test_a_reply_that_has_left_the_file_is_read_once_the_user_wrote_after_it(self):
        store = self.held(said("a1", 100))
        self.write(wrote("u1", 120), said("a2", 130))
        self.assertTrue(Receipts().sync(store, MUSE))

    def test_a_message_that_no_person_is_known_to_have_sent_marks_nothing(self):
        store = self.held(said("a1", 100))
        self.write(said("a1", 100), said("u1", 110, role="user"), said("u2", 111, role="user", clientSentAt=5))
        self.assertFalse(Receipts().sync(store, MUSE))

    def test_one_written_before_the_reply_and_taken_in_after_it_marks_nothing(self):
        store = self.held(said("a1", 100))
        self.write(said("a1", 100), {**wrote("u1", 110), "clientSentAt": when(95)})
        self.assertFalse(Receipts().sync(store, MUSE))

    def test_a_time_in_the_future_or_a_missing_file_marks_nothing(self):
        store = self.held(said("a1", 100))
        path = self.write(said("a1", 100), wrote("u1", 10 ** 10))
        self.assertFalse(Receipts().sync(store, MUSE))
        path.unlink()
        self.assertFalse(Receipts().sync(store, MUSE))


if __name__ == "__main__":
    unittest.main()
