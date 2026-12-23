"""Moving in: what an earlier version kept in the folder AgentInbox is carried over into Howlbox's own.

Nothing in the old folder is changed, and nothing in ours is written over: a file that is there stays as it is, and the old
history is added to ours. What is still to be carried over is written down before the first step and stands there until the
last one is done. So a start that is cut short, or a file that cannot be had just then, is made good by the next start.
"""
from contextlib import closing
import json
import logging
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import threading

import feeds
from panel_aside import HISTORY, Unsettled, history, there
from panel_keeping import OLD, OWN
from panel_lock import alone
from panel_prefs import HELD

LEGACY_DIR = "AgentInbox"
# What is carried over, the history last: where there is no room for it, the settings still find theirs.
CARRIED = (OWN, OLD, "wake-last.txt", "wake-seen.json", "first-run-seen.txt", "claude-usage.json", HISTORY)
# With a history or settings in our folder, and no note there, nothing is left to be carried over.
MARKERS = (HISTORY, OWN, OLD)
# In our folder: the note of what is still to be carried over, and the folder the copies are made in meanwhile.
NOTE, ASIDE = "carry-over.json", "carry-over"

# Adds the old history (`old`) to ours, so that ours becomes what it would be had the old one been there when ours began
# (:first). An app that was connected only later, or once more, started afresh then (`afresh`) and goes on as ours has it.
JOIN = (
    # Of what was said before it began, our history took in the last few replies and took them for read. That was a guess, and
    # the old one knows better. Those that came too late for the old one are new.
    """update notes set unread=1 where at<(select born from sync where app=notes.app) and (at<:first and k in (select k from old.notes where unread)
       or k not in (select k from old.notes) and at>=(select born from old.sync where app=notes.app) and app not in afresh)""",
    # A reply that both hold stays as ours has it.
    "insert or ignore into notes(app,k,target,title,body,at,unread) select app,k,target,title,body,at,unread from old.notes order by rowid",
    # The next look goes on from where the first of the two panels stopped, and finds what was said while there was none. It
    # goes back no further than read replies are held (:held): those that ours has dropped since would come again, as new.
    """update sync set last=min(sync.last,max(before.last,:held)),born=min(sync.born,before.born)
       from old.sync as before where before.app=sync.app and sync.app not in afresh""",
    "insert or ignore into sync(app,last,born) select app,last,born from old.sync",
    # A record that could not be read is read from where the first of the two missed it.
    """insert or replace into parts(app,part,since) select app,part,min(since)
       from (select app,part,since from old.parts union all select app,part,since from parts) group by app,part""",
)
DAY = 86400
# How many seconds before its last look `Store.collect` begins to read.
OVERLAP = 120


class Move:
    """The move into one panel's folder, for a panel that started at `now`. It is made right away, if it is `wanted`.

    Where it could neither be made nor noted, it is tried again before anything of our own begins.
    """

    def __init__(self, folder, now, wanted):
        self._folder, self._now, self._settled, self._lock = folder, now, not wanted, threading.Lock()
        try:
            self.settle()
        except OSError as error:
            logging.warning("What is in %s could not be carried over yet: %s", LEGACY_DIR, type(error).__name__)

    def settle(self, then=lambda: None):
        """Make the move, if that is still to be done, and call `then` before anybody else goes on. An OSError while it cannot be."""
        with self._lock:
            if not self._settled:
                migrate_from_legacy(self._folder, self._now)
                then()
                self._settled = True


def migrate_from_legacy(folder, now):
    """Carry over into `folder` what is still to be carried over from the AgentInbox folder beside it, for a panel that started at `now`.

    Our folder may be there before the panel's first start, with a gallery in it, so it is the panel's own files that tell
    whether anything is left to do. What cannot be carried over is written down, and tried again at the next start.

    An OSError says that the note could not be brought up to date, as on a full disk, or while another panel is at it. Then
    nothing of our own may begin before this has been tried again, neither a history nor settings: the next start would take
    it for all there is, or for what the old one has to be added to once more.
    """
    folder = Path(folder)
    old = folder.with_name(LEGACY_DIR)
    if old == folder:
        return
    # Copies that lie there are of a start that was cut short, or another panel is at them right now.
    copies = (folder / ASIDE).exists()
    if not copies and not (old.is_dir() and _left(folder, now)):
        return
    # Nobody else changes the settings or is at the copies meanwhile. A second panel that starts now waits, looks again, and finds it done.
    with alone(folder):
        left = old.is_dir() and _left(folder, now)
        if left:
            starts, names = left
            _note(folder, starts, names)
            _note(folder, starts, _carry(old, folder, starts, names))
        else:
            shutil.rmtree(folder / ASIDE, ignore_errors=True)


def _left(folder, now):
    """The starts at which our own history can have begun, with this one, and what is still to be carried over; None where nothing is.

    The files are looked at before the note. A panel that is moving in just now has put its note there before the first of them:
    looked at the other way round, half a move could be taken for one that is done.
    """
    found = any(_ours(folder / name) for name in MARKERS)
    try:
        text = (folder / NOTE).read_bytes()
    except FileNotFoundError:
        return None if found else ([now], list(CARRIED))
    try:
        said = json.loads(text)
        return [*map(float, said["starts"]), now], [name for name in CARRIED if name in said["left"]]
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        # Nothing can be made of the note, so all is looked at once more. Every app goes on as our history has it then.
        return [now], list(CARRIED)


def _ours(path):
    """Whether a file in our folder is one of our own. One that holds nothing is not: so a disk leaves it that has no room. A
    link is, also when what it leads to is not there just now."""
    try:
        return path.is_symlink() or path.stat().st_size > 0
    except OSError:
        return False


def _note(folder, starts, names):
    """Write down what is still to be carried over, or take the note away where nothing is."""
    note, new = folder / NOTE, (folder / NOTE).with_suffix(".new")
    if not names:
        note.unlink(missing_ok=True)
        return
    try:
        new.write_text(json.dumps({"starts": starts, "left": names}), "utf8")
        os.replace(new, note)
    except OSError:
        new.unlink(missing_ok=True)
        raise


def _carry(old, folder, starts, names):
    """Carry the files called `names` over. Answers those that could not be."""
    aside, missing = folder / ASIDE, []
    try:
        # A start that was cut short can have left copies there.
        shutil.rmtree(aside, ignore_errors=True)
        aside.mkdir()
        for name in names:
            # The settings of Agent Inbox are of use only where Howlbox 1.0.0 left none. Without those they would have the
            # panel read apps that the user has disconnected since.
            if name == OLD and OWN in missing or not _carried(old, folder, aside, starts, name):
                missing.append(name)
        return missing
    except OSError as error:
        logging.warning("No copies of what is in %s could be made at this start: %s", LEGACY_DIR, type(error).__name__)
        return names
    finally:
        shutil.rmtree(aside, ignore_errors=True)


def _put(path, aside, content):
    """Put a file in its place whole, or not at all."""
    handle, copy = tempfile.mkstemp(dir=aside)
    with os.fdopen(handle, "wb") as file:
        file.write(content)
    os.replace(copy, path)


def _carried(old, folder, aside, starts, name):
    """Carry one file over, unless there is none or we have one of our own by now. Answers False where that could not be done."""
    try:
        if name == HISTORY:
            _add(old, folder, aside, starts)
        elif there(old / name) and not _ours(folder / name):
            _put(folder / name, aside, (old / name).read_bytes())
    except (OSError, sqlite3.Error, Unsettled) as error:
        logging.warning("%s could not be carried over from %s, and is tried again at the next start: %s", name, LEGACY_DIR, type(error).__name__)
        return False
    return True


def _add(old, folder, aside, starts):
    """Add the old history to ours, all of it or nothing. It is a copy of it that is opened: opening it where it lies could change it."""
    history(old, aside)
    if not there(aside / HISTORY):
        return
    # Opened once, the copy is put right after a write that was cut short, and brought to the apps of today.
    feeds.Store(aside / HISTORY).c.close()
    with closing(feeds.Store(folder / HISTORY).c) as ours:
        ours.execute("attach ? as old", (str(aside / HISTORY),))
        with ours:
            ours.execute("begin immediate")
            begun = ours.execute("select app,born from main.sync").fetchall()
            before = ours.execute("select app,born from old.sync").fetchall()
            if any(born not in starts and (app, born) in before for app, born in begun):
                return  # It is in ours already, and only the note of it is still there.
            # An app that was connected when a panel started has that start for its beginning.
            ours.execute("create temp table afresh(app)")
            ours.executemany("insert into afresh values(?)", [(app,) for app, born in begun if born not in starts])
            first = min((born for _, born in begun if born in starts), default=starts[0])
            for step in JOIN:
                ours.execute(step, {"first": first, "held": starts[-1] - HELD * DAY + OVERLAP})
