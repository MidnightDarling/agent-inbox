"""The panel's log holds what goes wrong from the first moment of a start: when, where and what kind of error, and nothing else.
Made-up records in throwaway folders. The window library need not be installed: what it writes is written here as it writes it."""
from contextlib import contextmanager
import inspect
import io
import logging
from pathlib import Path
import sys
import tempfile
import traceback
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app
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
        return (self.folder / LOG).read_text("utf8").splitlines()

    def call(self, name, *given):
        """The page asks for something. Where that fails, the window library writes the whole error down, as text (its `js_bridge_call`)."""
        try:
            getattr(self.bridge, name)(*given)
        except Exception:
            self.library.error(traceback.format_exc())

    def failing(self, name, error):
        return patch.object(self.bridge._service, name, side_effect=error)

    def assertOneLine(self, wanted):
        """The log is one line, which is `wanted` (a pattern) after the time, and tells nothing it may not tell."""
        lines = self.lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertRegex(lines[0], f"^{WHEN}{wanted}$")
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
        earlier = "2026-12-22 10:00:00,000 Piece 蟹.howl.txt left out: not text\n"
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
            self.assertRegex((Path(folder) / LOG).read_text("utf8"), f"^{WHEN}Something later\n$")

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
