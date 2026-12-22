"""Whether a newer Howlbox is out.

Once a day the panel looks up where the address of Howlbox's newest release leads, which names its version.
This is the one thing the program itself asks of the network, and setup has a switch for it. The request tells nothing
about the user or the computer (`landing.py` in src/howlbox). Nothing is downloaded and nothing is installed: the page
shows a small sign, and from there the user can go to the download page in the browser, or skip that version.

PRIVACY.md tells the users about it. What is said there and what is done here have to stay the same.
"""
import json
import logging
import os
from pathlib import Path
import queue
import re
import tempfile
import threading
import time

import alerts
from panel_lock import alone
import system

# Where Howlbox's newest release is. Every copy that was given away asks this address for as long as it is used, so
# releases have to go on appearing there (RELEASE.md). It has to be in a repository that everybody can open: for a private
# one GitHub answers everybody else that there is nothing, and no copy would ever hear of a release.
PAGE = "https://github.com/MidnightDarling/agent-inbox/releases/latest"
VERSION = r"[0-9]{1,4}(?:\.[0-9]{1,4}){2}"
# Where that leads: to the newest release that is no trial build. The repository's name may change, the owner may not.
RELEASE = re.compile(rf"https://github\.com/MidnightDarling/[A-Za-z0-9._-]+/releases/tag/v({VERSION})")
# When to look next and the newest version known, beside the panel's settings.
FILE = "update.json"
HOUR = 3600
DAY = 24 * HOUR
# Seconds after an answer in which it stands, however often the user asks.
SOONEST = 15
# No time a clock can show lies beyond this one.
NEVER = 1e11
THREAD = "new version"
# What is being done when something goes wrong, as the log says it.
LOOKING = "The newest version could not be looked up"
KEEPING = "When to look for a newer version could not be written down"


def number(address):
    """The version that the address of a release names, or None where it is not the address of one of our releases."""
    found = RELEASE.fullmatch(address) if isinstance(address, str) else None
    return found[1] if found else None


def is_version(value):
    return isinstance(value, str) and re.fullmatch(VERSION, value) is not None


def newer(version, other):
    return [int(part) for part in version.split(".")] > [int(part) for part in other.split(".")]


def due(following, now):
    """Whether it may be time to look, by the time of the next look. One more than a day ahead was written by a clock that
    has been put back since."""
    return following is None or not 0 < following - now <= DAY


def booked(following, now):
    """The time of the next look, to be written down before one is made at `now`.

    Without an answer the next try is an hour away. On the very first start it is a day away, for whoever has just come
    has the newest version, and a day to switch this off. So it is after the clock was put back, which is no reason to look.
    """
    if not due(following, now):
        return following
    return now + HOUR if following is not None and following <= now else now + DAY


def _aside(job):
    threading.Thread(target=job, name=THREAD, daemon=True).start()


class Updates:
    """The newest version as it was last looked up, and when to look again.

    `reach` answers where an address leads, `ours` is the version that is running, and `aside` runs a look on a thread
    of its own, so that a slow answer holds nothing up.
    """

    def __init__(self, folder, reach=None, clock=time.time, ours=None, aside=_aside):
        self._folder = Path(folder)
        self._path = self._folder / FILE
        self._reach = reach or (lambda address: system.leads_to(address))
        self._clock = clock
        self._ours = ours or alerts.VERSION
        self._aside = aside
        # What the file said when this panel last read or wrote it, and what this panel goes by. The two differ only while
        # something could not be written down.
        self._held = self._next, self._latest = self._read() or (None, None)
        # The version that whoever asks `daily` knows of already.
        self._known = self._latest
        # When the last answer came, and whether it named a release.
        self._answer = None
        # What went wrong last, by what was being done, so that the same trouble is written down once.
        self._trouble = {}
        self._lock, self._one = threading.Lock(), threading.Lock()

    def told(self, skipped=None):
        """What the page is told: the newer version that is out and whether the user skipped it, or None when there is none."""
        latest = self._latest
        if latest is None or not newer(latest, self._ours):
            return None
        return {"version": latest, "skipped": is_version(skipped) and not newer(latest, skipped)}

    def daily(self, on):
        """Look if a day has passed since the last look and the user lets it (`on`). Called at every look at the records.

        Answers whether another version is known now than at the last call, be it from this panel or from another one.
        """
        with self._lock:
            self._follow()
        if on and self._book():
            self._aside(self.look)
        with self._lock:
            changed, self._known = self._latest != self._known, self._latest
        return changed

    def look(self):
        """Look now, and answer whether the newest version could be learned. Looks take turns, and an answer stands for a moment."""
        with self._one:
            when, named = self._answer or (None, False)
            return named if when is not None and 0 <= self._clock() - when < SOONEST else self._ask()

    def look_until(self, stopped):
        """`look` for the user, who may quit meanwhile: once `stopped` is set nobody waits for the answer any more, nor does
        the program, whose end a thread that waits would hold up."""
        came = queue.SimpleQueue()
        threading.Thread(target=lambda: came.put(self.look()), name=THREAD, daemon=True).start()
        while not stopped.is_set():
            try:
                return came.get(timeout=.1)
            except queue.Empty:
                continue
        return False

    def _follow(self):
        """Go by what the file says where that has changed since this panel read or wrote it: another panel has looked meanwhile."""
        said = self._read()
        if said and said != self._held:
            self._held = self._next, self._latest = said

    def _change(self, alter):
        """Go by what `alter` makes of the time of the next look and the newest version known, and write it down.

        Nobody else writes between the reading and the writing (`alone`), so no panel writes over what another has just
        found. Answers what was known before, or None where nothing could be written down.
        """
        with self._lock:
            trouble = None
            try:
                with alone(self._folder):
                    self._follow()
                    self._write(alter(self._next, self._latest))
            except OSError as error:
                trouble = type(error).__name__
            self._note(KEEPING, trouble)
            before = self._next, self._latest
            self._next, self._latest = alter(*before)
            return None if trouble else before

    def _book(self):
        """Whether to look now. If so it is written down first, so that neither the next start nor another panel looks again.

        What cannot be written down is not looked up: the next start would not know of it.
        """
        now = int(self._clock())
        if not due(self._next, now):
            return False
        before = self._change(lambda following, latest: (booked(following, now), latest))
        return before is not None and before[0] is not None and before[0] <= now

    def _ask(self):
        try:
            named = number(self._reach(PAGE))
        except Exception as error:  # Whatever keeps the answer away, the panel goes on without it.
            self._note(LOOKING, type(error).__name__)
            soon = int(self._clock()) + HOUR
            # Before the first start is settled there is no time that could be put off.
            self._change(lambda following, latest: (following if following is None else max(following, soon), latest))
            return False
        self._note(LOOKING, None if named else "no release was named")
        self._answer = self._clock(), named is not None
        tomorrow = int(self._clock()) + DAY
        # An answer that names no release, as when GitHub is too busy, is that day's look all the same. It takes nothing
        # away from what is known, here or by another panel.
        self._change(lambda following, latest: (tomorrow, named or latest))
        return named is not None

    def _note(self, doing, trouble):
        """Write down what went wrong, once for as long as it goes wrong in the same way. None says that it went well."""
        if trouble and trouble != self._trouble.get(doing):
            logging.warning("%s: %s", doing, trouble)
        self._trouble[doing] = trouble

    def _read(self):
        """When to look next and the newest version known, as the file has them, or None where it holds nothing of the kind."""
        try:
            kept = json.loads(self._path.read_text("utf8"))
            following, latest = kept["next"], kept["latest"]
        except (OSError, ValueError, TypeError, KeyError, RecursionError):
            return None
        sound = type(following) in (int, float) and 0 <= following < NEVER and (latest is None or is_version(latest))
        return (following, latest) if sound else None

    def _write(self, known):
        """Write down when to look next and the newest version known, whole, unless the file says just that already."""
        if known == self._held:
            return
        handle, name = tempfile.mkstemp(dir=self._folder, suffix=".json")
        try:
            with os.fdopen(handle, "w", encoding="utf8") as file:
                json.dump(dict(zip(("next", "latest"), known)), file)
            os.replace(name, self._path)
        except OSError:
            Path(name).unlink(missing_ok=True)
            raise
        self._held = known


class Asks:
    """What the page may ask of its window about a newer version. The window's bridge (app.py) takes this in.

    `_service` is the link to the real records, or None with made-up data: then nothing is asked, opened or kept.
    """

    _service = None

    def look(self):
        """Look now whether a newer version is out."""
        return self._service.look() if self._service else None

    def skip(self, version):
        """Say no more of this version."""
        return self._service.skip(version) if self._service else None

    def download(self):
        """Open the download page in the browser. Its address is ours: neither the page nor the network has a say in it."""
        if not self._service:
            return None
        system.open_uri(PAGE)
        return True
