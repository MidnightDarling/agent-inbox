"""Keeping the panel's settings: one file in the data folder, written whole.

More than one panel can be open on the same folder. So every write is a change made to what the file holds at that
moment, never a copy of what a panel read earlier, and only one panel at a time makes one.
"""
from contextlib import closing
import json
import logging
import os
from pathlib import Path
import sqlite3
import tempfile
import threading

from panel_lock import alone
from panel_prefs import load, page_settings, parsed, settings_in, shown, written

# The panel's own settings. An earlier Agent Inbox settings file is read once, on the first run, and never written.
OWN = "panel.json"
OLD = "settings.json"
LEGACY_DIR = "AgentInbox"
HISTORY = "inbox.sqlite"
CARRIED = (OWN, OLD, "wake-last.txt", "wake-seen.json", "first-run-seen.txt", "claude-usage.json")
MARKERS = (HISTORY, OWN, OLD, "first-run-seen.txt")
# How often a change is begun again because the settings were written while it was at work, by someone without the lock.
TURNS = 3


def migrate_from_legacy(folder):
    """Carry history and settings over once from a sibling AgentInbox folder when Howlbox has none yet.

    The Howlbox gallery subfolder may already exist before the panel's first start after renaming, so migration checks
    for the panel's own state files rather than folder existence, and copies atomically without altering AgentInbox.
    """
    folder = Path(folder)
    old = folder.with_name(LEGACY_DIR)
    if old == folder or not old.is_dir() or any((folder / name).exists() for name in MARKERS):
        return False
    folder.mkdir(parents=True, exist_ok=True)
    copied = False
    old_db = old / HISTORY
    if old_db.is_file():
        handle, tmp = tempfile.mkstemp(dir=folder, suffix=".sqlite")
        os.close(handle)
        try:
            with closing(sqlite3.connect(old_db.as_uri() + "?mode=ro", uri=True, timeout=2)) as src, \
                    closing(sqlite3.connect(tmp)) as dst:
                src.backup(dst)
            os.replace(tmp, folder / HISTORY)
            copied = True
        except (OSError, sqlite3.Error) as error:
            Path(tmp).unlink(missing_ok=True)
            logging.warning("History in %s could not be carried over: %s", old_db.name, type(error).__name__)
    for name in CARRIED:
        src = old / name
        if not src.is_file() or (folder / name).exists():
            continue
        handle, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
        try:
            data = src.read_bytes()
            with os.fdopen(handle, "wb") as out:
                out.write(data)
            os.replace(tmp, folder / name)
            copied = True
        except OSError as error:
            Path(tmp).unlink(missing_ok=True)
            logging.warning("File %s could not be carried over: %s", name, type(error).__name__)
    return copied


class Kept:
    """The settings in one data folder, as a panel goes by them."""

    def __init__(self, folder):
        self.folder = folder
        own = folder / OWN
        self._prefs = load(own) if own.is_file() else load(folder / OLD)
        # Goes up whenever this panel comes to go by other settings, so that of two sets the newer one can be told.
        self._revision = 0
        # What the page was last told of them, by a snapshot or by the answer to a save, and what they were at the
        # last snapshot. Only a snapshot brings the replies and the usage that go with them.
        self._told = self._pictured = None
        # The kind of error the settings' file last could not be read for, so that it is written down once.
        self._unread = None
        self._lock = threading.Lock()
        # Whether the settings could not be read again when they should have been: until they are, no vendor is asked.
        self._unsure = False

    def prefs(self):
        with self._lock:
            return dict(self._prefs)

    def for_page(self, snapshot=False):
        """The settings this panel goes by, and the same as the page is told them, with their number: in a `snapshot`, or on their own.

        A higher number is a later set: a snapshot can reach the page after the answer to a later save, and must
        not undo it there.
        """
        with self._lock:
            self._told = shown(self._prefs)
            if snapshot:
                self._pictured = self._told
            return dict(self._prefs), {**page_settings(self._prefs), "revision": self._revision}

    def page_is_behind(self):
        """Whether the page was last told other settings than this panel goes by, or has the replies and usage that went with others."""
        with self._lock:
            now = shown(self._prefs)
            return now != self._told or now != self._pictured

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

        A file that cannot be read (OSError), or that holds no settings just then (ValueError), is an error. The
        settings then stay as they were, but leave to ask a vendor may have been taken back meanwhile, so no vendor
        is asked until the file could be read. No file at all is none: there is nothing in it to have missed.
        """
        with self._lock:
            try:
                text = written(self.folder / OWN)
                prefs = self._prefs if text is None else parsed(text)
            except (OSError, ValueError):
                self._unsure = True
                raise
            self._unsure = False
            if prefs != self._prefs:
                self._go_by(prefs)

    def follow(self):
        """Go by the settings' file as `renew` does. Answers the settings, and whether it is sure that they are the file's.

        Where the file cannot be read the last known settings stand, and they are not sure. Both are answered as of
        one moment, so that leave to ask a vendor is never used together with a certainty that came later.
        """
        kind = None
        try:
            self.renew()
        except (OSError, ValueError) as error:
            kind = type(error).__name__
        with self._lock:
            if kind and kind != self._unread:
                logging.warning("The settings could not be read, so the last known ones stand: %s", kind)
            self._unread = kind
            return dict(self._prefs), not self._unsure

    def change(self, alter):
        """Keep the settings as `alter` makes them from what their file holds now, and answer them.

        Nothing is taken from what this panel read when it started: another panel on the same folder may have
        written since. Other panels that change them wait until this is done (`alone`), from the reading to the
        writing, and one that has waited too long is refused (`Busy`, an OSError) with nothing written. Settings
        written all the same while this is at work are read again, not written over, and a file that cannot be read
        is an error and is left as it is. `alter` is called with the settings locked, so it must not ask this
        service for anything.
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

    def undisturbed(self, act):
        """Call `act` with the settings as their file holds them now, and let no other panel change them until it is done.

        It waits for a panel that is changing them as `change` does, and gives up as that does. A file that cannot be
        read, or that holds no settings just then, is an error (OSError, ValueError), and no file holds none. What this
        panel goes by stays as it is, so its own lock is left alone: `change` holds that one while it waits for this one.
        """
        with alone(self.folder):
            text = written(self.folder / OWN)
            act({} if text is None else parsed(text))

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
