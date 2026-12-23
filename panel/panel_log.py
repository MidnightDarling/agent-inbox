"""`panel.log`: what went wrong, in a file beside the panel's history that a user can hand to whoever is asked for help.

A line says when, where and what kind of error, and nothing else. PRIVACY.md promises that: what is said there and what is done here
have to stay the same. Our own modules see to it themselves: they write with `logging.warning`, and of an error only its kind,
`type(error).__name__`. The window library writes down all that an error has to tell, such as a path with the name of the user's account
in it, or the value that was wrong. So of a message that is not ours only the place and the kind of error get into the file. What
that library shows on the terminal stays as it is.

Earlier versions wrote those messages down whole. What they left in the file is cleared once, by the first start of this one. That is
the case in a folder named with `--data=`, and where the program was run from source; 1.0.0 had its usual log in the folder `AgentInbox`,
where nothing is touched.
"""
from contextlib import suppress
import logging
import os
from pathlib import Path
import re
import sys
import tempfile
import traceback

from panel_lock import alone

LOG = "panel.log"
# How the file begins. An earlier version began it with a message, and every message begins with its time.
FIRST = "What went wrong in Howlbox: when, where and what kind of error.\n"
MESSAGE = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3} ")
# Other files of the panel, one of which lies beside every log that an earlier version wrote.
BESIDE = ("inbox.sqlite", "panel.json")
# The names of the two folders that our own modules lie in, from source and in the app alike.
OURS = ("panel", "howlbox")


def begin(folder):
    """Write down in `folder` what goes wrong from now on."""
    # Where the log is a link, it is the file it leads to that counts.
    path, trouble = (folder / LOG).resolve(), None
    try:
        if _old(folder, path):
            with alone(folder):
                # Another panel may have cleared it meanwhile, and written something down since.
                if _old(folder, path):
                    _clear(path)
    except OSError as error:
        trouble = type(error).__name__
    # The name of a gallery piece need not be proper text. What cannot be written as it is must not cost the line.
    handler = File(path, encoding="utf8", errors="backslashreplace")
    handler.setLevel(logging.WARNING)
    handler.setFormatter(Line())
    logging.getLogger().addHandler(handler)
    if trouble:
        logging.warning("What an earlier version left in %s could not be cleared, and that is tried again at the next start: %s", LOG, trouble)


def _old(folder, path):
    """Whether the log is one that an earlier version wrote.

    That began it with a message, but so does many another program, for the time at its head is how Python writes it. The folder can be
    any that was named with `--data=`: where no other file of ours lies beside the log, it is not ours.
    """
    if not path.is_file():
        return False
    with path.open(encoding="utf8", errors="replace") as file:
        head = file.read(len("2026-12-23 00:00:00,000 "))
    return MESSAGE.match(head) is not None and any((folder / name).exists() for name in BESIDE)


def _clear(path):
    """Put a new log in the place of an old one.

    It is made first, so that where there is no room for it the old one stays: a panel needs a log to start. And it is a file of its
    own, not the old one emptied: an earlier version that is still running goes on writing into the old one, which nobody sees any more.
    """
    handle, new = tempfile.mkstemp(dir=path.parent, suffix=".log")
    try:
        with os.fdopen(handle, "w", encoding="utf8") as file:
            file.write(FIRST)
        os.replace(new, path)
    except OSError:
        Path(new).unlink(missing_ok=True)
        raise


class File(logging.FileHandler):
    """The log. One that holds nothing yet begins with what it is."""

    def _open(self):
        file = super()._open()
        # A start must not fail over this. On a full disk it waits for the next message, and where the log leads to is not always a file.
        with suppress(OSError):
            if not file.tell():
                file.write(FIRST)
                file.flush()
        return file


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
