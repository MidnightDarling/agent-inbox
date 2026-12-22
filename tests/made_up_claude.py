"""A made-up Claude for the tests: its records, its transcripts, the user in front of it, and a clock that a test sets."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("APPDATA", tempfile.gettempdir())
import claude_views
import receipts
from feeds import Store

CLAUDE = 2
# Seconds between two looks, as the panel takes them.
LOOK = 2.5


class MadeUpClaude(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.desktop, self.projects = Path(tmp.name) / "desktop", Path(tmp.name) / "projects"
        (self.desktop / "user" / "account").mkdir(parents=True)
        (self.projects / "-made-up").mkdir(parents=True)
        self.now, self.front, self.stamps = 1_000_000.0, True, 0
        # Whether the pointer lies in the text box of Claude's window.
        self.box = True
        # When somebody last used the computer, or None for somebody who does so all the time.
        self.used = None
        self.ids, self.records = {}, {}
        for place in (patch.multiple(claude_views, DESKTOP=self.desktop, CLAUDE=self.projects),
                      patch.object(receipts, "DESKTOP", self.desktop),
                      # On macOS the system says that Claude is in front, and not with which conversation.
                      patch("receipts.claude_foreground", side_effect=lambda: (7, None) if self.front else None),
                      patch("receipts.in_text_box", side_effect=lambda process: self.box),
                      patch("receipts.last_used", side_effect=lambda: self.now if self.used is None else self.used)):
            place.start()
            self.addCleanup(place.stop)
        self.store = Store(":memory:")
        self.addCleanup(self.store.c.close)
        self.reader = receipts.Receipts(clock=lambda: self.now)

    # The made-up world

    def names(self, name):
        """A conversation's name in the desktop app and the name of its transcript."""
        return self.ids.setdefault(name, ("local_" + str(uuid4()), str(uuid4())))

    def record(self, name, **changes):
        """Write a conversation's record as the desktop app would, with these changes to what it held."""
        target, session = self.names(name)
        held = self.records.setdefault(name, dict(sessionId=target, cliSessionId=session, title=name,
                                                  createdAt=int((self.now - 9000) * 1000)))
        held.update({key: int(value * 1000) if key in ("lastFocusedAt", "createdAt") else value for key, value in changes.items()})
        path = self.desktop / "user" / "account" / (target + ".json")
        path.write_text(json.dumps(held))
        self.stamps += 1
        os.utime(path, ns=(self.stamps * 10**9, self.stamps * 10**9))
        return path

    def turn(self, name, at=None):
        """The user turns to a conversation, and the app writes it down."""
        return self.record(name, lastFocusedAt=self.now if at is None else at)

    def write(self, name, at=None, folder="-made-up", **entry):
        """One line of a conversation's transcript."""
        when = datetime.fromtimestamp(self.now if at is None else at, timezone.utc).isoformat()
        (self.projects / folder).mkdir(exist_ok=True)
        with (self.projects / folder / (self.names(name)[1] + ".jsonl")).open("a") as file:
            file.write(json.dumps({"timestamp": when, **entry}) + "\n")

    def line(self, name, origin="human", at=None, **more):
        """One line of the user's side in a conversation's transcript, by whoever `origin` says."""
        self.write(name, at, **{"type": "user", "message": {"content": "a line"}, **({"origin": {"kind": origin}} if origin else {}), **more})

    def queue(self, name, what, at=None):
        """What Claude Code writes down when a line is put in its queue (`enqueue`) or let out of it (`dequeue`, `remove`)."""
        self.write(name, at, type="queue-operation", operation=what)

    def reply(self, name, at=None, target=None):
        at = self.now if at is None else at
        with self.store.c:
            self.store.c.execute("INSERT INTO notes VALUES (?,?,?,?,'',?,1)",
                                 (CLAUDE, f"c:{name}:{at}", target or self.names(name)[0], name, at))

    def look(self):
        self.reader.sync(self.store, CLAUDE)

    def spend(self, seconds, front=True, box=True):
        """Let time pass, with Claude in front of the user or not and the pointer in its text box or not, and a look every few seconds."""
        self.front, self.box = front, box
        end = self.now + seconds
        while self.now < end:
            self.now = min(end, self.now + LOOK)
            self.look()

    def unread(self):
        return sorted(note.title for note in self.store.items(CLAUDE) if note.unread)
