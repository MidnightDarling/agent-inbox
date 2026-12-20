"""Keeping the panel's settings: one file in the data folder, written whole.

More than one panel can be open on the same folder. So every write is a change made to what the file holds at that
moment, never a copy of what a panel read earlier, and only one panel at a time makes one.
"""
from contextlib import suppress
import json
import os
from pathlib import Path
import tempfile
import threading

from panel_lock import alone
from panel_prefs import load, settings_in, written

# The panel's own settings. The old panel's file is read once, on the first run, and never written.
OWN = "panel.json"
OLD = "settings.json"
# How often a change is begun again because the settings were written while it was at work, by someone without the lock.
TURNS = 3


class Kept:
    """The settings in one data folder, as a panel goes by them."""

    def __init__(self, folder):
        self.folder = folder
        own = folder / OWN
        self._prefs = load(own) if own.is_file() else load(folder / OLD)
        self._lock = threading.Lock()
        # Whether the settings could not be read again when they should have been: until they are, no vendor is asked.
        self._unsure = False

    def prefs(self):
        with self._lock:
            return dict(self._prefs)

    def _held(self, text):
        return self._prefs if text is None else settings_in(text)

    def on_file(self):
        """The settings as their file holds them now, which is what the next start goes by. A file that cannot be read is an error."""
        with self._lock:
            return dict(self._held(written(self.folder / OWN)))

    def renew(self):
        """Go by the settings as their file holds them now: another panel may have written them since this one read them.

        A file that cannot be read is an error. The settings then stay as they were, but leave to ask a vendor may
        have been taken back meanwhile, so no vendor is asked until the file could be read: every look tries again.
        """
        with self._lock:
            try:
                prefs = self._held(written(self.folder / OWN))
            except OSError:
                self._unsure = True
                raise
            self._prefs, self._unsure = prefs, False

    def _sure(self):
        """The settings to go by, and whether it is sure that they are still the file's.

        After a renewal that failed, the file is read again first. Both are answered as of one moment, so that a
        look never uses leave it read before the settings were sure.
        """
        if self._unsure:
            with suppress(OSError):
                self.renew()
        with self._lock:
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
        self._prefs = prefs
