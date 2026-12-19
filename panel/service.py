"""The panel's link to the real records.

It reuses what the project already has, unchanged: the readers that find each app's replies,
the store that keeps them, the checks that mark a reply read once it was seen in its own app,
the sounds, and the usage figures. Nothing here draws anything or uses the network.

An app is read only once the user has connected it: an app that is not ticked in the setup
view is never read at all.
"""
from contextlib import closing
import json
import logging
import os
from pathlib import Path
import re
import sys
import tempfile
import threading
import time

# The shared modules live beside the panel's folder.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import alerts  # noqa: E402
import feeds  # noqa: E402
import system  # noqa: E402
import usage  # noqa: E402
from desktop_feeds import HERMES_ID, Kimi, hermes, sidebar_title, zcode  # noqa: E402
from questions import PREFIX as QUESTION, Questions  # noqa: E402
from receipts import Receipts  # noqa: E402

from panel_prefs import IDS, connected as _connected, load as _load, merged, page_settings  # noqa: E402

# The order the panel shows the apps in.
SHOWN = ("claude", "gpt", "ag", "kimi", "zcode", "hermes")
# The panel's own settings. The old panel's file is read once, on the first run, and never written.
OWN = "panel.json"
OLD = "settings.json"
# Seconds between two looks at the records, as in the old panel.
PAUSE = 2.5
# How many replies of one app are handed to the page.
NEWEST = 50
LONGEST_KEY = 400


def reply(note):
    """A stored reply in the shape the page draws."""
    return {"id": note.key, "app": IDS[note.app], "title": note.title, "body": note.body, "full": note.body, "steps": [],
            "at": note.at, "unread": bool(note.unread), "agent": None, "bot": None,
            # A question is not a finished reply: the agent is waiting for the user to choose.
            "question": note.key.startswith(QUESTION)}


def usage_entry(windows):
    """Usage windows in the shape the page draws, or None when there are none."""
    if not windows:
        return None
    return {"windows": [{"kind": window.kind, "used": window.used, "span": usage.SPANS[window.kind], "resetsAt": window.resets_at}
                        for window in windows],
            "week": None, "onRequest": False, "updatedAt": max(window.seen_at for window in windows)}


def address(note):
    """The link that opens a reply's conversation in its own app, or None. Only a well-formed target makes a link."""
    if note.app == 5 and re.fullmatch(HERMES_ID, note.target):
        return "hermes://open/" + note.target
    if note.app == 0 and re.fullmatch(feeds.UUID, note.target):
        return "codex://threads/" + note.target
    if note.app == 2 and re.fullmatch("local_" + feeds.UUID, note.target):
        return "claude://claude.ai/epitaxy/" + note.target
    return None


def _bring_forward(note):
    link = address(note)
    if link:
        try:
            system.open_uri(link)
            return
        except OSError:
            logging.warning("The link for %s could not be opened", feeds.NAMES[note.app])
    system.foreground(note.app)
    if not note.target:
        return
    # Only ZCode and Kimi have a sidebar title to select.
    title = sidebar_title(note)
    if title and system.select_conversation(feeds.NAMES[note.app], title):
        return
    if note.app == 1 and re.fullmatch(feeds.UUID, note.target):
        system.open_antigravity(note.target)


def jump(note):
    """Bring a reply's conversation to the front in its own app, as far as that app allows.

    It runs on a thread of its own, so a failure is written down here or it would be lost.
    """
    try:
        _bring_forward(note)
    except Exception as error:  # Whatever the app or the system refuses, the panel carries on.
        logging.warning("The conversation in %s could not be opened: %s", feeds.NAMES[note.app], type(error).__name__)


def _key(value):
    if not isinstance(value, str) or not 0 < len(value) <= LONGEST_KEY:
        raise ValueError("not a reply's key")
    return value


class Service:
    """The records behind one panel. `folder` holds the panel's history and settings; `figures` reads Claude's usage."""

    def __init__(self, folder=None, figures=usage.claude):
        self.folder = Path(folder) if folder else system.data_dir()
        self.folder.mkdir(parents=True, exist_ok=True)
        own = self.folder / OWN
        self._prefs = _load(own) if own.is_file() else _load(self.folder / OLD)
        self._lock = threading.Lock()
        self._errors = {}
        self._usage = None
        # Which apps were connected at the last look, and since when each app connected later has been.
        self._was = None
        self._since = {}
        self._figures = figures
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
        prefs = self.prefs()
        connected = [app for app, on in enumerate(_connected(prefs)) if on]
        with closing(self.store().c) as connection:
            rows = [connection.execute("select * from notes where app=? order by at desc,rowid desc limit ?", (app, NEWEST)).fetchall()
                    for app in connected]
        replies = sorted((reply(feeds.Note(*row)) for group in rows for row in group), key=lambda item: -item["at"])
        entry = usage_entry(self._claude_usage()) if 2 in connected else None
        return {
            "version": alerts.VERSION,
            "apps": [{"id": name, "name": feeds.NAMES[IDS.index(name)]} for name in SHOWN],
            "replies": replies,
            "usage": {"claude": entry} if entry else {},
            # Figures an app leaves on this computer need no further permission.
            "usageAllowed": {"claude": True},
            "defaults": {"tones": dict(zip(IDS, alerts.DEFAULT_TONES))},
            # The sounds this program can play; the page offers no others.
            "tones": list(alerts.TONE_NAMES),
            "settings": page_settings(prefs),
            "pinned": prefs.get("pinned", True) is not False,
        }

    def _claude_usage(self):
        try:
            return self._figures()
        except (OSError, ValueError) as error:
            logging.warning("Claude usage could not be read: %s", type(error).__name__)
            return []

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
        prefs = self.prefs()
        sync = prefs.get("sync_reads", True) is not False
        connected = {app for app, on in enumerate(_connected(prefs)) if on}
        self._reconnect(store, connected)
        changed = False
        for app in sorted(connected):
            lists = self._look(store, app, readers[app], receipts, questions, sync)
            if lists:
                changed = True
                self._ring(app, *lists, prefs)
        figures = self._claude_usage() if 2 in connected else []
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
        readers = (feeds.gpt, feeds.antigravity, feeds.Claude().scan, zcode, Kimi().scan, hermes)
        receipts, questions = Receipts(), Questions()
        shown, due, failure = None, True, None
        while not self.stopped.is_set():
            try:
                now = _connected(self.prefs())
                due = self.scan(store, readers, receipts, questions) or due or now != shown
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
