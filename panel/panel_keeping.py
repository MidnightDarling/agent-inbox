"""Keeping the panel's settings: one file in the data folder, written whole, always from what it holds at that moment."""
import json
import os
from pathlib import Path
import tempfile
import threading

from panel_prefs import load, settings_in, written

# The panel's own settings. The old panel's file is read once, on the first run, and never written.
OWN = "panel.json"
OLD = "settings.json"
# How often a change is begun again because another panel wrote the settings while it was at work.
TURNS = 3


class Kept:
    """The settings in one data folder, as a panel goes by them."""

    def __init__(self, folder):
        self.folder = folder
        own = folder / OWN
        self._prefs = load(own) if own.is_file() else load(folder / OLD)
        self._lock = threading.Lock()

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
        """Go by the settings as their file holds them now: another panel may have written them since this one read them."""
        prefs = self.on_file()
        with self._lock:
            self._prefs = prefs

    def change(self, alter):
        """Keep the settings as `alter` makes them from what their file holds now, and answer them.

        Nothing is taken from what this panel read when it started: another panel on the same folder may have
        written since. Settings written while this is at work are read again, not written over, and a file that
        cannot be read is an error and is left as it is. `alter` is called with the settings locked, so it must
        not ask this service for anything.
        """
        own = self.folder / OWN
        with self._lock:
            for _ in range(TURNS):
                before = written(own)
                prefs = alter(self._held(before))
                if written(own) == before:
                    self._keep(prefs)
                    return dict(prefs)
        raise OSError("the settings were being written by another panel")

    def remember(self, name, value):
        """Keep one fact about the window, such as whether it stays on top."""
        with self._lock:
            self._keep({**self._prefs, name: value})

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
