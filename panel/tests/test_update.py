"""Whether a newer Howlbox is out: when it is looked up, what is asked, what is kept of it and what the page is told.
No test here reaches the network: where an address leads is made up."""
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app
import service  # first: it puts the modules the panel shares with the old one on the path
import panel_update as update
from test_service import Quiet

THERE = "https://github.com/MidnightDarling/agent-inbox/releases/tag/v"
START = 1_800_000_000


class Made(unittest.TestCase):
    """A folder, a clock and a release page that are all made up. `leads` is where the page leads, or the error it ends in."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.now, self.asked, self.leads = START, [], THERE + "1.1.0"

    def reach(self, address):
        self.asked.append(address)
        if isinstance(self.leads, Exception):
            raise self.leads
        return self.leads

    def updates(self, ours="1.0.0"):
        return update.Updates(self.folder, reach=self.reach, clock=lambda: self.now, ours=ours, aside=lambda job: job())

    def running(self):
        """One that has run for a day already: its next daily look is due."""
        subject = self.updates()
        subject.daily(True)
        self.now += update.DAY
        return subject

    def kept(self):
        return json.loads((self.folder / update.FILE).read_text("utf8"))


class Numbers(unittest.TestCase):
    def test_the_version_is_read_from_the_address_of_a_release_and_from_nothing_else(self):
        self.assertEqual(update.number(THERE + "1.10.0"), "1.10.0")
        # The repository may be renamed: GitHub then leads on to the new name.
        self.assertEqual(update.number("https://github.com/MidnightDarling/howlbox/releases/tag/v2.0.1"), "2.0.1")
        for other in ("https://github.com/MidnightDarling/agent-inbox/releases", update.PAGE, THERE + "1.1.0-rc.1", THERE + "1.1",
                      THERE + "1.1.0/more", THERE + "1.1.0\n", THERE + "1.1.99999", THERE + "1.1.٣", "http" + (THERE + "1.1.0")[5:],
                      "https://github.com.example.com/MidnightDarling/agent-inbox/releases/tag/v1.1.0",
                      "https://github.com/somebody/agent-inbox/releases/tag/v1.1.0", "", None):
            with self.subTest(other):
                self.assertIsNone(update.number(other))

    def test_versions_are_compared_by_their_numbers_and_not_as_text(self):
        self.assertTrue(update.newer("1.10.0", "1.9.9"))
        self.assertTrue(update.newer("2.0.0", "1.99.99"))
        for other in ("1.10.0", "1.10.1", "2.0.0"):
            self.assertFalse(update.newer("1.10.0", other), other)


class Daily(Made):
    def test_the_first_start_asks_nothing_and_the_first_look_is_a_day_away(self):
        subject = self.updates()
        subject.daily(True)
        self.now += update.DAY - 1
        subject.daily(True)
        self.assertEqual(self.asked, [], "someone who has just come has a day to switch it off")
        self.now += 1
        subject.daily(True)
        self.assertEqual(self.asked, [update.PAGE])

    def test_it_looks_once_a_day_however_often_it_is_asked_and_the_panel_started(self):
        subject = self.running()
        for _ in range(3):
            subject.daily(True)
            self.updates().daily(True)
        self.assertEqual(self.asked, [update.PAGE])
        self.now += update.DAY
        self.updates().daily(True)
        self.assertEqual(self.asked, [update.PAGE] * 2)

    def test_two_panels_on_one_folder_look_once_between_them_and_both_learn_of_it(self):
        mine, other = self.running(), self.updates()
        mine.daily(True)
        self.assertTrue(other.daily(True), "what the other one found is news here too")
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(other.told()["version"], "1.1.0")

    def test_switched_off_it_never_looks(self):
        subject = self.running()
        for _ in range(5):
            self.assertFalse(subject.daily(False))
            self.now += update.DAY
        self.assertEqual(self.asked, [])

    def test_a_look_that_finds_a_newer_version_is_a_change_and_only_once(self):
        subject = self.running()
        self.assertTrue(subject.daily(True))
        self.assertFalse(subject.daily(True))
        self.now += update.DAY
        self.assertFalse(subject.daily(True), "the same version once more is no news")

    def test_without_a_connection_it_tries_again_after_an_hour_and_keeps_what_it_knew(self):
        subject = self.running()
        subject.daily(True)
        self.now += update.DAY
        self.leads = OSError("offline")
        with self.assertLogs(level="WARNING") as said:
            subject.daily(True)
            self.now += update.HOUR
            subject.daily(True)
        self.assertEqual(len(said.output), 1, "the same trouble is written down once")
        self.assertEqual(len(self.asked), 3)
        self.assertEqual(subject.told()["version"], "1.1.0")
        self.now += update.HOUR - 1
        subject.daily(True)
        self.assertEqual(len(self.asked), 3)

    def test_whatever_else_goes_wrong_while_asking_ends_only_that_look(self):
        subject = self.running()
        self.leads = RuntimeError("anything")
        with self.assertLogs(level="WARNING"):
            subject.daily(True)
        self.leads = THERE + "1.1.0"
        self.now += update.HOUR
        self.assertTrue(subject.daily(True))

    def test_an_answer_that_names_no_release_is_still_that_days_look_and_forgets_nothing(self):
        # GitHub answers so when it is too busy, or when something is wrong with the page.
        subject = self.running()
        subject.daily(True)
        self.now += update.DAY
        self.leads = update.PAGE
        with self.assertLogs(level="WARNING") as said:
            subject.daily(True)
            self.now += update.DAY - 1
            subject.daily(True)
            self.now += 1
            subject.daily(True)
        self.assertEqual(len(self.asked), 3)
        self.assertEqual(len(said.output), 1)
        self.assertEqual(subject.told()["version"], "1.1.0")

    def test_an_answer_that_names_no_release_takes_nothing_from_what_another_panel_found(self):
        behind = self.updates()
        self.running().daily(True)
        self.leads = update.PAGE
        with self.assertLogs(level="WARNING"):
            self.assertFalse(behind.look())
        self.assertEqual(self.kept()["latest"], "1.1.0")
        self.assertEqual(behind.told()["version"], "1.1.0")

    def test_two_panels_that_look_at_the_same_moment_ask_once(self):
        for _ in range(25):
            (self.folder / update.FILE).write_text(json.dumps({"next": START, "latest": None}), "utf8")
            self.asked.clear()
            panels, together = [self.updates(), self.updates()], threading.Barrier(2)

            def one(panel):
                together.wait(5)
                panel.daily(True)
            threads = [threading.Thread(target=one, args=(panel,)) for panel in panels]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(5)
            self.assertEqual(self.asked, [update.PAGE])

    def test_a_daily_look_that_falls_due_while_the_user_looks_does_not_ask_again(self):
        jobs = []
        subject = update.Updates(self.folder, reach=self.reach, clock=lambda: self.now, ours="1.0.0", aside=jobs.append)
        subject.daily(True)
        self.now += update.DAY
        subject.daily(True)
        self.assertEqual(len(jobs), 1, "the daily look is on its way")
        self.assertTrue(subject.look())
        jobs[0]()
        self.assertEqual(self.asked, [update.PAGE])

    def test_a_release_taken_back_is_no_longer_told_of(self):
        subject = self.running()
        subject.daily(True)
        self.now += update.DAY
        self.leads = THERE + "1.0.0"
        self.assertTrue(subject.daily(True))
        self.assertIsNone(subject.told())

    def test_a_clock_that_was_ahead_does_not_put_it_off_for_ever(self):
        self.now += 365 * update.DAY
        self.running().daily(True)
        self.now = START
        subject = self.updates()
        subject.daily(True)
        self.assertEqual(len(self.asked), 1, "a clock put right is no reason to look at once")
        self.now += update.DAY
        subject.daily(True)
        self.assertEqual(len(self.asked), 2)

    def test_a_clock_put_back_a_little_does_not_bring_a_look_forward(self):
        subject = self.updates()
        subject.daily(True)
        self.now -= 2
        subject.daily(True)
        self.assertEqual(self.asked, [], "not on the first day")
        self.now += update.DAY
        subject.daily(True)
        self.now -= 2
        subject.daily(True)
        self.assertEqual(len(self.asked), 1, "nor right after a look")

    def test_what_cannot_be_written_down_is_not_looked_up(self):
        subject = self.running()
        with patch.object(update.os, "replace", side_effect=PermissionError) as tried, self.assertLogs(level="WARNING") as said:
            for _ in range(3):
                subject.daily(True)
        self.assertEqual(tried.call_count, 1, "nor is it tried again at every look at the records")
        self.assertEqual(self.asked, [], "the next start would not know of it, and look again")
        self.assertEqual(len(said.output), 1)
        self.assertEqual({path.name for path in self.folder.iterdir()}, {update.FILE, "panel.lock"}, "nothing half written is left behind")

    def test_a_damaged_file_counts_as_none(self):
        for text in ("", "{", "[]", '{"next": "soon", "latest": 7}', '{"next": true}', '{"next": NaN, "latest": "1.1.0"}',
                     '{"next": Infinity, "latest": null}', '{"next": -1, "latest": null}', '{"next": 1%s, "latest": null}' % ("0" * 400),
                     "[" * 200000, "\0" * 40):
            with self.subTest(text[:40]):
                (self.folder / update.FILE).write_text(text, "utf8")
                subject = self.updates()
                subject.daily(True)
                self.assertEqual(self.asked, [])
                self.assertIsNone(subject.told())
                self.assertEqual(self.kept(), {"next": START + update.DAY, "latest": None})

    def test_only_the_time_of_the_next_look_and_the_version_are_kept(self):
        self.running().daily(True)
        self.assertEqual(self.kept(), {"next": START + 2 * update.DAY, "latest": "1.1.0"})

    def test_a_slow_answer_holds_nothing_up(self):
        let, asked = threading.Event(), threading.Event()

        def slow(address):
            asked.set()
            let.wait(5)
            return THERE + "1.1.0"
        (self.folder / update.FILE).write_text(json.dumps({"next": START, "latest": None}), "utf8")
        subject = update.Updates(self.folder, reach=slow, clock=lambda: self.now, ours="1.0.0")
        self.addCleanup(let.set)
        self.assertFalse(subject.daily(True))
        self.assertTrue(asked.wait(5))
        self.assertIsNone(subject.told())
        self.assertTrue(all(thread.daemon for thread in threading.enumerate() if thread.name == update.THREAD), "the program can end meanwhile")
        let.set()
        for thread in threading.enumerate():
            if thread.name == update.THREAD:
                thread.join(5)
        self.assertTrue(subject.daily(True))


class OnOneFolder(Made):
    """Two panels on the same folder, both with their daily look due. An answer comes when the test lets it (`jobs`)."""

    def setUp(self):
        super().setUp()
        self.jobs = []
        self.panel().daily(True)
        self.now += update.DAY
        self.mine, self.other = self.panel(), self.panel()

    def panel(self, reach=None):
        return update.Updates(self.folder, reach=reach or self.reach, clock=lambda: self.now, ours="1.0.0", aside=self.jobs.append)

    def test_what_one_of_them_learns_the_other_says_at_its_next_look_at_the_records(self):
        self.mine.daily(True)
        self.assertFalse(self.other.daily(True), "the answer is still on its way")
        self.assertEqual(len(self.jobs), 1, "and only one of them has asked")
        self.jobs[0]()
        self.assertTrue(self.other.daily(True))
        self.assertEqual(self.other.told()["version"], "1.1.0")
        self.assertFalse(self.other.daily(True), "it is news once")
        self.assertEqual(self.asked, [update.PAGE])

    def test_what_the_user_looks_up_in_one_the_other_says_too_also_with_the_looking_switched_off(self):
        self.other.daily(False)
        self.assertTrue(self.mine.look())
        self.assertTrue(self.other.daily(False), "the foot of setup names a version that is known")
        self.assertEqual(self.other.told()["version"], "1.1.0")

    def test_a_look_that_fails_takes_nothing_from_what_the_other_has_found_meanwhile(self):
        def lost(address):
            self.other.look()
            raise TimeoutError
        slow = self.panel(lost)
        slow.daily(True)
        with self.assertLogs(level="WARNING"):
            self.jobs[0]()
        self.assertEqual(self.kept(), {"next": self.now + update.DAY, "latest": "1.1.0"})
        self.assertEqual(slow.told()["version"], "1.1.0")

    def test_neither_writes_while_the_other_is_between_its_reading_and_its_writing(self):
        replace, meanwhile = update.os.replace, []

        def late(*names):
            if not meanwhile:
                meanwhile.append(threading.Thread(target=self.other.look))
                meanwhile[0].start()
                meanwhile[0].join(.3)
            replace(*names)
        busy = self.panel(lambda address: update.PAGE)
        with patch.object(update.os, "replace", late), self.assertLogs(level="WARNING"):
            self.assertFalse(busy.look())
            meanwhile[0].join(5)
        self.assertEqual(self.kept()["latest"], "1.1.0", "an answer without a release was written over it")

    def test_an_answer_that_could_not_be_written_down_stays_known_here(self):
        with patch.object(update, "alone", side_effect=OSError("held by another")), self.assertLogs(level="WARNING") as said:
            self.mine.daily(True)
            self.assertEqual(self.jobs, [], "what cannot be written down is not looked up")
            self.assertTrue(self.mine.look())
        self.assertEqual(len(said.output), 1)
        self.assertIsNone(self.kept()["latest"])
        for _ in range(2):
            self.mine.daily(True)
            self.assertEqual(self.mine.told()["version"], "1.1.0")
            self.now += update.DAY

    def test_nor_does_what_this_panel_wrote_down_before_come_back_over_it(self):
        self.assertTrue(self.mine.look())
        self.now += update.SOONEST
        self.leads = THERE + "1.2.0"
        with patch.object(update, "alone", side_effect=OSError("held by another")), self.assertLogs(level="WARNING"):
            self.assertTrue(self.mine.look())
        self.assertEqual(self.kept()["latest"], "1.1.0")
        self.mine.daily(True)
        self.assertEqual(self.mine.told()["version"], "1.2.0")


class Told(Made):
    def known(self, latest, ours="1.0.0"):
        (self.folder / update.FILE).write_text(json.dumps({"next": START + update.DAY, "latest": latest}), "utf8")
        return self.updates(ours)

    def test_a_newer_version_is_told_at_the_next_start_without_looking(self):
        self.assertEqual(self.known("1.1.0").told(), {"version": "1.1.0", "skipped": False})
        self.assertEqual(self.asked, [])

    def test_after_the_upgrade_there_is_nothing_to_tell(self):
        for ours in ("1.1.0", "1.2.0"):
            self.assertIsNone(self.known("1.1.0", ours).told())

    def test_a_skipped_version_says_so_and_the_one_after_it_does_not(self):
        self.assertEqual(self.known("1.1.0").told("1.1.0"), {"version": "1.1.0", "skipped": True})
        self.assertEqual(self.known("1.2.0").told("1.1.0"), {"version": "1.2.0", "skipped": False})

    def test_a_skipped_version_that_makes_no_sense_skips_nothing(self):
        for skipped in (None, "", "all", 7, ["1.1.0"], "1.1.0-rc.1"):
            self.assertFalse(self.known("1.1.0").told(skipped)["skipped"], skipped)


class Pressed(Made):
    def test_a_look_the_user_asks_for_is_made_at_once_and_counts_as_that_days(self):
        subject = self.updates()
        self.assertTrue(subject.look())
        self.assertEqual(self.asked, [update.PAGE])
        self.assertEqual(subject.told()["version"], "1.1.0")
        self.now += update.DAY - 1
        subject.daily(True)
        self.assertEqual(len(self.asked), 1)

    def test_pressed_again_and_again_it_asks_once_in_fifteen_seconds(self):
        subject = self.updates()
        for _ in range(4):
            self.assertTrue(subject.look())
        self.assertEqual(len(self.asked), 1)
        self.now += update.SOONEST
        subject.look()
        self.assertEqual(len(self.asked), 2)

    def test_no_answer_is_said_and_can_be_tried_again_at_once(self):
        subject = self.updates()
        self.leads = OSError("offline")
        with self.assertLogs(level="WARNING"):
            self.assertFalse(subject.look())
        self.leads = THERE + "1.1.0"
        self.assertTrue(subject.look())

    def test_an_answer_that_names_no_release_is_not_taken_for_having_the_newest(self):
        subject = self.updates()
        self.leads = update.PAGE
        with self.assertLogs(level="WARNING"):
            self.assertFalse(subject.look())
        self.assertFalse(subject.look(), "nor when it is pressed again")
        self.assertEqual(len(self.asked), 1, "it answered, so it is left in peace for a moment")

    def test_a_look_without_an_answer_puts_the_daily_one_off_by_an_hour(self):
        subject = self.running()
        self.now -= 60
        self.leads = OSError("offline")
        with self.assertLogs(level="WARNING"):
            subject.look()
        self.leads = THERE + "1.1.0"
        self.now += update.HOUR - 1
        subject.daily(True)
        self.assertEqual(len(self.asked), 1)
        self.now += 1
        subject.daily(True)
        self.assertEqual(len(self.asked), 2)

    def test_a_look_without_an_answer_before_the_first_start_is_settled_does_not_bring_the_first_daily_one_forward(self):
        subject = self.updates()
        self.leads = OSError("offline")
        with self.assertLogs(level="WARNING"):
            subject.look()
        self.assertFalse((self.folder / update.FILE).exists(), "there is nothing to write down yet")
        self.leads = THERE + "1.1.0"
        subject.daily(True)
        self.now += update.DAY - 1
        subject.daily(True)
        self.assertEqual(len(self.asked), 1)

    def test_two_looks_take_turns_and_the_second_goes_by_what_the_first_was_told(self):
        under_way, most = [], []

        def slowly(address):
            under_way.append(address)
            most.append(len(under_way))
            time.sleep(.05)
            under_way.pop()
            return self.reach(address)
        subject = update.Updates(self.folder, reach=slowly, clock=lambda: self.now, ours="1.0.0")
        threads = [threading.Thread(target=subject.look) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(5)
        self.assertEqual((max(most), len(self.asked)), (1, 1))

    def test_it_answers_also_where_nothing_can_be_written_down(self):
        subject = self.updates()
        with patch.object(update.os, "replace", side_effect=PermissionError), self.assertLogs(level="WARNING"):
            self.assertTrue(subject.look())
        self.assertEqual(subject.told()["version"], "1.1.0")


class Panel(Made):
    """The panel's service and its window, with a newer version known."""

    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(service.alerts, "Player", Quiet))
        self.enterContext(patch.object(service.alerts, "VERSION", "1.0.0"))
        self.enterContext(patch.object(update.system, "leads_to", self.reach))

    def live(self, latest="1.1.0", **prefs):
        # Settings as 1.0.0 left them: they know nothing of new versions.
        (self.folder / "panel.json").write_text(json.dumps({"visible": [], "language": "de", **prefs}), "utf8")
        (self.folder / update.FILE).write_text(json.dumps({"next": time.time() + update.HOUR, "latest": latest}), "utf8")
        return service.Service(self.folder, figures={}, roster=list, asking={})

    def test_settings_saved_before_there_was_a_switch_have_it_on(self):
        subject = self.live()
        settings = subject.snapshot()["settings"]
        self.assertIs(settings["updates"], True)
        self.assertEqual(settings["language"], "de")

    def test_the_switch_is_kept(self):
        self.assertIs(self.live().save({"updates": False})["updates"], False)
        self.assertIs(json.loads((self.folder / "panel.json").read_text("utf8"))["updates"], False)
        self.assertIs(service.Service(self.folder, figures={}, roster=list, asking={}).snapshot()["settings"]["updates"], False)

    def test_a_value_that_makes_no_sense_leaves_the_switch(self):
        self.assertIs(self.live().save({"updates": "no"})["updates"], True)

    def test_the_page_is_told_of_the_newer_version(self):
        self.assertEqual(self.live().snapshot()["update"], {"version": "1.1.0", "skipped": False})
        self.assertIsNone(self.live(latest=None).snapshot()["update"])

    def test_skipping_is_kept_and_reaches_a_second_panel_on_the_same_folder(self):
        mine = self.live()
        other = service.Service(self.folder, figures={}, roster=list, asking={})
        other.snapshot()
        self.assertFalse(other.page_is_behind())
        self.assertTrue(mine.skip("1.1.0"))
        self.assertEqual(mine.snapshot()["update"], {"version": "1.1.0", "skipped": True})
        other.follow()
        self.assertTrue(other.page_is_behind())
        self.assertIs(other.snapshot()["update"]["skipped"], True)

    def test_only_a_version_can_be_skipped(self):
        subject = self.live()
        for other in (None, "", "all", 7, {"a": 1}, "1.1.0\n", "../1.1.0"):
            with self.subTest(other), self.assertRaises(ValueError):
                subject.skip(other)
        self.assertNotIn("skipped", json.loads((self.folder / "panel.json").read_text("utf8")))

    def scan(self, subject):
        store = subject.store()
        self.addCleanup(store.c.close)
        return subject.scan(store, (), None, None)

    def test_looking_at_the_records_looks_for_a_newer_version_when_a_day_has_passed_and_tells_the_page(self):
        self.scan(self.live(latest=None))
        self.assertEqual(self.asked, [])
        subject = self.due()
        # The look has a thread of its own: its answer may be there by the end of the first look at the records, or after it.
        news = self.scan(subject)
        for thread in threading.enumerate():
            if thread.name == update.THREAD:
                thread.join(5)
        self.assertEqual(self.asked, [update.PAGE])
        self.assertEqual([news, self.scan(subject), self.scan(subject)].count(True), 1, "the page is told once")
        self.assertEqual(subject.snapshot()["update"]["version"], "1.1.0")

    def test_what_another_panel_has_found_reaches_the_page(self):
        mine = self.live(latest=None)
        other = service.Service(self.folder, figures={}, roster=list, asking={})
        self.scan(other)
        self.assertFalse(self.scan(other))
        mine.look()
        self.assertTrue(self.scan(other), "its page is handed a new snapshot")
        self.assertEqual(other.snapshot()["update"]["version"], "1.1.0")

    def due(self):
        """A panel whose next daily look is due."""
        self.live()
        (self.folder / update.FILE).write_text(json.dumps({"next": 0, "latest": None}), "utf8")
        return service.Service(self.folder, figures={}, roster=list, asking={})

    def test_switched_off_in_another_panel_it_does_not_look_any_more(self):
        subject = self.due()
        service.Service(self.folder, figures={}, roster=list, asking={}).save({"updates": False})
        self.scan(subject)
        self.assertEqual(self.asked, [])

    def test_while_the_settings_cannot_be_read_it_does_not_look(self):
        subject = self.due()
        (self.folder / "panel.json").write_text("{", "utf8")
        with self.assertLogs(level="WARNING"):
            self.scan(subject)
        self.assertEqual(self.asked, [], "it may have been switched off meanwhile")

    def test_a_look_the_user_asks_for_answers_what_the_page_shows_also_with_the_switch_off(self):
        subject = self.live(latest=None, updates=False)
        self.assertEqual(subject.look(), {"update": {"version": "1.1.0", "skipped": False}})
        self.leads = THERE + "1.0.0"
        self.assertEqual(self.live(latest=None).look(), {"update": None})
        for self.leads in (OSError("offline"), update.PAGE):
            with self.assertLogs(level="WARNING"):
                self.assertIs(self.live(latest=None).look(), False)

    def test_a_look_that_finds_the_version_the_user_skipped_says_that_it_is_skipped(self):
        self.assertEqual(self.live(latest=None, skipped="1.1.0").look(), {"update": {"version": "1.1.0", "skipped": True}})

    def test_quitting_does_not_wait_for_an_answer(self):
        subject, asked, let = self.live(latest=None), threading.Event(), threading.Event()
        self.addCleanup(let.set)

        def silent(address):
            asked.set()
            let.wait(20)
            return THERE + "1.0.0"
        with patch.object(update.system, "leads_to", silent):
            came = []
            pressed = threading.Thread(target=lambda: came.append(subject.look()))
            pressed.start()
            self.assertTrue(asked.wait(5))
            subject.stopped.set()
            pressed.join(5)
            left = [thread for thread in threading.enumerate() if thread.name == update.THREAD]
            self.assertEqual((came, [thread.daemon for thread in left]), ([False], [True]), "nor does the program")
            # What is still under way writes into the test's folder: it has to be over before that is cleared.
            let.set()
            left[0].join(5)


class Window(unittest.TestCase):
    """What the page may ask of the window about a newer version."""

    def test_the_download_page_is_opened_at_its_one_address_whatever_the_page_says(self):
        with patch.object(update.system, "open_uri") as opened:
            self.assertIs(app.Bridge(Mock()).download(), True)
        opened.assert_called_once_with("https://github.com/MidnightDarling/agent-inbox/releases/latest")
        with self.assertRaises(TypeError):
            app.Bridge(Mock()).download("https://example.com")

    def test_looking_and_skipping_go_to_the_records_link(self):
        live = Mock()
        bridge = app.Bridge(live)
        self.assertIs(bridge.look(), live.look.return_value)
        self.assertIs(bridge.skip("1.1.0"), live.skip.return_value)
        live.skip.assert_called_once_with("1.1.0")

    def test_with_made_up_data_nothing_is_asked_opened_or_kept(self):
        bridge = app.Bridge()
        with patch.object(update.system, "open_uri") as opened:
            self.assertEqual((bridge.look(), bridge.skip("1.1.0"), bridge.download()), (None, None, None))
        opened.assert_not_called()


if __name__ == "__main__":
    unittest.main()
