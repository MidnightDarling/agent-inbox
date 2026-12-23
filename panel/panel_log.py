"""`panel.log`: what went wrong, in a file beside the panel's history that a user can hand to whoever is asked for help.

A line says when, where and what kind of error, and nothing else. PRIVACY.md promises that: what is said there and what is done here
have to stay the same. Our own modules see to it themselves: they write with `logging.warning`, and of an error only its kind,
`type(error).__name__`. The window library writes down all that an error has to tell, such as a path with the name of the user's account
in it, or the value that was wrong. So of a message that is not ours only the place and the kind of error get into the file. What
that library shows on the terminal stays as it is.
"""
import logging
from pathlib import Path
import sys
import traceback

LOG = "panel.log"
# The names of the two folders that our own modules lie in, from source and in the app alike.
OURS = ("panel", "howlbox")


def begin(folder):
    """Write down in `folder` what goes wrong from now on."""
    # The name of a gallery piece need not be proper text. What cannot be written as it is must not cost the line.
    handler = logging.FileHandler(folder / LOG, encoding="utf8", errors="backslashreplace")
    handler.setLevel(logging.WARNING)
    handler.setFormatter(Line())
    logging.getLogger().addHandler(handler)


class Line(logging.Formatter):
    """One line for each message, with its time. No stack gets in, whoever hands one over."""

    def format(self, record):
        # Our own modules write through the root of all logs. A library has a log of its own.
        ours = record.name == logging.root.name
        return f"{self.formatTime(record)} {record.getMessage() if ours else _told(record)}"


def _told(record):
    """What may be told of a message that is not ours: who wrote it, the place to look at, and the kind of error.

    What it says stays out, and so does the name of its log: the window library calls one of its logs by the path of a file. Where the
    library itself was told of an error only in words, as on Windows when the web engine does not start, there is no kind to tell.
    """
    # The library gives most errors as text. While it does so the error itself is still being dealt with, and is asked for its kind.
    error = record.exc_info[1] if record.exc_info else sys.exception()
    file, line, function = _ours(error) or (record.filename, record.lineno, record.funcName)
    who = "The window library" if "webview" in record.name else "A library"
    # The file outlives an upgrade, and the number of a line does not: by the function the place is found in any version.
    return f"{who}, {file} line {line}, in {function}: {record.levelname.lower() if error is None else type(error).__name__}"


def _ours(error):
    """The last place in our own code that an error came through: the name of a file, a line and a function. None where it did not."""
    way = traceback.walk_tb(None if error is None else error.__traceback__)
    places = [(Path(frame.f_code.co_filename), line, frame.f_code.co_qualname) for frame, line in way]
    return next(((path.name, line, function) for path, line, function in reversed(places) if path.parent.name in OURS), None)
