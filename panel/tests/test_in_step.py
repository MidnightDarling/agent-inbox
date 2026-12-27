"""A panel that is already running goes by what another panel on the same folder writes into the settings: from its next
look on, without a write of its own and without a restart."""
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service
from at_work import Nobody
from test_first_keeping import AG, Keeping

AG_AT, HERMES_AT = service.IDS.index("ag"), service.IDS.index("hermes")
HERMES = service.feeds.NAMES[HERMES_AT]


class Running(Keeping):
    """Two panels on a folder where Antigravity is connected and may ask its vendor. `mine` is the one that is looked at."""

    def setUp(self):
        super().setUp()
        self.saved(visible=[AG, HERMES], usage_allowed=[AG], sync_reads=False, volume=55)
        self.other, self.mine = self.panel(), self.panel()
        self.store = self.mine.store()
        self.addCleanup(self.store.c.close)
        self.called = []

    def look(self, during=lambda: None):
        """One look of `mine`. Answers which apps were read and how often the vendor's answer was wanted; `during` runs while Hermes is read."""
        self.called.clear()
        self.wanted.clear()

        def reader(app):
            def read(since):
                self.called.append(app)
                if app == HERMES_AT:
                    during()
                return ()
            return read
        self.mine.scan(self.store, tuple(reader(app) for app in range(len(service.IDS))), None, None)
        return list(self.called), len(self.wanted)

    def disconnect(self):
        self.other.save({"hidden": {"ag": True}})


class NextLook(Running):
    def test_an_app_the_other_panel_disconnected_is_neither_read_nor_asked_from_the_next_look_on(self):
        self.assertEqual(self.look(), ([AG_AT, HERMES_AT], 1))
        self.disconnect()
        self.assertEqual(self.look(), ([HERMES_AT], 0))

    def test_an_app_disconnected_while_a_look_is_under_way_is_not_asked_at_its_end(self):
        self.assertEqual(self.look(during=self.disconnect), ([AG_AT, HERMES_AT], 0))

    def test_an_app_connected_and_allowed_while_a_look_is_under_way_is_read_and_asked_from_the_next_one_on(self):
        self.disconnect()

        def connect():
            self.other.save({"hidden": {"ag": False}})
            self.other.allow("ag")
        self.assertEqual(self.look(during=connect), ([HERMES_AT], 0))
        self.assertEqual(self.look(), ([AG_AT, HERMES_AT], 1))

    def test_an_app_disconnected_while_the_figures_on_this_computer_are_read_is_not_asked_after_them(self):
        def figures():
            self.disconnect()
            return ()
        for look in (lambda: self.look(), lambda: self.mine.snapshot()):
            self.other.save({"hidden": {"ag": False}})
            self.other.allow("ag")
            self.mine.follow()
            self.mine._figures = {HERMES_AT: figures}
            look()
            self.assertEqual(self.wanted, [])

    def test_the_page_is_handed_what_the_other_panel_decided_and_no_vendor_is_asked_for_it(self):
        self.disconnect()
        shown = self.mine.snapshot()
        self.assertEqual((shown["settings"]["hidden"]["ag"], shown["usage"], self.wanted), (True, {}, []))

    def test_an_app_that_could_not_be_allowed_because_it_is_disconnected_is_not_read_any_more_either(self):
        self.disconnect()
        with self.assertRaises(ValueError):
            self.mine.allow("ag")
        self.assertEqual(self.look(), ([HERMES_AT], 0))

    def test_an_app_the_other_panel_connected_is_read_and_is_not_asked_without_leave(self):
        self.disconnect()
        self.look()
        self.other.save({"hidden": {"ag": False}})
        self.assertEqual(self.look(), ([AG_AT, HERMES_AT], 0))

    def test_a_reply_that_comes_between_the_two_panels_looks_at_a_new_connection_stays_unread(self):
        said = []
        readers = tuple((lambda since: iter(said)) if app == HERMES_AT else (lambda since: ()) for app in range(len(service.IDS)))
        looks = [lambda panel=panel: panel.scan(self.store, readers, None, None) for panel in (self.other, self.mine)]
        for order in (looks, looks[::-1]):
            with self.subTest(first="other" if order is looks else "mine"):
                self.other.save({"hidden": {"hermes": True}})
                for look in looks:
                    look()
                missed = service.feeds.Note(HERMES_AT, f"missed{len(said)}", "target", "title", "body", time.time())
                said.append(missed)
                self.other.save({"hidden": {"hermes": False}})
                order[0]()
                new = service.feeds.Note(HERMES_AT, f"new{len(said)}", "target", "title", "body", time.time())
                said.append(new)
                order[1]()
                unread = {note.key: bool(note.unread) for note in self.store.items(HERMES_AT)}
                self.assertEqual((unread[missed.key], unread[new.key]), (False, True))

    def test_so_it_does_when_the_settings_could_not_be_read_at_the_look_between(self):
        said = []
        readers = tuple((lambda since: iter(said)) if app == HERMES_AT else (lambda since: ()) for app in range(len(service.IDS)))
        self.other.save({"hidden": {"hermes": True}})
        for panel in (self.other, self.mine):
            panel.scan(self.store, readers, None, None)
        self.other.save({"hidden": {"hermes": False}})
        self.other.scan(self.store, readers, None, None)
        with self.unreadable(), self.assertLogs(level="WARNING"):
            self.mine.scan(self.store, readers, None, None)
        said.append(service.feeds.Note(HERMES_AT, "new", "target", "title", "body", time.time()))
        self.mine.scan(self.store, readers, None, None)
        self.assertEqual([bool(note.unread) for note in self.store.items(HERMES_AT)], [True])


class NotReadable(Running):
    """The last known settings stand for what is read and shown. Leave to ask a vendor may have been taken back, so none is asked."""

    def test_settings_that_cannot_be_read_just_then_do_not_count_as_empty_and_are_written_down_once(self):
        with self.unreadable(), self.assertLogs(level="WARNING") as logs:
            self.assertEqual([self.look(), self.look()], [([AG_AT, HERMES_AT], 0)] * 2)
        self.assertEqual(len(logs.output), 1)
        self.assertIn("PermissionError", logs.output[0])
        self.disconnect()
        with self.assertNoLogs(level="WARNING"):
            self.assertEqual(self.look(), ([HERMES_AT], 0), "once they can be read again they are gone by")
        with self.unreadable(), self.assertLogs(level="WARNING"):
            self.look()

    def test_a_file_that_holds_no_settings_just_then_leaves_the_last_known_ones(self):
        for text in ("", '{"visible": [', "[]", "\x00"):
            with self.subTest(text=text), self.assertLogs(level="WARNING"):
                (self.folder / "panel.json").write_text(text, "utf8")
                self.assertEqual(self.look(), ([AG_AT, HERMES_AT], 0))
                self.assertEqual((self.mine.snapshot()["settings"]["hidden"]["ag"], self.wanted), (False, []))
                self.saved(visible=[AG, HERMES], usage_allowed=[AG], sync_reads=False)
                self.assertEqual(self.look(), ([AG_AT, HERMES_AT], 1), "leave that still stands is used again")

    def test_settings_that_cannot_be_read_any_more_at_the_end_of_a_look_ask_no_vendor(self):
        refused = self.unreadable()
        self.addCleanup(refused.stop)
        with self.assertLogs(level="WARNING"):
            self.assertEqual(self.look(during=refused.start), ([AG_AT, HERMES_AT], 0))

    def test_leave_that_could_be_read_again_by_the_end_of_a_look_is_used(self):
        refused = self.unreadable()
        refused.start()
        with self.assertLogs(level="WARNING"):
            self.assertEqual(self.look(during=refused.stop), ([AG_AT, HERMES_AT], 1))

    def test_a_file_that_is_gone_leaves_the_last_known_ones_and_holds_nothing_that_was_missed(self):
        (self.folder / "panel.json").unlink()
        self.assertEqual(self.look(), ([AG_AT, HERMES_AT], 1))

    def test_leaving_the_first_run_over_such_a_file_leaves_them_too_and_the_panel_follows(self):
        (self.folder / "panel.json").write_text('{"visible": [', "utf8")
        with self.assertLogs(level="WARNING"):
            self.assertTrue(self.bridge(self.mine).done())
        self.assertEqual(self.mine.prefs()["visible"], [AG, HERMES])


class Watching(Running):
    """The watch with nothing to read: each step of `steps` runs after one look, then the watch ends."""

    def watch(self, *steps):
        pushes, left = [], list(steps)

        def wait(_):
            if not left:
                self.mine.stopped.set()
            else:
                left.pop(0)()
        stopped = self.mine.stopped
        self.enterContext(patch.object(service, "readers", lambda: (lambda since: (),) * len(service.IDS)))
        self.enterContext(patch.object(stopped, "wait", wait))
        self.mine.watch(pushes.append)
        self.pushes = pushes
        return [push["settings"] for push in pushes]

    def test_who_is_at_work_on_the_computer_the_tests_run_on_is_not_looked_at(self):
        self.watch(lambda: None)
        self.assertEqual({app: type(follower) for app, follower in self.mine._followers.items()}, {AG_AT: Nobody, HERMES_AT: Nobody})

    def test_any_setting_the_page_shows_is_handed_over_when_the_other_panel_changed_it(self):
        changes = [{"volume": 20}, {"language": "de"}, {"motion": "rich"}, {"tones": {"hermes": "drum"}}, {"wake": False}, {"sound": False},
                   {"sync": True}, {"hideRead": True}, {"hidden": {"ag": True}}, {"perch": False}]
        shown = self.watch(*(lambda change=change: self.other.save(change) for change in changes))
        self.assertEqual(len(shown), 1 + len(changes))
        self.assertEqual((shown[1]["volume"], shown[2]["language"], shown[-1]["hidden"]["ag"]), (20, "de", True))
        self.assertEqual([settings["hideRead"] for settings in (shown[0], shown[-1])], [False, True])
        self.assertEqual([settings["perch"] for settings in (shown[0], shown[-2], shown[-1])], [True, True, False])

    def test_a_setting_the_other_panel_puts_back_before_the_next_look_is_handed_over_all_the_same(self):
        def there_and_back():
            self.assertTrue(self.mine.save({"hidden": {"hermes": True}})["hidden"]["hermes"])
            self.other.save({"hidden": {"hermes": False}})
        shown = self.watch(there_and_back, lambda: None, lambda: None)
        self.assertEqual([settings["hidden"]["hermes"] for settings in shown], [False, False], "the page was last told it is disconnected")

    def test_an_app_connected_on_the_page_brings_the_replies_kept_from_before(self):
        with self.store.c:
            self.store.c.execute("insert into notes values(?,?,?,?,?,?,?)", (HERMES_AT, "k", "target", "title", "body", 1, 0))
        self.watch(lambda: self.mine.save({"hidden": {"hermes": True}}), lambda: self.mine.save({"hidden": {"hermes": False}}))
        self.assertEqual([len(push["replies"]) for push in self.pushes], [1, 0, 1], "the answer to the save told the page of the setting only")

    def test_what_the_other_panel_connected_is_handed_over_also_when_this_one_only_pins_its_window(self):
        self.disconnect()

        def pin():
            self.other.save({"hidden": {"ag": False}})
            self.mine.remember("pinned", False)
        self.assertEqual([settings["hidden"]["ag"] for settings in self.watch(pin, lambda: None)], [True, False])

    def test_an_app_connected_again_after_the_page_was_loaded_without_it_brings_its_replies_at_the_next_look(self):
        with self.store.c:
            self.store.c.execute("insert into notes values(?,?,?,?,?,?,?)", (HERMES_AT, "k", "target", "title", "body", 1, 1))

        def between_two_looks():
            self.other.save({"hidden": {"hermes": True}})
            self.assertEqual(self.mine.snapshot()["replies"], [], "the page is loaded again while Hermes is disconnected")
            self.assertFalse(self.mine.save({"hidden": {"hermes": False}})["hidden"]["hermes"])
        self.watch(between_two_looks, lambda: None, lambda: None)
        self.assertEqual([len(push["replies"]) for push in self.pushes], [1, 1], "handed over once more, and then no more")

    def test_so_is_one_that_is_put_back_after_the_page_was_loaded_again(self):
        def there_and_back():
            self.other.save({"volume": 20})
            self.mine.snapshot()
            self.other.save({"volume": 55})
        self.assertEqual([settings["volume"] for settings in self.watch(there_and_back, lambda: None)], [55, 55])

    def test_what_the_page_does_not_show_and_what_did_not_change_hand_nothing_over(self):
        shown = self.watch(lambda: None, lambda: self.other.remember("pinned", False), lambda: self.other.save({"volume": 55}))
        self.assertEqual(len(shown), 1)

    def test_settings_that_cannot_be_read_do_not_end_the_watch(self):
        refused = self.unreadable()
        with self.assertLogs(level="WARNING") as logs:
            shown = self.watch(refused.start, lambda: None, refused.stop, self.disconnect)
        self.assertEqual([settings["hidden"]["ag"] for settings in shown], [False, False, False, True], "the usage goes, comes back, and then the app goes")
        self.assertEqual(len(logs.output), 1)


class Numbered(Running):
    """Every set of settings handed to the page has a number, so that the page can tell an older one that arrives late."""

    def test_a_snapshot_made_before_a_save_has_a_lower_number_than_the_saves_answer(self):
        before = self.mine.snapshot()["settings"]
        kept = self.mine.save({"volume": 20})
        self.assertLess(before["revision"], kept["revision"])
        self.assertEqual(self.mine.snapshot()["settings"], kept)

    def test_what_the_other_panel_wrote_raises_it_and_a_look_at_the_same_settings_does_not(self):
        first = self.mine.snapshot()["settings"]
        self.look()
        self.assertEqual(self.mine.snapshot()["settings"], first)
        self.other.save({"volume": 20})
        self.assertLess(first["revision"], self.mine.snapshot()["settings"]["revision"])


if __name__ == "__main__":
    unittest.main()
