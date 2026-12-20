"""Keeping the panel's settings: one file in the data folder, written whole.

More than one panel can be open on the same folder. So every write is a change made to what the file holds at that
moment, never a copy of what a panel read earlier, and only one panel at a time makes one.
"""
from contextlib import contextmanager, suppress
import json
import logging
import os
from pathlib import Path
import sys
import tempfile
import threading
import time

from panel_prefs import load, page_settings, parsed, settings_in, shown, written

# The panel's own settings. The old panel's file is read once, on the first run, and never written.
OWN = "panel.json"
OLD = "settings.json"
# The empty file whose lock is held while the settings are changed. It is never deleted: a lock on a deleted file keeps nobody out.
LOCK = "panel.lock"
# The seconds a change waits for that lock, and between two tries. A change takes a few thousandths of a second.
LIMIT, AGAIN = 1, .01
# How often a change is begun again because the settings were written while it was at work, by someone without the lock.
TURNS = 3


def _take(file):
    """Take the lock, or raise BlockingIOError or PermissionError at once while another has it."""
    if sys.platform == "win32":
        import msvcrt

        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _give_back(file):
    if sys.platform == "win32":
        import msvcrt

        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(file, fcntl.LOCK_UN)


def _wait(file):
    """Take the lock, waiting for whoever has it for as long as LIMIT says."""
    until = time.monotonic() + LIMIT
    while True:
        try:
            return _take(file)
        except (BlockingIOError, PermissionError):
            if time.monotonic() >= until:
                raise
        time.sleep(AGAIN)


def _locked(folder):
    """The lock's file with the lock taken, or None where it cannot be had."""
    file = None
    try:
        file = open(folder / LOCK, "ab")
        _wait(file)
        return file
    except OSError as error:
        logging.warning("The settings are changed without their lock: %s", type(error).__name__)
        if file:
            file.close()
        return None


@contextmanager
def alone(folder):
    """Hold the lock on a folder's settings, so that no other panel changes them meanwhile.

    The system takes the lock back from a program that ends. Where it cannot be had all the same (a program that
    hangs, a disk that knows no locks) that is written down and the change goes ahead without it: a user must always
    be able to disconnect an app.
    """
    file = _locked(folder)
    try:
        yield
    finally:
        if file:
            # Closing the file gives the lock back too, so a change that was made does not fail over this.
            with file, suppress(OSError):
                _give_back(file)


class Kept:
    """The settings in one data folder, as a panel goes by them."""

    def __init__(self, folder):
        self.folder = folder
        own = folder / OWN
        self._prefs = load(own) if own.is_file() else load(folder / OLD)
        # Goes up whenever this panel comes to go by other settings, so that of two sets the newer one can be told.
        self._revision = 0
        # What the page was last told of them, by a snapshot or by the answer to a save.
        self._told = None
        # The kind of error the settings' file last could not be read for, so that it is written down once.
        self._unread = None
        self._lock = threading.Lock()

    def prefs(self):
        with self._lock:
            return dict(self._prefs)

    def for_page(self):
        """The settings this panel goes by, and the same as the page is told them, with their number.

        A higher number is a later set: a snapshot can reach the page after the answer to a later save, and must
        not undo it there.
        """
        with self._lock:
            self._told = shown(self._prefs)
            return dict(self._prefs), {**page_settings(self._prefs), "revision": self._revision}

    def told(self):
        """What the page was last told of the settings, as `shown` gives it, or None before the first time."""
        with self._lock:
            return self._told

    def _go_by(self, prefs):
        """Go by these settings from now on. Called with the settings locked."""
        self._prefs, self._revision = prefs, self._revision + 1

    def _held(self, text):
        return self._prefs if text is None else settings_in(text)

    def on_file(self):
        """The settings as their file holds them now, which is what the next start goes by. A file that cannot be read is an error."""
        with self._lock:
            return dict(self._held(written(self.folder / OWN)))

    def renew(self):
        """Go by the settings as their file holds them now: another panel may have written them since this one read them.

        A file that cannot be read (OSError), or that holds no settings just then (ValueError), changes nothing.
        """
        with self._lock:
            text = written(self.folder / OWN)
            prefs = self._prefs if text is None else parsed(text)
            if prefs != self._prefs:
                self._go_by(prefs)

    def follow(self):
        """Go by the settings' file as `renew` does, and answer the settings. Where that fails the last known ones stand."""
        kind = None
        try:
            self.renew()
        except (OSError, ValueError) as error:
            kind = type(error).__name__
        with self._lock:
            if kind and kind != self._unread:
                logging.warning("The settings could not be read, so the last known ones stand: %s", kind)
            self._unread = kind
            return dict(self._prefs)

    def change(self, alter):
        """Keep the settings as `alter` makes them from what their file holds now, and answer them.

        Nothing is taken from what this panel read when it started: another panel on the same folder may have
        written since. The others wait until this is done (`alone`). Settings written all the same while this is at
        work are read again, not written over, and a file that cannot be read is an error and is left as it is.
        `alter` is called with the settings locked, so it must not ask this service for anything.
        """
        own = self.folder / OWN
        with self._lock, alone(self.folder):
            for _ in range(TURNS):
                before = written(own)
                prefs = alter(self._held(before))
                if written(own) == before:
                    self._keep(prefs)
                    return dict(prefs)
        raise OSError("the settings were being written by another panel")

    def remember(self, name, value):
        """Keep one fact about the window, such as whether it stays on top."""
        self.change(lambda prefs: {**prefs, name: value})

    def _keep(self, prefs):
        """Write the settings, and only then go by them: a write that fails leaves everything as it was."""
        handle, name = tempfile.mkstemp(dir=self.folder, suffix=".json")
        try:
            with os.fdopen(handle, "w", encoding="utf8") as file:
                json.dump(prefs, file, ensure_ascii=False, indent=1)
            os.replace(name, self.folder / OWN)
        except OSError:
            Path(name).unlink(missing_ok=True)
            raise
        self._go_by(prefs)
