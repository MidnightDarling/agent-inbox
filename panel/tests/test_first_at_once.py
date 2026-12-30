"""Two panels on one folder changing the settings at the same moment: only one at a time does, the other waits and
then starts from what the first one wrote. Leave to ask a vendor that one of them takes back stays taken back."""
import errno
import json
import os
from pathlib import Path
import subprocess
import sys
import textwrap
import threading
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service
import panel_keeping
import panel_lock

from test_first_keeping import AG, GPT, Keeping

PANEL = Path(__file__).resolve().parent.parent
# A panel of its own, in a process of its own, on its first run: it disconnects Antigravity and says what it was answered.
OTHER = textwrap.dedent("""
    import json, sys
    sys.path.insert(0, sys.argv[1])
    import service, panel_first, panel_lock
    panel_lock.LIMIT = float(sys.argv[3])
    live = service.Service(sys.argv[2], figures={}, roster=list, asking={1: tuple}, tools={1: lambda: "/tool"})
    bridge = panel_first.FirstBridge(live, "# HOWL\\n", lambda: [True] * len(service.IDS), lambda: None, lambda: None)
    print("ready", flush=True)
    print(json.dumps(bridge.connect("ag", False)), flush=True)
""")
CONNECTED = {"connected": True, "asking": False, "saved": True}
DISCONNECTED = {"connected": False, "asking": False, "saved": True}


class AtOnce(Keeping):
    def setUp(self):
        super().setUp()
        self.saved(visible=[AG], usage_allowed=[AG])
        self.mine = self.bridge(self.panel())

    def other(self, limit):
        made = subprocess.Popen([sys.executable, "-B", "-c", OTHER, str(PANEL), str(self.folder), str(limit)],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(made.kill)
        self.addCleanup(made.stdout.close)
        self.addCleanup(made.stderr.close)
        self.assertEqual(made.stdout.readline().strip(), "ready", "the other panel started")
        return made

    def writing(self):
        """This panel connects GPT and is held where its settings are written out and about to take the file's place."""
        reached, go, answers, replace = threading.Event(), threading.Event(), [], panel_keeping.os.replace

        def held(source, target):
            reached.set()
            go.wait(30)
            return replace(source, target)
        patched = patch.object(panel_keeping.os, "replace", held)
        patched.start()
        self.addCleanup(patched.stop)
        worker = threading.Thread(target=lambda: answers.append(self.mine.connect("gpt", True)), daemon=True)
        worker.start()
        self.assertTrue(reached.wait(10))

        def finish():
            go.set()
            worker.join(10)
            return answers
        return finish

    def test_two_first_runs_saving_at_once_both_keep_what_they_chose(self):
        finish = self.writing()
        other = self.other(limit=30)
        time.sleep(.3)
        self.assertIsNone(other.poll(), "the other panel waits while this one is writing")
        self.assertEqual(finish(), [CONNECTED])
        out, err = other.communicate(timeout=30)
        self.assertEqual(json.loads(out), DISCONNECTED, err)
        self.assertEqual(self.after_a_restart(), ([GPT], [], 0), "GPT is connected, and the leave that was taken back stays taken back")

    def test_a_panel_that_waited_too_long_changes_nothing_and_says_so(self):
        finish = self.writing()
        other = self.other(limit=.2)
        out, err = other.communicate(timeout=30)
        self.assertEqual(json.loads(out), {"connected": True, "asking": True, "saved": False}, err)
        self.assertEqual(finish(), [CONNECTED])
        self.assertEqual(self.after_a_restart(), ([GPT, AG], [AG], 1), "what it did not write, it did not say it wrote")

    def test_the_lock_is_given_back_after_a_change_and_after_one_that_failed(self):
        with patch.object(panel_lock, "LIMIT", .2):
            self.assertEqual(self.mine.connect("gpt", True), CONNECTED)
            with self.failing(1), self.assertLogs(level="WARNING"):
                self.assertFalse(self.mine.connect("ag", False)["saved"])
            self.assertEqual(self.bridge(self.panel()).connect("ag", False), DISCONNECTED)
        self.assertEqual(self.after_a_restart(), ([GPT], [], 0))

    def test_a_lock_that_cannot_be_opened_is_not_done_without(self):
        (self.folder / panel_lock.LOCK).touch()
        opened = os.open

        def refuse(path, *rest, **more):
            if Path(path).name == panel_lock.LOCK:
                raise PermissionError(errno.EACCES, "the lock belongs to someone else")
            return opened(path, *rest, **more)
        with patch.object(panel_lock.os, "open", refuse), self.assertLogs(level="WARNING"):
            self.assertEqual(self.mine.connect("ag", False), {"connected": True, "asking": True, "saved": False})
        self.assertEqual(self.after_a_restart(), ([AG], [AG], 1))

    def test_a_lock_file_that_may_only_be_read_still_keeps_the_others_out(self):
        (self.folder / panel_lock.LOCK).touch(mode=0o444)
        with patch.object(panel_lock, "LIMIT", .2):
            self.assertEqual(self.mine.connect("ag", False), DISCONNECTED)
            with panel_lock.alone(self.folder), self.assertLogs(level="WARNING"):
                self.assertFalse(self.bridge(self.panel()).connect("gpt", True)["saved"])

    def test_a_lock_that_could_not_be_had_for_want_of_room_is_not_done_without(self):
        # The system has no lock to give just now: that says nothing about the folder, so nothing is written unlocked.
        with patch.object(panel_lock, "_take", side_effect=OSError(errno.ENOLCK, "no locks available")), self.assertLogs(level="WARNING"):
            self.assertEqual(self.mine.connect("ag", False), {"connected": True, "asking": True, "saved": False})
        self.assertEqual(self.after_a_restart(), ([AG], [AG], 1))

    def test_a_folder_that_knows_no_locks_is_changed_without_one_and_that_is_written_down(self):
        with patch.object(panel_lock, "_take", side_effect=OSError(errno.ENOTSUP, "no locks here")), self.assertLogs(level="WARNING"):
            self.assertEqual(self.mine.connect("ag", False), DISCONNECTED)
        self.assertEqual(self.after_a_restart(), ([], [], 0))


if __name__ == "__main__":
    import unittest
    unittest.main()
