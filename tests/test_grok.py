"""Grok Bot notifications from a synthetic copy of the desktop app's bot list."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, Mock, patch

import feeds
import grok
from receipts import Receipts

ACCOUNT, SAVED_AS = "some.one+x@example|1", "some%2Eone%2Bx%40example%7C1"
SECOND, SECOND_SAVED_AS = "other@example|2", "other%40example%7C2"
# As long as the ids of those who sign in with Google. The names of their records do not fit into a file's name.
LONG, LONG_SAVED_AS = "google-oauth2|123456789012345678901", "google-oauth2%7C123456789012345678901"
BOT = "11111111-2222-4333-8444-555555555555"
OTHER = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"


def filed(name, text):
    """The file Grok Bot 1.15 keeps a record in, and what it writes there. A name that is too long goes into the first line, and the file is called by its digest."""
    def letters(data):
        return base64.b32encode(data).decode().rstrip("=").lower()
    file = letters(name.encode()) + ".blob"
    return (file, text) if len(file) <= 135 else (letters(hashlib.sha256(name.encode()).digest()) + ".kblob", json.dumps(name) + "\n" + text)


def bot(sid=BOT, message="t3s1", at=100, viewed=50, **changes):
    row = dict(id=sid, name="Helper", lastMessageId=message, lastActivityAt=at*1000, lastViewedAt=viewed*1000,
               hasUnread=viewed < at, lastEntry=dict(kind="text", text="**Done** with it"),
               notifyOnUpdatesEnabled=True, isHiddenFromSidebar=False, isRemovedFromSidebar=False)
    return {**row, **changes}


class GrokPanel(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        records = patch.object(grok, "RECORDS", self.root)
        records.start()
        self.addCleanup(records.stop)
        self.sign_in(ACCOUNT)

    def sign_in(self, account):
        """What Grok Bot saves when its user changes. None means signed out."""
        grok._record(grok.SLOT).write_text(json.dumps(dict(schemaVersion=1, value=account)), "utf8")

    def write(self, *rows, account=SAVED_AS, part="roster.last-roster"):
        file, text = filed(f"sand.client.slice.account.{account}.{part}", json.dumps(dict(schemaVersion=4, value=dict(rows=rows))))
        path = self.root / file
        path.write_text(text, "utf8")
        return path

    def store(self):
        store = feeds.Store(":memory:")
        self.addCleanup(store.c.close)
        return store


class GrokTests(GrokPanel):
    def test_a_bot_message_becomes_a_note_named_after_the_bot(self):
        self.write(bot())
        self.assertEqual(list(grok.Grok().scan(0)),
                         [feeds.Note(4, f"x:{BOT}:t3s1", BOT, "Helper", "Done with it", 100)])

    def test_own_messages_offers_and_muted_or_hidden_bots_stay_out(self):
        self.write(bot(message="t4u"), bot(message="t4ua1"), bot(message="usage-offer:weekly:17"),
                   bot(message=None), bot(notifyOnUpdatesEnabled=False), bot(isHiddenFromSidebar=True),
                   bot(isRemovedFromSidebar=True), bot(sid="../escape"), bot(OTHER, "tbs2"))
        self.assertEqual([n.key for n in grok.Grok().scan(0)], [f"x:{OTHER}:tbs2"])

    def test_a_message_without_text_still_notifies(self):
        self.write(bot(lastEntry=None), bot(OTHER, lastEntry=dict(kind="attachments")))
        self.assertEqual([n.body for n in grok.Grok().scan(0)], ["", ""])

    def test_records_have_the_file_names_grok_gives_them(self):
        # Computed with the rule inside Grok Bot 1.10.2.
        self.assertEqual(grok._record(grok.SLOT).name,
                         "onqw4zbomnwgszlooqxhg3djmnss4y3mnfsw45bnnvsxiyjomfrwg33vnz2c243mn52a.blob")
        self.write(bot()).rename(self.root / (
            "onqw4zbomnwgszlooqxhg3djmnss4yldmnxxk3tufzzw63lfeuzek33omust"
            "eqtyeu2dazlymfwxa3dfeu3ugmjoojxxg5dfoixgyyltoqwxe33torsxe.blob"))
        self.assertEqual([n.target for n in grok.Grok().scan(0)], [BOT])

    def test_a_team_has_its_own_list(self):
        source = grok.Grok()
        self.write(bot(), part="team.7.roster.last-roster")
        self.assertEqual([n.target for n in source.scan(0)], [BOT])
        # Opening another team later adds its bots, whose old messages aren't news.
        self.write(bot(OTHER, at=200, viewed=200), part="team.8.roster.last-roster")
        self.assertEqual(list(source.scan(5000)), [])
        self.assertEqual({row["id"] for row in grok.bots()}, {BOT, OTHER})

    def test_the_newest_list_wins_for_a_bot_in_several(self):
        for stamp, part in ((2000, "team.7.roster.last-roster"), (1000, "roster.last-roster")):
            os.utime(self.write(bot(message=f"t{stamp}s1"), part=part), (stamp, stamp))
        self.assertEqual([row["lastMessageId"] for row in grok.bots()], ["t2000s1"])

    def test_other_records_are_not_taken_for_a_list(self):
        self.write(bot())
        self.write(bot("x"), part="transcript.replicas." + BOT)
        self.write(bot("y"), account="evil." + SAVED_AS)
        (self.root / "not base32!.blob").write_text("{}")
        self.assertEqual([row["id"] for row in grok.bots()], [BOT])

    def test_a_list_whose_name_is_too_long_for_a_file_is_found_by_its_first_line(self):
        self.sign_in(LONG)
        # Both computed with the rule inside Grok Bot 1.15.0.
        self.assertEqual(self.write(bot(), account=LONG_SAVED_AS).name, "d236hhvwlvpvu4ftbwcdarereblgkg6lgoqrt64tfk3rqbljfrsa.kblob")
        self.assertEqual([n.key for n in grok.Grok().scan(0)], [f"x:{BOT}:t3s1"])
        self.assertEqual(self.write(bot(OTHER), account=LONG_SAVED_AS, part="team.7.roster.last-roster").name,
                         "lxuhk4a5znabtecrynsc2jn3j35sjgdekyhszbib2r6pzw77z7ka.kblob")
        self.assertEqual({row["id"] for row in grok.bots()}, {BOT, OTHER})

    def test_a_list_that_moves_to_such_a_file_announces_nothing_again(self):
        # What an update of Grok Bot does while the panel runs: it writes the new file, and then removes the old one.
        source = grok.Grok()
        self.sign_in(LONG)
        old = grok._record(f"sand.client.slice.account.{LONG_SAVED_AS}.roster.last-roster")
        old.write_text(json.dumps(dict(schemaVersion=3, value=dict(rows=[bot(at=6000)]))), "utf8")
        os.utime(old, (1000, 1000))
        self.assertEqual([n.key for n in source.scan(5000)], [f"x:{BOT}:t3s1"])
        self.write(bot(message="t4s1", at=7000), account=LONG_SAVED_AS)
        self.assertEqual([n.key for n in source.scan(6500)], [f"x:{BOT}:t4s1"], "of the two the newer one counts")
        old.unlink()
        self.assertEqual(list(source.scan(8000)), [])

    def test_of_a_record_that_is_no_list_only_the_name_is_read(self):
        self.sign_in(LONG)
        own = self.write(bot(), account=LONG_SAVED_AS)
        self.write(bot("x"), account=LONG_SAVED_AS, part="transcript.replicas." + BOT)
        self.write(bot("y"), account="evil." + LONG_SAVED_AS)
        self.write(bot("z"), account=LONG_SAVED_AS, part="roster.last-roster-of-old")
        named = sorted(path.name for path in self.root.glob("*.kblob"))
        read, begun = [], []

        def whole(path):
            read.append(path.name)
            with open(path, "rb") as file:
                return file.read()

        def begin(path, mode):
            begun.append(path.name)
            file = open(path, mode)
            self.addCleanup(file.close)
            # Of such a file nothing but its first line can be had.
            return MagicMock(__enter__=lambda _: Mock(spec=["readline"], readline=file.readline))

        with patch.object(Path, "read_bytes", whole), patch.object(Path, "open", begin):
            for _ in range(2):
                self.assertEqual([row["id"] for row in grok.bots()], [BOT])
        self.assertEqual(read, [grok._record(grok.SLOT).name, own.name] * 2)
        self.assertEqual(sorted(begun), named, "each once, for what a file is does not change")

    def test_a_file_that_is_gone_or_cannot_be_opened_does_not_stop_the_others(self):
        self.sign_in(LONG)
        self.write(bot(), account=LONG_SAVED_AS)
        (self.root / "folder.kblob").mkdir()
        if sys.platform != "win32":  # There it takes a right to make links that not every user has.
            os.symlink(self.root / "gone", self.root / "gone.kblob")
        self.assertEqual([row["id"] for row in grok.bots()], [BOT])

    def test_a_first_line_that_names_nothing_is_no_list(self):
        self.sign_in(LONG)
        self.write(bot(), account=LONG_SAVED_AS)
        for at, first in enumerate((b"", b"no name", b"5", b"[]", b'"\xff"', b"\x00\xff")):
            (self.root / f"{at}.kblob").write_bytes(first + b"\n{}")
        self.assertEqual([row["id"] for row in grok.bots()], [BOT])

    def test_only_the_signed_in_account_is_read(self):
        self.write(bot())
        self.write(bot(OTHER), account=SECOND_SAVED_AS)
        self.assertEqual([n.target for n in grok.Grok().scan(0)], [BOT])
        self.assertEqual(list(grok.viewed({BOT: [("mine", 1)], OTHER: [("theirs", 1)]})), ["mine"])
        self.sign_in(SECOND)
        self.assertEqual([n.target for n in grok.Grok().scan(0)], [OTHER])

    def test_nothing_is_read_after_signing_out(self):
        self.write(bot())
        self.sign_in(None)
        self.assertEqual(list(grok.Grok().scan(0)), [])
        self.assertEqual(list(grok.viewed({BOT: [("mine", 1)]})), [])
        self.assertFalse(grok.in_use())

    def test_switching_accounts_does_not_announce_old_messages(self):
        source = grok.Grok()
        self.write(bot())
        self.write(bot(OTHER, at=200, viewed=200), account=SECOND_SAVED_AS)
        list(source.scan(0))
        self.sign_in(SECOND)
        self.assertEqual(list(source.scan(5000)), [])
        self.write(bot(OTHER, "t4s1", at=300), account=SECOND_SAVED_AS)
        self.assertEqual([n.key for n in source.scan(5000)], [f"x:{OTHER}:t4s1"])
        # Coming back, only what arrived in the meantime counts.
        self.write(bot(), bot("quiet", at=90, viewed=90))
        self.sign_in(ACCOUNT)
        self.assertEqual(list(source.scan(5000)), [])
        self.write(bot(message="t5s1", at=400), bot("quiet", at=90, viewed=90))
        self.assertEqual([n.key for n in source.scan(5000)], [f"x:{BOT}:t5s1"])

    def test_a_list_that_fills_in_later_does_not_announce_old_messages(self):
        source = grok.Grok()
        for rows in ([], [bot(message=None)], [bot(at=200, viewed=200)]):
            self.write(*rows)
            self.assertEqual(list(source.scan(5000)), [])

    def test_an_unknown_account_is_a_read_error(self):
        self.write(bot())
        for saved in ("", 5, {}):
            self.sign_in(saved)
            with self.assertRaises(ValueError):
                list(grok.Grok().scan(0))
            self.assertFalse(grok.in_use())
        grok._record(grok.SLOT).unlink()
        with self.assertRaises(FileNotFoundError):
            list(grok.Grok().scan(0))
        self.assertFalse(grok.in_use())

    def test_tracking_stays_at_one_message_per_bot(self):
        source = grok.Grok()
        for turn in range(50):
            self.write(bot(message=f"t{turn}s1", at=100 + turn), bot(OTHER, f"t{turn}s1", at=100 + turn))
            list(source.scan(0))
        self.assertEqual(len(source.seen), 2)

    def test_an_older_message_left_by_a_deletion_is_not_new(self):
        source = grok.Grok()
        self.write(bot(message="t4s1", at=200))
        list(source.scan(0))
        self.write(bot(message="t3s1", at=100))
        self.assertEqual(list(source.scan(5000)), [])

    def test_a_missing_or_changed_list_is_a_read_error(self):
        with self.assertRaises(FileNotFoundError):
            list(grok.Grok().scan(0))
        path = self.write()
        path.write_text('{"schemaVersion":5,"value":{}}')
        with self.assertRaises(KeyError):
            list(grok.Grok().scan(0))
        path.write_text('{"schemaVersion":4,"val')
        with self.assertRaises(ValueError):
            list(grok.Grok().scan(0))

    def test_first_scan_reaches_back_one_day_for_unread_messages_only(self):
        day = 86400
        self.write(bot(at=9*day, viewed=9*day), bot(OTHER, at=9*day, viewed=1), bot("older", at=8*day, viewed=1))
        self.assertEqual([n.target for n in grok.Grok().scan(9.5*day)], [OTHER])

    def test_unmuting_or_returning_bots_do_not_repeat_old_messages(self):
        source = grok.Grok()
        self.write(bot(notifyOnUpdatesEnabled=False), bot(OTHER))
        with patch("grok.time.time", return_value=1000):
            self.assertEqual([n.target for n in source.scan(0)], [OTHER])
        for rows in ([], [bot(), bot(OTHER)]):
            self.write(*rows)
            with patch("grok.time.time", return_value=2000):
                self.assertEqual(list(source.scan(1900)), [])

    def test_a_message_that_arrived_while_muted_stays_silent_after_unmuting(self):
        # The second scan still reaches back to a time before the message.
        for muted in (dict(notifyOnUpdatesEnabled=False), dict(isHiddenFromSidebar=True)):
            for earlier in ([], [bot(message="t2s1", at=90)]):
                source = grok.Grok()
                self.write(*earlier)
                list(source.scan(0))
                self.write(bot(**muted))
                self.assertEqual(list(source.scan(0)), [])
                self.write(bot())
                self.assertEqual(list(source.scan(0)), [])
                self.write(bot(message="t4s1", at=110))
                self.assertEqual([n.key for n in source.scan(0)], [f"x:{BOT}:t4s1"])

    def test_one_damaged_row_does_not_hide_the_others(self):
        self.write("text", {}, bot(message=7), bot(lastActivityAt=None), bot(OTHER))
        self.assertEqual([n.target for n in grok.Grok().scan(0)], [OTHER])
        self.write({"renamed": 1})
        with self.assertRaises(ValueError):
            list(grok.Grok().scan(0))

    def test_first_connection_keeps_only_three_earlier_messages(self):
        store, source = self.store(), grok.Grok()
        self.write(*(bot(f"bot{i}", at=1000+i) for i in range(6)))
        with patch("feeds.time.time", return_value=5000):
            self.assertTrue(store.collect(4, source.scan, 5000))
            self.assertFalse(store.collect(4, source.scan, 5000))
        self.assertEqual([(n.target, n.unread) for n in store.items(4)], [("bot5", 0), ("bot4", 0), ("bot3", 0)])

    def test_a_message_survives_a_failed_database_write(self):
        store, source = self.store(), grok.Grok()
        self.write(bot(at=100))
        with patch("feeds.time.time", return_value=150):
            store.collect(4, source.scan, 60)
        self.write(bot(message="t4s1", at=160))
        locked = Mock(c=MagicMock(execute=store.c.execute))
        locked.c.__enter__.side_effect = sqlite3.OperationalError("database is locked")
        with patch("feeds.time.time", return_value=170):
            with self.assertRaises(sqlite3.OperationalError):
                feeds.Store.collect(locked, 4, source.scan, 60)
            self.assertTrue(store.collect(4, source.scan, 60))

    def test_an_older_unread_message_of_a_new_bot_survives_failed_writes(self):
        store, source = self.store(), grok.Grok()
        self.write(bot(at=1000, viewed=1000))
        with patch("feeds.time.time", return_value=5000):
            store.collect(4, source.scan, 1000)
        self.write(bot(at=1000, viewed=1000), bot(OTHER, at=2000, viewed=1))
        locked = Mock(c=MagicMock(execute=store.c.execute))
        locked.c.__enter__.side_effect = sqlite3.OperationalError("database is locked")
        for clock in (5010, 5100):
            with patch("feeds.time.time", return_value=clock), patch("grok.time.time", return_value=clock):
                with self.assertRaises(sqlite3.OperationalError):
                    feeds.Store.collect(locked, 4, source.scan, 1000)
        with patch("feeds.time.time", return_value=5200), patch("grok.time.time", return_value=5200):
            self.assertTrue(store.collect(4, source.scan, 1000))
        self.assertEqual([n.target for n in store.items(4)], [OTHER, BOT])

    def test_a_message_that_syncs_late_is_delivered_once(self):
        # Bots work on Grok's servers. After the app was closed, its list catches up with older times.
        store, source = self.store(), grok.Grok()
        self.write(bot(at=1000, viewed=1000))
        with patch("feeds.time.time", return_value=2000):
            store.collect(4, source.scan, 1000)
        self.write(bot(message="t4s1", at=1200, viewed=1000))
        with patch("feeds.time.time", return_value=9000):
            self.assertTrue(store.collect(4, source.scan, 1000))
            self.assertFalse(store.collect(4, source.scan, 1000))
        self.assertEqual([(n.key, n.unread) for n in store.items(4)],
                         [(f"x:{BOT}:t4s1", 1), (f"x:{BOT}:t3s1", 1)])

    def test_a_failed_scan_does_not_lose_the_message(self):
        source = grok.Grok()
        self.write(bot())
        list(source.scan(0))
        path = self.write(bot(message="t4s1", at=200))
        complete = path.read_text("utf8")
        path.write_text(complete[:40], "utf8")
        with self.assertRaises(ValueError):
            list(source.scan(5000))
        path.write_text(complete, "utf8")
        self.assertEqual([n.key for n in source.scan(5000)], [f"x:{BOT}:t4s1"])

    def test_viewing_a_bot_marks_only_its_seen_messages_read(self):
        store, source = self.store(), grok.Grok()
        self.write(bot(), bot(OTHER))
        with patch("feeds.time.time", return_value=150):
            store.collect(4, source.scan, 60)
        receipts = Receipts()
        self.assertFalse(receipts.sync(store, 4))
        self.write(bot(viewed=100), bot(OTHER))
        self.assertTrue(receipts.sync(store, 4))
        self.assertEqual([n.target for n in store.items(4) if n.unread], [OTHER])

    def test_a_view_time_in_the_future_or_missing_list_marks_nothing(self):
        store = self.store()
        self.write(bot())
        with patch("feeds.time.time", return_value=150):
            store.collect(4, grok.Grok().scan, 60)
        path = self.write(bot(viewed=10**11))
        self.assertFalse(Receipts().sync(store, 4))
        path.unlink()
        self.assertFalse(Receipts().sync(store, 4))


if __name__ == "__main__":
    unittest.main()
