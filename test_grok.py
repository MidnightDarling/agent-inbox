"""Grok Bot notifications from a synthetic copy of the desktop app's bot list."""
import base64
import json
from pathlib import Path
import runpy
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, Mock, patch

import feeds
import grok
from receipts import Receipts

ACCOUNT = "sand.client.slice.account.someone%40example|1"
BOT = "11111111-2222-4333-8444-555555555555"
OTHER = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"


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

    def write(self, *rows, account=ACCOUNT, part="roster.last-roster"):
        name = base64.b32encode(f"{account}.{part}".encode()).decode().rstrip("=").lower()
        path = self.root / (name + ".blob")
        path.write_text(json.dumps(dict(schemaVersion=4, value=dict(rows=rows))), "utf8")
        return path

    def store(self):
        store = feeds.Store(":memory:")
        self.addCleanup(store.c.close)
        return store

    def panel(self, **saved):
        from PySide6.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication(["AgentInboxTest", "-platform", "offscreen"])
        ns = runpy.run_path(str(Path(__file__).with_name("inbox.pyw")))
        (self.root / "settings.json").write_text(json.dumps(saved))
        with patch.dict(ns["Panel"].__init__.__globals__, DIR=self.root, PREF=self.root / "settings.json",
                        HERMES_DB=self.root / "none", paths=lambda: [None]*len(feeds.NAMES)), \
                patch("alerts.Player"), patch.object(ns["QSystemTrayIcon"], "show"):
            return ns["Panel"](self.store(), ns["Monitor"]())


class GrokTests(GrokPanel):
    def test_a_bot_message_becomes_a_note_named_after_the_bot(self):
        self.write(bot())
        self.assertEqual(list(grok.Grok().scan(0)),
                         [feeds.Note(6, f"x:{BOT}:t3s1", BOT, "Helper", "Done with it", 100)])

    def test_own_messages_offers_and_muted_or_hidden_bots_stay_out(self):
        self.write(bot(message="t4u"), bot(message="t4ua1"), bot(message="usage-offer:weekly:17"),
                   bot(message=None), bot(notifyOnUpdatesEnabled=False), bot(isHiddenFromSidebar=True),
                   bot(isRemovedFromSidebar=True), bot(sid="../escape"), bot(OTHER, "tbs2"))
        self.assertEqual([n.key for n in grok.Grok().scan(0)], [f"x:{OTHER}:tbs2"])

    def test_a_message_without_text_still_notifies(self):
        self.write(bot(lastEntry=None), bot(OTHER, lastEntry=dict(kind="attachments")))
        self.assertEqual([n.body for n in grok.Grok().scan(0)], ["", ""])

    def test_every_signed_in_account_is_read_and_other_records_are_not(self):
        self.write(bot())
        self.write(bot(OTHER), account=ACCOUNT + "2")
        self.write(bot("x"), part="transcript.replicas." + BOT)
        (self.root / "not base32!.blob").write_text("{}")
        self.assertEqual({n.target for n in grok.Grok().scan(0)}, {BOT, OTHER})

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
            self.assertTrue(store.collect(6, source.scan, 5000))
            self.assertFalse(store.collect(6, source.scan, 5000))
        self.assertEqual([(n.target, n.unread) for n in store.items(6)], [("bot5", 0), ("bot4", 0), ("bot3", 0)])

    def test_a_message_survives_a_failed_database_write(self):
        store, source = self.store(), grok.Grok()
        self.write(bot(at=100))
        with patch("feeds.time.time", return_value=150):
            store.collect(6, source.scan, 60)
        self.write(bot(message="t4s1", at=160))
        locked = Mock(c=MagicMock(execute=store.c.execute))
        locked.c.__enter__.side_effect = sqlite3.OperationalError("database is locked")
        with patch("feeds.time.time", return_value=170):
            with self.assertRaises(sqlite3.OperationalError):
                feeds.Store.collect(locked, 6, source.scan, 60)
            self.assertTrue(store.collect(6, source.scan, 60))

    def test_a_message_that_syncs_late_is_delivered_once(self):
        # Bots work on Grok's servers. After the app was closed, its list catches up with older times.
        store, source = self.store(), grok.Grok()
        self.write(bot(at=1000, viewed=1000))
        with patch("feeds.time.time", return_value=2000):
            store.collect(6, source.scan, 1000)
        self.write(bot(message="t4s1", at=1200, viewed=1000))
        with patch("feeds.time.time", return_value=9000):
            self.assertTrue(store.collect(6, source.scan, 1000))
            self.assertFalse(store.collect(6, source.scan, 1000))
        self.assertEqual([(n.key, n.unread) for n in store.items(6)],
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
            store.collect(6, source.scan, 60)
        receipts = Receipts()
        self.assertFalse(receipts.sync(store, 6))
        self.write(bot(viewed=100), bot(OTHER))
        self.assertTrue(receipts.sync(store, 6))
        self.assertEqual([n.target for n in store.items(6) if n.unread], [OTHER])

    def test_a_view_time_in_the_future_or_missing_list_marks_nothing(self):
        store = self.store()
        self.write(bot())
        with patch("feeds.time.time", return_value=150):
            store.collect(6, grok.Grok().scan, 60)
        path = self.write(bot(viewed=10**11))
        self.assertFalse(Receipts().sync(store, 6))
        path.unlink()
        self.assertFalse(Receipts().sync(store, 6))


    def test_upgrading_shows_grok_once_and_only_when_it_is_in_use(self):
        before = dict(visible=["GPT"], tones=["wood"]*6)
        self.assertEqual(self.panel(**before).visible_ids, [0])
        self.write(bot())
        self.assertEqual(self.panel(**before).visible_ids, [0, 6])
        self.assertEqual(self.panel(**{**before, "tones": ["wood"]*5}).visible_ids, [0, 6])
        # Seven saved tones mean the choice was made with Grok in the list.
        self.assertEqual(self.panel(visible=["GPT"], tones=["wood"]*7).visible_ids, [0])

    def test_seven_apps_fit_both_layouts(self):
        panel = self.panel(compact=True)
        self.assertFalse(panel.grab().isNull())
        tiles = [rect for rect, key, _ in panel.hits if isinstance(key, tuple) and key[0] == "agent"]
        self.assertEqual(len(tiles), 7)
        self.assertGreater(tiles[0].left(), 0)
        self.assertEqual(tiles[0].left(), panel.width()-1-tiles[-1].right())
        self.assertGreaterEqual(min(tile.width() for tile in tiles), 42)
        panel.layout_change(3, persist=False)
        self.assertFalse(panel.grab().isNull())
        groups = [rect for rect, key, _ in panel.hits if isinstance(key, tuple) and key[0] == "agent"]
        self.assertEqual(len(groups), 7)
        self.assertTrue(all(panel.rect().contains(group) for group in groups))

    def test_the_panel_polls_grok(self):
        self.write(bot(at=time.time()))
        ns = runpy.run_path(str(Path(__file__).with_name("inbox.pyw")))
        monitor = ns["Monitor"]()
        monitor.sync_reads = False
        monitor.stop = threading.Event()
        monitor.scanned.connect(lambda app, changed, error: results.update({app: (changed, error)}))
        results, missing = {}, Mock(side_effect=FileNotFoundError())
        others = dict(gpt=missing, antigravity=missing, zcode=missing, hermes=missing,
                      Claude=Mock(return_value=Mock(scan=missing)), Kimi=Mock(return_value=Mock(scan=missing)),
                      Questions=Mock(return_value=Mock(poll=Mock(return_value=False))))
        with patch.dict(monitor.run.__globals__, DATA=self.root / "inbox.sqlite", **others), \
                patch.object(monitor.stop, "wait", side_effect=lambda seconds: monitor.stop.set()), \
                patch("logging.warning"):
            monitor.run()
        self.assertEqual(results.pop(6), (True, ""))
        self.assertEqual(results, {app: (False, "FileNotFoundError") for app in range(6)})


if __name__ == "__main__":
    unittest.main()
