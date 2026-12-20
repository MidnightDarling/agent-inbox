"""The panel's link to the real records.

It reuses what the project already has, unchanged: the readers that find each app's replies,
the store that keeps them, the checks that mark a reply read once it was seen in its own app,
the sounds, and the usage figures. Nothing here draws anything or uses the network.

An app is read only once the user has connected it: an app that is not ticked in the setup
view is never read at all.
"""
from contextlib import closing, suppress
import json
import logging
import os
from pathlib import Path
import sys
import tempfile
import threading
import time

# The shared modules live beside the panel's folder.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import alerts  # noqa: E402
import feeds  # noqa: E402
import grok  # noqa: E402
import system  # noqa: E402
import usage  # noqa: E402
import usage_antigravity  # noqa: E402
import usage_codex  # noqa: E402
from desktop_feeds import Kimi, hermes, zcode  # noqa: E402
from questions import Questions  # noqa: E402
from receipts import Receipts  # noqa: E402

from panel_links import address, jump  # noqa: E402,F401
from panel_asking import Asked  # noqa: E402
from panel_lock import alone  # noqa: E402
from panel_shapes import bot_looks, reply, usage_entry  # noqa: E402
from panel_prefs import IDS, allowed as _allowed, allowing, connected as _connected, load as _load, merged, page_settings, settings_in, written  # noqa: E402

# The order the panel shows the apps in.
SHOWN = ("claude", "gpt", "ag", "kimi", "zcode", "hermes", "grok")
GROK = IDS.index("grok")
# The panel's own settings. The old panel's file is read once, on the first run, and never written.
OWN = "panel.json"
OLD = "settings.json"
# Seconds between two looks at the records, as in the old panel.
PAUSE = 2.5
# How many replies of one app are handed to the page.
NEWEST = 50
LONGEST_KEY = 400
# How often a change is begun again because another panel wrote the settings while it was at work.
TURNS = 3


# What reads each app's usage from the records it leaves on this computer, by the app's place in feeds.NAMES.
FIGURES = {0: usage_codex.codex, 2: usage.claude}
# What asks an app's vendor for its usage, through the vendor's own tool. Only for an app the user has allowed.
ASKING = {1: usage_antigravity.read}
# What finds that tool on this computer. Where it is missing there is nothing to allow, so the switch is not offered.
TOOLS = {1: usage_antigravity.find}


def readers():
    """What finds each app's replies, in the order of feeds.NAMES."""
    return (feeds.gpt, feeds.antigravity, feeds.Claude().scan, zcode, Kimi().scan, hermes, grok.Grok().scan)


def _key(value):
    if not isinstance(value, str) or not 0 < len(value) <= LONGEST_KEY:
        raise ValueError("not a reply's key")
    return value


class Service:
    """The records behind one panel.

    `folder` holds the panel's history and settings; `figures` maps an app to what reads its usage from this
    computer, `asking` an app to what asks its vendor for it, `tools` such an app to what finds the vendor's
    tool, and `roster` reads Grok's bots.
    """

    def __init__(self, folder=None, figures=None, roster=grok.bots, asking=None, tools=None):
        self.folder = Path(folder) if folder else system.data_dir()
        self.folder.mkdir(parents=True, exist_ok=True)
        own = self.folder / OWN
        self._prefs = _load(own) if own.is_file() else _load(self.folder / OLD)
        self._lock = threading.Lock()
        # Whether the settings could not be read again when they should have been: until they are, no vendor is asked.
        self._unsure = False
        self._errors = {}
        self._usage = None
        # Which apps were connected at the last look, and since when each app connected later has been.
        self._was = None
        self._since = {}
        self._figures = FIGURES if figures is None else figures
        self._roster = roster
        self._looks = {}
        self._asking = {app: Asked(reader) for app, reader in (ASKING if asking is None else asking).items()}
        self._tools = (TOOLS if asking is None else {}) if tools is None else tools
        self.started = time.time()
        self.stopped = threading.Event()
        self._player = alerts.Player(lambda text: logging.warning("%s", text))

    def store(self):
        """A connection to the reply store, for the thread that asks for it."""
        return feeds.Store(self.folder / "inbox.sqlite")

    def prefs(self):
        with self._lock:
            return dict(self._prefs)

    def snapshot(self):
        """Everything the page shows, for the connected apps only."""
        prefs, _ = self._sure()
        connected = [app for app, on in enumerate(_connected(prefs)) if on]
        with closing(self.store().c) as connection:
            rows = [connection.execute("select * from notes where app=? order by at desc,rowid desc limit ?", (app, NEWEST)).fetchall()
                    for app in connected]
        bots = self._bots() if GROK in connected else {}
        replies = sorted((reply(feeds.Note(*row), bots) for group in rows for row in group), key=lambda item: -item["at"])
        may = {app for app, on in enumerate(_allowed(prefs)) if on}
        entries = {IDS[app]: usage_entry(windows) for app, windows in self._usages(connected).items() if windows}
        # An app that could ask its vendor, and has not been allowed to, is offered the switch that allows it.
        entries.update({IDS[app]: {"windows": [], "askable": True} for app in self._asking
                        if app in connected and app not in may and self._able(app)})
        return {
            "version": alerts.VERSION,
            "apps": [{"id": name, "name": feeds.NAMES[IDS.index(name)]} for name in SHOWN],
            "replies": replies,
            "usage": entries,
            # Figures an app leaves on this computer need no further permission than connecting it.
            "usageAllowed": {IDS[app]: True for app in [*self._figures, *may]},
            "defaults": {"tones": dict(zip(IDS, alerts.DEFAULT_TONES))},
            # The sounds this program can play; the page offers no others.
            "tones": list(alerts.TONE_NAMES),
            "settings": page_settings(prefs),
            "pinned": prefs.get("pinned", True) is not False,
        }

    def _bots(self):
        """Each bot's look. Grok rewrites its list after every change, so a list caught half-written keeps the looks we have."""
        looks = self._attempt(GROK, "bots", lambda: bot_looks(self._roster()))
        with self._lock:
            if looks is not None:
                self._looks = looks
            return self._looks

    def _usages(self, connected):
        """The usage figures of each connected app, by the app's place in feeds.NAMES.

        Figures an app leaves on this computer are read. A vendor is only asked when the user has allowed it for that
        app, no more often than the asking allows, and by what the settings say just before: the leave may have been
        taken back, or the settings become unsure, during this look. While they are unsure no vendor is asked.
        """
        local = {app: tuple(self._attempt(app, "usage", reader) or ()) for app, reader in self._figures.items() if app in connected}
        prefs, sure = self._sure()
        may = {app for app in connected if _connected(prefs)[app] and _allowed(prefs)[app]} if sure else set()
        # An answer is kept between two questions, so each look leaves out what has gone out of date since it was given.
        now = time.time()
        asked = {app: tuple(kept for window in asking.get() if (kept := usage.present(window, now)) is not None)
                 for app, asking in self._asking.items() if app in may}
        return {**local, **asked}

    def _able(self, app):
        """Whether the vendor's tool an app would ask through is on this computer."""
        tool = self._tools.get(app)
        return tool is None or tool() is not None

    def usage_route(self, name):
        """How an app's usage is had: "here" from what it leaves on this computer, "asks" through its vendor's own tool where that is here, else None."""
        app = IDS.index(name)
        if app in self._figures:
            return "here"
        return "asks" if app in self._asking and self._able(app) else None

    def allow(self, name):
        """Let one app ask its vendor for usage: only a connected app that is offered the switch.

        Allowing an app that is allowed already changes nothing, so it cannot bring the next question forward.
        """
        if not isinstance(name, str) or name not in IDS or IDS.index(name) not in self._asking:
            raise ValueError("not an app that asks for its usage")
        app = IDS.index(name)
        with self._lock:
            if not _connected(self._prefs)[app] or not self._able(app):
                raise ValueError("not an app that can be allowed now")
            if not _allowed(self._prefs)[app]:
                self._keep(allowing(self._prefs, app))
        return True

    def read(self, key):
        """Mark one reply read."""
        with closing(self.store().c) as connection, connection:
            connection.execute("update notes set unread=0 where k=?", (_key(key),))
        return True

    def open(self, key):
        """Mark a reply read and open its conversation in its own app."""
        with closing(self.store().c) as connection:
            row = connection.execute("select * from notes where k=?", (_key(key),)).fetchone()
        if not row:
            return False
        self.read(key)
        threading.Thread(target=jump, args=(feeds.Note(*row),), daemon=True).start()
        return True

    def save(self, settings):
        """Keep the page's settings, in the panel's own file."""
        with self._lock:
            self._keep(merged(self._prefs, settings))
        return True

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
        writing; settings written all the same while this is at work are read again, not written over, and a file
        that cannot be read is an error and is left as it is. `alter` is called with the settings locked, so it
        must not ask this service for anything.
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

    def _attempt(self, app, step, call):
        """Run one step of looking at an app. A step that fails must not stop the others: say so once, and go on."""
        try:
            result = call()
        except Exception as error:
            if self._errors.get((app, step)) != type(error).__name__:
                logging.warning("%s, %s: %s", feeds.NAMES[app], step, type(error).__name__)
            self._errors[app, step] = type(error).__name__
            return None
        self._errors.pop((app, step), None)
        return result

    def _reconnect(self, store, connected):
        """An app connected while the panel runs starts afresh: what it said while it was not read does not flood in as unread."""
        for app in connected - (self._was if self._was is not None else connected):
            with store.c:
                store.c.execute("delete from sync where app=?", (app,))
            self._since[app] = time.time()
        self._was = connected

    def _look(self, store, app, reader, receipts, questions, sync):
        """Look at one app's records. Returns the replies before and after when something changed, else None."""
        before = self._attempt(app, "history", lambda: store.items(app))
        if before is None:
            return None
        found = self._attempt(app, "replies", lambda: store.collect(app, reader, self._since.get(app, self.started)))
        if sync and receipts:
            found = self._attempt(app, "read state", lambda: receipts.sync(store, app)) or found
        if app == 0 and questions:
            found = self._attempt(app, "questions", lambda: questions.poll(store, sync)) or found
        after = self._attempt(app, "history", lambda: store.items(app)) if found else None
        return (before, after) if after is not None else None

    def scan(self, store, readers, receipts, questions):
        """Look once at every connected app's records. Returns whether anything the page shows has changed."""
        prefs, _ = self._sure()
        sync = prefs.get("sync_reads", True) is not False
        connected = {app for app, on in enumerate(_connected(prefs)) if on}
        self._reconnect(store, connected)
        changed = False
        for app in sorted(connected):
            lists = self._look(store, app, readers[app], receipts, questions, sync)
            if lists:
                changed = True
                self._ring(app, *lists, prefs)
        figures = self._usages(connected)
        if figures != self._usage:
            self._usage, changed = figures, True
        return changed

    def _ring(self, app, before, after, prefs):
        sound, tones, volume = alerts.read_options(prefs)
        if sound and alerts.fresh_reply(before, after, self.started):
            self._player.play(tones[app], volume)

    def watch(self, push, pause=PAUSE):
        """Keep looking at the records until stopped, and hand `push` a new snapshot whenever something changed.

        Nothing that goes wrong in one look may end the watch: it is written down and the next look goes ahead.
        """
        store = self.store()
        sources, receipts, questions = readers(), Receipts(), Questions()
        shown, due, failure = None, True, None
        while not self.stopped.is_set():
            try:
                now = _connected(self.prefs())
                due = self.scan(store, sources, receipts, questions) or due or now != shown
                if due:
                    push(self.snapshot())
                    shown, due = now, False
                failure = None
            except Exception as error:
                if failure != type(error).__name__:
                    logging.warning("Looking at the records failed: %s", type(error).__name__)
                failure = type(error).__name__
            self.stopped.wait(pause)
        store.c.close()
