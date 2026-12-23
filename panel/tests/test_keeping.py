"""What the panel itself keeps, with another panel on the same folder: each write changes only what it is about, in the
settings as their file holds them at that moment, and one panel's write waits for another's."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import unittest
from unittest.mock import Mock, patch

PANEL = Path(__file__).resolve().parent.parent
# Where the readers shared with the Qt panel lie.
SHARED = PANEL.parent / "src" / "howlbox"
sys.path[:0] = [str(PANEL), str(SHARED)]
import service
import panel_lock as lock
from test_first_keeping import AG, GPT, Keeping

HERMES = service.feeds.NAMES[service.IDS.index("hermes")]
# A program of its own that keeps one fact after another, each under a name nobody else uses.
WRITER = """
import sys
sys.path[:0] = sys.argv[1].split("|")
import panel_keeping, panel_lock
# A busy machine may keep a writer waiting; what is tried here is that nothing is lost, not how long it takes.
panel_lock.LIMIT = 60
kept = panel_keeping.Kept(__import__("pathlib").Path(sys.argv[2]))
sys.stdin.readline()
for number in range(int(sys.argv[4])):
    kept.remember(f"{sys.argv[3]}{number}", True)
"""


class TwoPanels(Keeping):
    """Both panels read the settings while Antigravity was connected and could ask its vendor. Then one disconnects it."""

    def setUp(self):
        super().setUp()
        self.saved(visible=[AG, HERMES], usage_allowed=[AG], volume=55)
        self.other, self.mine = self.panel(), self.panel()

    def panel(self):
        """As everywhere here, with GPT as a second app whose usage has to be asked for."""
        return service.Service(self.folder, figures={}, roster=list, asking={1: tuple, 0: tuple}, tools={})

    def taken_away(self):
        self.other.save({"hidden": {"ag": True}})

    def assert_away(self, visible, allowed):
        self.assertEqual(self.after_a_restart(), (visible, allowed, 0))

    def test_saving_another_setting_does_not_bring_back_what_was_taken_away(self):
        self.taken_away()
        self.mine.save({"volume": 20})
        self.assert_away([HERMES], [])
        self.assertEqual(self.mine.on_file()["volume"], 20)

    def test_pinning_the_window_does_not_bring_it_back(self):
        self.taken_away()
        self.mine.remember("pinned", False)
        self.assert_away([HERMES], [])
        self.assertIs(self.mine.on_file()["pinned"], False)

    def test_allowing_another_app_does_not_bring_it_back(self):
        self.mine.save({"hidden": {"gpt": False}})
        self.other.renew()
        self.taken_away()
        self.assertTrue(self.mine.allow("gpt"))
        self.assertEqual(self.mine.on_file()["usage_allowed"], [GPT])
        self.assertEqual(self.mine.on_file()["visible"], [GPT, HERMES])
        self.mine.snapshot()
        self.assertEqual(len(self.wanted), 1, "GPT, just allowed, is asked; Antigravity is not")

    def test_an_app_the_other_panel_disconnected_cannot_be_allowed_from_this_one(self):
        self.taken_away()
        with self.assertRaises(ValueError):
            self.mine.allow("ag")
        self.assert_away([HERMES], [])

    def test_what_the_first_run_took_away_is_not_brought_back_by_the_other_panel(self):
        self.assertEqual(self.bridge(self.other).connect("ag", False), {"connected": False, "asking": False, "saved": True})
        self.mine.remember("pinned", True)
        self.assert_away([HERMES], [])

    def test_after_its_own_write_this_panel_no_longer_asks_either(self):
        self.taken_away()
        self.mine.remember("pinned", False)
        self.mine.snapshot()
        self.assertEqual(self.wanted, [])

    def test_the_page_is_answered_with_the_settings_as_they_were_kept(self):
        self.other.save({"hidden": {"ag": True}, "language": "de"})
        kept = self.mine.save({"volume": 20})
        self.assertEqual((kept["volume"], kept["language"], kept["hidden"]["ag"], kept["hidden"]["hermes"]), (20, "de", True, False))
        self.assertEqual(kept, self.mine.snapshot()["settings"])

    def test_one_apps_sound_leaves_the_sound_the_other_panel_gave_another_app(self):
        self.other.save({"tones": {"hermes": "drum"}})
        self.mine.save({"tones": {"claude": "wood"}})
        tones = self.panel().snapshot()["settings"]["tones"]
        self.assertEqual((tones["hermes"], tones["claude"]), ("drum", "wood"))

    def test_settings_that_cannot_be_read_are_not_written_over(self):
        text = (self.folder / "panel.json").read_text("utf8")
        for write in (lambda: self.mine.save({"volume": 20}), lambda: self.mine.remember("pinned", False), lambda: self.mine.allow("ag")):
            with self.unreadable(), self.assertRaises(OSError):
                write()
        self.assertEqual((self.folder / "panel.json").read_text("utf8"), text)


class OneAtATime(Keeping):
    """One lock for everyone who writes the settings on a folder."""

    def test_a_change_waits_for_the_one_at_work_and_goes_on_from_what_it_kept(self):
        self.saved(volume=55)
        mine, other = self.panel(), self.panel()
        inside, go = threading.Event(), threading.Event()

        def slow(prefs):
            inside.set()
            go.wait(5)
            return {**prefs, "volume": 20}
        first = threading.Thread(target=other.change, args=(slow,))
        seen = []
        second = threading.Thread(target=mine.change, args=(lambda prefs: seen.append(prefs["volume"]) or {**prefs, "pinned": False},))
        with patch.object(lock, "LIMIT", 5):
            first.start()
            self.assertTrue(inside.wait(5))
            second.start()
            second.join(.1)
            self.assertEqual(seen, [], "the second change has not begun while the first is at work")
            go.set()
            first.join(5)
            second.join(5)
        self.assertEqual(seen, [20], "and is made once, from what the first one kept")
        self.assertEqual(mine.on_file(), {"volume": 20, "pinned": False})

    def test_programs_that_write_at_the_same_time_lose_nothing(self):
        self.saved(volume=55)
        each = 60
        writers = [subprocess.Popen([sys.executable, "-B", "-c", WRITER, f"{PANEL}|{SHARED}", str(self.folder), name, str(each)],
                                    stdin=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for name in ("a", "b", "c")]
        for writer in writers:
            writer.stdin.write("go\n")
            writer.stdin.flush()
        for writer in writers:
            _, errors = writer.communicate(timeout=60)
            self.assertEqual((writer.returncode, errors), (0, ""))
        kept = json.loads((self.folder / "panel.json").read_text("utf8"))
        self.assertEqual(len(kept), 1 + 3 * each)

    def test_a_panel_that_cannot_get_its_turn_is_refused_soon_and_writes_nothing(self):
        self.saved(visible=[AG, GPT], usage_allowed=[AG])
        mine, text = self.panel(), (self.folder / "panel.json").read_text("utf8")
        with lock.alone(self.folder), patch.object(lock, "LIMIT", .05):
            for write in (lambda: mine.save({"hidden": {"ag": True}}), lambda: mine.remember("pinned", False), lambda: mine.allow("ag")):
                with self.assertRaises(lock.Busy):
                    write()
        self.assertEqual((self.folder / "panel.json").read_text("utf8"), text)
        self.assertEqual(mine.save({"hidden": {"ag": True}})["hidden"]["ag"], True, "and can do it once the other has finished")

    def test_a_panel_held_up_while_writing_does_not_undo_what_was_refused_or_done_after_it(self):
        self.saved(visible=[AG, GPT], usage_allowed=[AG])
        mine, other = self.panel(), self.panel()
        reached, go, replace = threading.Event(), threading.Event(), os.replace

        def held(source, target):
            reached.set()
            go.wait(5)
            return replace(source, target)
        with patch.object(os, "replace", held):
            writer = threading.Thread(target=other.save, args=({"volume": 20},))
            writer.start()
            self.assertTrue(reached.wait(5))
            with patch.object(lock, "LIMIT", .05), self.assertRaises(lock.Busy):
                mine.save({"hidden": {"ag": True}})
            go.set()
            writer.join(5)
        mine.save({"hidden": {"ag": True}})
        self.assertEqual(self.after_a_restart(), ([GPT], [], 0))
        self.assertEqual(mine.on_file()["volume"], 20)

    def test_the_lock_is_given_back_when_a_change_fails(self):
        mine = self.panel()
        with patch.object(lock, "_give_back", wraps=lock._give_back) as given, self.assertRaises(ValueError):
            mine.save("not settings")
        self.assertEqual(given.call_count, 1)

    def test_a_change_that_was_made_does_not_fail_over_giving_the_lock_back(self):
        mine = self.panel()
        with patch.object(lock, "_give_back", side_effect=OSError):
            mine.remember("pinned", False)
        with self.assertNoLogs(level="WARNING"):
            self.panel().remember("pinned", True)

    def test_on_windows_one_byte_is_locked_waited_for_and_given_back(self):
        # A stand-in for Windows' own module: another program has the lock at the first two tries.
        asked = []

        def locking(handle, mode, size):
            asked.append((mode, size, os.lseek(handle, 0, os.SEEK_CUR)))
            if len(asked) < 3:
                raise PermissionError("another program has it")
        windows = Mock(locking=locking, LK_NBLCK="take", LK_UNLCK="give back")
        mine = self.panel()
        with patch.object(sys, "platform", "win32"), patch.dict(sys.modules, msvcrt=windows), self.assertNoLogs(level="WARNING"):
            mine.remember("pinned", False)
        self.assertEqual(asked, [("take", 1, 0)] * 3 + [("give back", 1, 0)])
        self.assertIs(mine.on_file()["pinned"], False)

    def test_the_lock_file_says_nothing(self):
        self.panel().remember("pinned", False)
        self.assertEqual((self.folder / lock.LOCK).read_bytes(), b"")


class LegacyFolderMigration(unittest.TestCase):
    def test_default_start_carries_over_agent_inbox_data_even_when_gallery_subfolder_exists(self):
        import sqlite3
        import tempfile
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        old = root / "AgentInbox"
        new = root / "Howlbox"
        old.mkdir()
        (new / "gallery").mkdir(parents=True)
        (new / "gallery" / "piece.howl.txt").write_text("# title: Kept\n---\n*\n", "utf8")
        db = sqlite3.connect(old / "inbox.sqlite")
        with db:
            db.execute("create table notes (app integer,k text primary key,target text,title text,body text,at real,unread integer)")
            db.execute("create table sync(app integer primary key, last real, born real)")
            db.execute("insert into notes values (4,'k:1','t','Kimi','Dropped',10,1)")
            db.execute("insert into notes values (5,'h:1','s1','Hermes','Carried',20,1)")
            db.execute("insert into notes values (6,'x:1','b1','Grok','Carried Grok',30,1)")
        db.close()
        (old / "panel.json").write_text(json.dumps({"visible": ["Hermes", "Kimi", "Grok"],
                                                    "tones": ["wood", "water", "strings", "drum", "glass", "glass", "wood"]}), "utf8")
        (old / "first-run-seen.txt").write_text("seen\n", "utf8")
        with patch.object(service.system, "data_dir", return_value=new):
            live = service.Service(figures={}, roster=list, asking={}, faces=lambda names: {})
            snap = live.snapshot()
        self.assertTrue((new / "gallery" / "piece.howl.txt").is_file())
        self.assertTrue((new / "first-run-seen.txt").is_file())
        self.assertEqual([r["body"] for r in snap["replies"]], ["Carried Grok", "Carried"])
        self.assertEqual((snap["settings"]["tones"]["hermes"], snap["settings"]["tones"]["grok"]), ("glass", "wood"))
        # Modifying the old folder afterwards is ignored once Howlbox has its own files.
        (old / "panel.json").write_text(json.dumps({"visible": ["GPT"], "volume": 12}), "utf8")
        with patch.object(service.system, "data_dir", return_value=new):
            again = service.Service(figures={}, roster=list, asking={}, faces=lambda names: {})
        self.assertEqual(again.snapshot()["settings"]["volume"], 55)


class LeaveFromTheOldFolder(Keeping):
    """Howlbox 1.0.0 kept its own settings in the AgentInbox folder: leave to ask a vendor that is in them was given to Howlbox."""

    def first_start(self, name, **saved):
        """What the page is told at the first start beside an old folder that holds the settings `saved` in the file `name`."""
        old = self.folder / "AgentInbox"
        old.mkdir()
        (old / name).write_text(json.dumps(saved), "utf8")
        with patch.object(service.system, "data_dir", return_value=self.folder / "Howlbox"):
            return service.Service(figures={}, roster=list, asking={1: tuple, 0: tuple}, tools={}).snapshot()

    def test_an_app_the_user_had_allowed_stays_allowed_and_no_other_is(self):
        snapshot = self.first_start("panel.json", visible=[GPT, AG], usage_allowed=[AG])
        self.assertEqual(snapshot["usageAllowed"], {"ag": True})
        self.assertEqual(snapshot["usage"], {"gpt": {"windows": [], "askable": True}, "ag": {"windows": [], "onRequest": True}}, "GPT still waits for its own switch")
        self.assertEqual(len(self.wanted), 1, "only Antigravity is asked")

    def test_the_settings_of_agent_inbox_allow_no_app(self):
        snapshot = self.first_start("settings.json", visible=[GPT, AG])
        self.assertEqual([name for name, hidden in snapshot["settings"]["hidden"].items() if not hidden], ["gpt", "ag"])
        self.assertEqual((snapshot["usageAllowed"], self.wanted), ({}, []))


if __name__ == "__main__":
    unittest.main()
