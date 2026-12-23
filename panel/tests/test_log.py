"""The panel's log holds what goes wrong from the first moment of a start: when, where and what kind of error, and nothing else.
Made-up records in throwaway folders. The window library need not be installed: what it writes is written here as it writes it."""
from contextlib import contextmanager
import errno
import inspect
import io
import logging
import os
from pathlib import Path
import re
import sys
import tempfile
import threading
import traceback
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app
import panel_lock
import panel_log
import service
from test_moving import HISTORY, Moving
from test_service import Quiet, no_history

LOG = "panel.log"
# What no line may tell: where a file of the user lies, with the name of their account in it, and which conversation a reply is of.
PATH = "/Users/somebody/Library/Application Support/Howlbox/inbox.sqlite"
KEY = "claude:11111111-2222-4333-8444-555555555555:7"
SECRETS = (PATH, "somebody", "inbox.sqlite", KEY, "11111111", "Traceback", "Errno", "denied", 'File "')
WHEN = r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3} "
FIRST = "What went wrong in Howlbox: when, where and what kind of error.\n"
# A log as an earlier version left it, with a whole error of the window library in it.
OLD = f"""2026-12-20 10:00:00,000 Traceback (most recent call last):
  File "/Users/somebody/howlbox/panel/.venv/lib/python3.14/site-packages/webview/util.py", line 255, in _call
    result = func(*func_params)
PermissionError: [Errno 13] Permission denied: '{PATH}'

2026-12-20 10:00:01,000 Claude Code, replies: OSError
"""


@contextmanager
def started(arguments):
    """The program as `arguments` start it, with the window library replaced, for as long as this lasts. Gives what the page may ask."""
    window = Mock()
    window.events.loaded = window.events.closed = Mock(__iadd__=lambda event, handler: event)
    webview = Mock(screens=[Mock()], settings={}, create_window=Mock(return_value=window))
    with patch.object(logging.root, "handlers", []) as handlers, patch.dict(sys.modules, webview=webview):
        try:
            app.create(arguments)
            yield webview.create_window.call_args.kwargs["js_api"]
        finally:
            # Windows cannot clear a folder that holds an open file.
            for handler in handlers:
                handler.close()


def line(function, text):
    """The number of the line of one of our functions that holds `text`."""
    lines, first = inspect.getsourcelines(function)
    return next(first + at for at, held in enumerate(lines) if text in held)


class Log(Moving):
    def test_what_goes_wrong_while_moving_in_is_in_the_log_and_so_is_all_that_goes_wrong_later(self):
        with no_history(self.old / HISTORY), started(["--no-wake"]):
            logging.warning("Something later")
        said = (self.new / LOG).read_text("utf8") if (self.new / LOG).is_file() else ""
        self.assertIn(HISTORY, said)
        self.assertIn("DatabaseError", said)
        self.assertIn("Something later", said)

    def test_the_log_in_the_old_folder_is_neither_brought_along_nor_touched(self):
        (self.old / LOG).write_text(OLD, "utf8")
        with started(["--no-wake"]):
            pass
        self.assertEqual((self.old / LOG).read_text("utf8"), OLD)
        self.assertEqual((self.new / LOG).read_text("utf8"), FIRST)


class Begun(unittest.TestCase):
    """What a start makes of the log it finds."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.log = self.folder / LOG
        self.enterContext(patch.object(service.alerts, "Player", Quiet))

    def leave(self, log=OLD, beside="panel.json"):
        """The folder as an earlier version leaves it: its log, and `beside` it another file of the panel."""
        self.log.write_text(log, "utf8")
        (self.folder / beside).write_text("{}" if beside == "panel.json" else "", "utf8")

    def start(self, wrong="Something"):
        """The panel is started, and something goes `wrong`. Gives what the log holds then."""
        with started([f"--data={self.folder}", "--no-wake"]):
            logging.warning(wrong)
        return self.log.read_text("utf8")

    def assertHolds(self, said, *messages, first=FIRST):
        self.assertRegex(said, "^" + re.escape(first) + "".join(f"{WHEN}{message}\n" for message in messages) + "$")

    def test_what_an_earlier_version_wrote_is_cleared_once(self):
        for beside in ("panel.json", HISTORY):
            with self.subTest(beside=beside):
                self.leave(beside=beside)
                self.assertHolds(self.start("One"), "One")
                self.assertHolds(self.start("Two"), "One", "Two")
                (self.folder / beside).unlink()

    def test_a_log_that_holds_nothing_yet_begins_with_what_it_is(self):
        with started([f"--data={self.folder}", "--no-wake"]):
            self.assertEqual(self.log.read_text("utf8"), FIRST, "at once, or a panel that starts now would write it as well")
        self.assertHolds(self.start("One"), "One")
        self.log.write_text("", "utf8")
        self.assertHolds(self.start("Two"), "Two")

    def test_a_log_of_another_program_is_written_on_and_not_cleared(self):
        # The folder of `--data=` can be any folder, and a time is how Python begins a message for whoever asks it to.
        for theirs, beside in ((OLD, "notes.txt"), ("Panel 3: the door is open\n" + OLD, "panel.json")):
            with self.subTest(beside=beside):
                self.leave(theirs, beside)
                self.assertHolds(self.start("One"), "One", first=theirs)

    def test_a_log_that_is_not_text_is_written_on_as_well(self):
        self.leave()
        self.log.write_bytes(b"\xff\xfe\x00\x80\n")
        with started([f"--data={self.folder}", "--no-wake"]):
            logging.warning("One")
        self.assertRegex(self.log.read_bytes(), b"^\xff\xfe\x00\x80\n" + WHEN.encode() + b"One\r?\n$")

    def test_one_that_cannot_be_cleared_holds_nothing_up_and_is_cleared_at_the_next_start(self):
        self.leave()
        with patch.object(os, "replace", side_effect=PermissionError(13, "Permission denied", PATH)):
            said = self.start("One")
        self.assertHolds(said, "What an earlier version left in panel\\.log could not be cleared, .*: PermissionError", "One", first=OLD)
        self.assertEqual({path.name for path in self.folder.iterdir()}, {LOG, "panel.json", "panel.lock"})
        self.assertHolds(self.start("Two"), "Two")

    def test_where_the_disk_has_no_room_for_a_new_file_the_old_one_stays_and_is_written_on(self):
        # Taken away first, it would leave the panel without a log, and where not even an empty file can be made without a start.
        self.leave()
        with patch.object(tempfile, "mkstemp", side_effect=OSError(errno.ENOSPC, "No space left on device", PATH)):
            said = self.start("One")
        self.assertHolds(said, "What an earlier version left in panel\\.log could not be cleared, .*: OSError", "One", first=OLD)

    def test_nor_does_a_start_fail_where_the_first_line_finds_no_room(self):
        # It is written with the first message that does. The disk is full when the log is opened, and no longer after that.
        file, full = io.StringIO(), OSError(errno.ENOSPC, "No space left on device")
        with patch.object(file, "flush", side_effect=[full, None, None]), patch.object(logging.FileHandler, "_open", return_value=file), \
                started([f"--data={self.folder}", "--no-wake"]):
            logging.warning("One")
            said = file.getvalue()
        self.assertHolds(said, "One")

    def test_while_another_panel_has_the_lock_an_old_log_is_left_as_it_is(self):
        self.leave()
        with patch.object(panel_lock, "LIMIT", .05), panel_lock.alone(self.folder):
            self.assertHolds(self.start("One"), "What an earlier version left in panel\\.log could not be cleared, .*: Busy", "One", first=OLD)

    def test_a_start_that_has_nothing_to_clear_waits_for_nobody(self):
        # A panel that moves in has the lock for as long as it takes to copy the history.
        with patch.object(panel_lock, "LIMIT", .05), panel_lock.alone(self.folder):
            self.assertHolds(self.start("One"), "One")
            self.assertHolds(self.start("Two"), "One", "Two")

    def test_what_another_panel_has_begun_meanwhile_is_not_cleared(self):
        # The second has looked before the first cleared anything, and gets its turn when the first has written something down.
        self.leave()
        alone, first = panel_lock.alone, []

        def after_another(folder):
            if not first:
                first.append(None)
                self.start("One")
            return alone(folder)
        with patch.object(panel_log, "alone", after_another):
            self.assertHolds(self.start("Two"), "One", "Two")

    def test_a_log_that_is_emptied_goes_on_for_the_panel_that_has_it_open(self):
        with started([f"--data={self.folder}", "--no-wake"]):
            os.truncate(self.log, 0)
            self.start("Two")
            logging.warning("One")
        self.assertHolds(self.log.read_text("utf8"), "Two", "One")

    @unittest.skipIf(sys.platform == "win32", "Windows lets nobody replace a file that a program has open: it is tried again")
    def test_an_earlier_version_that_is_still_running_does_not_write_into_the_new_file(self):
        self.leave()
        with self.log.open("a", encoding="utf8") as theirs:
            self.start("One")
            theirs.write(OLD)
            theirs.flush()
            self.assertHolds(self.log.read_text("utf8"), "One")

    @unittest.skipIf(sys.platform == "win32", "Windows lets not everybody make a link")
    def test_a_log_that_is_a_link_stays_one(self):
        self.leave()
        elsewhere = self.folder / "elsewhere.log"
        self.log.replace(elsewhere)
        for leads, wanted in ((elsewhere, True), (Path(os.devnull), False)):
            with self.subTest(leads=leads.name):
                self.log.unlink(missing_ok=True)
                self.log.symlink_to(leads)
                said = self.start("One")
                self.assertTrue(self.log.is_symlink())
                self.assertHolds(said, *["One"] * wanted, first=FIRST * wanted)


    @unittest.skipUnless(hasattr(os, "mkfifo"), "only where there are named pipes")
    def test_a_log_that_leads_to_no_file_is_not_waited_for(self):
        # Somebody may have it go to a terminal or to another program. Reading there would wait until something is typed.
        self.leave()
        self.log.unlink()
        os.mkfifo(self.log)
        with open(os.open(self.log, os.O_RDONLY | os.O_NONBLOCK), "rb") as reader:
            def start():
                with started([f"--data={self.folder}", "--no-wake"]):
                    logging.warning("One")
            starting = threading.Thread(target=start, daemon=True)
            starting.start()
            starting.join(10)
            self.assertFalse(starting.is_alive())
            self.assertRegex(reader.read().decode("utf8"), f"^{WHEN}One\n$")


class Told(unittest.TestCase):
    """What gets into the log of a panel that has started on a folder of its own."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(service.alerts, "Player", Quiet))
        # The window library sets up a log of its own when it is loaded: to the terminal, with its notices.
        self.library, self.terminal = logging.getLogger("pywebview"), io.StringIO()
        self.enterContext(patch.object(self.library, "handlers", [logging.StreamHandler(self.terminal)]))
        self.addCleanup(self.library.setLevel, self.library.level)
        self.library.setLevel(logging.INFO)
        self.bridge = self.enterContext(started([f"--data={self.folder}", "--no-wake"]))

    def lines(self):
        first, *lines = (self.folder / LOG).read_text("utf8").splitlines(keepends=True)
        self.assertEqual(first, FIRST)
        return lines

    def call(self, name, *given):
        """The page asks for something. Where that fails, the window library writes the whole error down, as text (its `js_bridge_call`)."""
        try:
            getattr(self.bridge, name)(*given)
        except Exception:
            self.library.error(traceback.format_exc())

    def failing(self, name, error):
        return patch.object(self.bridge._service, name, side_effect=error)

    def assertOneLine(self, wanted):
        """The log holds one message, which is `wanted` (a pattern) after the time, and tells nothing it may not tell."""
        lines = self.lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertRegex(lines[0], f"^{WHEN}{wanted}\n$")
        self.assertEqual([secret for secret in SECRETS if secret in lines[0]], [])


class TheWindowLibrary(Told):
    def test_of_an_error_with_a_path_in_it_only_the_kind_is_written(self):
        with self.failing("save", PermissionError(13, "Permission denied", PATH)):
            self.call("save", {})
        self.assertOneLine(rf"The window library, app\.py line {line(app.Bridge.save, 'return')}, in Bridge\.save: PermissionError")

    def test_of_an_error_with_a_replys_key_in_it_only_the_kind_is_written(self):
        with self.failing("read", KeyError(KEY)):
            self.call("read", KEY)
        self.assertOneLine(rf"The window library, app\.py line {line(app.Bridge.read, 'return')}, in Bridge\.read: KeyError")

    def test_the_line_names_the_last_place_in_our_own_code_that_the_error_came_through(self):
        # The page hands over something that is no key. The service finds that out, two calls further in.
        self.call("read", {"not": KEY})
        self.assertOneLine(rf"The window library, service\.py line {line(service._key, 'raise')}, in _key: ValueError")

    def test_so_it_does_for_what_goes_wrong_in_the_shared_readers(self):
        with no_history(self.folder / HISTORY):
            self.call("snapshot")
        self.assertOneLine(r"The window library, feeds\.py line \d+, in Store\.prepare: DatabaseError")

    def test_and_where_the_error_is_handed_over_as_such(self):
        # So the library writes down what goes wrong when we answer an event of the window (its `Event.set`).
        try:
            self.bridge.read({"not": KEY})
        except ValueError as error:
            self.library.exception(error)
        self.assertOneLine(rf"The window library, service\.py line {line(service._key, 'raise')}, in _key: ValueError")

    def test_a_library_in_the_environment_inside_our_folder_is_not_taken_for_ours(self):
        # The environment of `panel/README.md` is `panel/.venv`.
        path, names = Path(app.__file__).parent / ".venv" / "lib" / "site-packages" / "webview" / "util.py", {}
        exec(compile("def fail(): raise OSError", str(path), "exec"), names)
        try:
            names["fail"]()
        except OSError:
            self.library.error(traceback.format_exc())
        self.assertOneLine(rf"The window library, test_log\.py line \d+, in {self._testMethodName}: OSError")

    def test_an_error_that_is_no_longer_being_dealt_with_has_its_kind_all_the_same(self):
        error = FileNotFoundError(2, "No such file or directory", PATH)
        self.library.error(error, exc_info=error)
        self.assertOneLine(rf"The window library, test_log\.py line \d+, in {self._testMethodName}: FileNotFoundError")

    def test_what_it_calls_an_error_without_there_being_one_leaves_the_place_where_it_says_so(self):
        self.library.error("JS callback function is not set for window %s of %s", KEY, PATH)
        self.assertOneLine(rf"The window library, test_log\.py line \d+, in {self._testMethodName}: error")

    def test_a_message_that_does_not_fit_what_it_is_given_leaves_its_line_all_the_same(self):
        # So the library writes down a download that failed on a Mac. On the terminal it cannot be put together, and Python would say so here.
        with patch.object(logging, "raiseExceptions", False):
            self.library.error("Download error:", PATH)
        self.assertOneLine(rf"The window library, test_log\.py line \d+, in {self._testMethodName}: error")

    def test_a_part_of_it_whose_log_is_called_by_a_path_does_not_bring_that_in(self):
        logging.getLogger(PATH.replace("inbox.sqlite", "webview/dom/event.py")).warning("Event handler %s not found", KEY)
        self.assertOneLine(rf"The window library, test_log\.py line \d+, in {self._testMethodName}: warning")

    def test_its_notices_are_not_written(self):
        self.library.info("Loading %s", PATH)
        self.library.debug("Loading %s", PATH)
        self.assertEqual(self.lines(), [])

    def test_the_terminal_goes_on_showing_all_of_it(self):
        self.library.info("Loading %s", PATH)
        with self.failing("read", KeyError(KEY)):
            self.call("read", KEY)
        for said in (f"Loading {PATH}\n", "Traceback (most recent call last):", f"KeyError: '{KEY}'"):
            self.assertIn(said, self.terminal.getvalue())


class Others(Told):
    def test_what_an_earlier_start_wrote_stays_whatever_script_it_is_in(self):
        earlier = FIRST + "2026-12-22 10:00:00,000 Piece 蟹.howl.txt left out: not text\n"
        with tempfile.TemporaryDirectory() as folder, patch.object(logging.root, "handlers", []) as handlers:
            (Path(folder) / LOG).write_text(earlier, "utf8")
            panel_log.begin(Path(folder))
            logging.warning("Piece %s left out: %s", "蟹.howl.txt", "nothing to draw")
            handlers[-1].close()
            self.assertRegex((Path(folder) / LOG).read_text("utf8"), f"^{earlier}{WHEN}Piece 蟹.howl.txt left out: nothing to draw\n$")

    def test_whoever_has_said_something_before_the_log_begins_does_not_keep_the_file_empty(self):
        # Without a log, Python sets one up for the first thing that is said: to the terminal.
        with tempfile.TemporaryDirectory() as folder, patch.object(logging.root, "handlers", [logging.StreamHandler(io.StringIO())]) as handlers:
            panel_log.begin(Path(folder))
            logging.warning("Something later")
            handlers[-1].close()
            self.assertRegex((Path(folder) / LOG).read_text("utf8"), f"{WHEN}Something later\n$")

    def test_another_library_is_not_taken_for_the_window_library(self):
        logging.getLogger("concurrent.futures").error("exception calling callback for %s", PATH)
        self.assertOneLine(rf"A library, test_log\.py line \d+, in {self._testMethodName}: error")

    def test_what_we_write_ourselves_stands_as_it_is_written(self):
        logging.warning("%s, %s: %s", "Claude Code", "replies", "OSError")
        self.assertOneLine("Claude Code, replies: OSError")

    def test_no_stack_gets_in_from_our_own_modules_either(self):
        try:
            raise PermissionError(13, "Permission denied", PATH)
        except PermissionError:
            logging.exception("Something of ours went wrong", stack_info=True)
        self.assertOneLine("Something of ours went wrong")

    def test_a_name_that_is_no_proper_text_does_not_cost_the_line(self):
        logging.warning("Piece %s left out: %s", "caf\udce9.txt", "not text")
        self.assertOneLine(r"Piece caf\\udce9\.txt left out: not text")


if __name__ == "__main__":
    unittest.main()
