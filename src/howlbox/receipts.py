"""Read the desktop clients' local view receipts. Never write to client data."""
from collections import defaultdict
from functools import partial
import json
import re
import sqlite3
import time

from claude_views import Views
from feeds import AG, CODEX, DESKTOP, UUID, db
from desktop_feeds import hermes_profiles, hermes_record
import duet
import grok
import grok_build
import muse
from system import claude_foreground, in_text_box, last_used

VIEW_TIME = re.compile(r"\blast_user_view_time\s*:\s*\{([^{}]*)\}")
SECONDS = re.compile(r"\bseconds\s*:\s*(\d+)\b")
NANOS = re.compile(r"\bnanos\s*:\s*(\d+)\b")


def codex(groups):
    # Order by actual turns, not timestamps, which have only second resolution.
    with db(CODEX / "state_5.sqlite") as state, db(CODEX / "thread_history_1.sqlite") as history:
        for target, notes in groups.items():
            row = state.execute("""SELECT first_unread_turn,last_published_turn
                FROM thread_read_receipts WHERE thread_id=?""", (target,)).fetchone()
            if not row or not row[1]:
                continue
            first, last = row
            turns = dict(history.execute("""SELECT turn_id,rollout_ordinal
                FROM thread_turns WHERE thread_id=?""", (target,)))
            if last not in turns or (first is not None and first not in turns):
                continue
            for key, _ in notes:
                ordinal = turns.get(key.removeprefix("g:"))
                if ordinal is not None and ordinal <= turns[last] and (first is None or ordinal < turns[first]):
                    yield key


def antigravity(groups):
    for target, notes in groups.items():
        if not re.fullmatch(UUID, target):
            continue
        try:
            text = (AG.parent / "annotations" / (target + ".pbtxt")).read_text("utf8")
        except OSError:
            continue
        # Exclude quoted titles. A timestamp inside user text isn't a receipt.
        match = VIEW_TIME.search(re.sub(r'"(?:\\.|[^"\\])*"', '', text))
        if not match:
            continue
        seconds = SECONDS.search(match[1])
        nanos = NANOS.search(match[1])
        if seconds and (not nanos or int(nanos[1]) < 10**9):
            viewed = int(seconds[1]) + (int(nanos[1]) / 1e9 if nanos else 0)
            if viewed <= time.time() + 1:
                yield from (key for key, at in notes if at <= viewed)


def unique_claude_session(title, target):
    # Include sessions without inbox messages. A duplicate caption is ambiguous.
    found = False
    for path in DESKTOP.glob("*/*/local_*.json"):
        try:
            record = json.loads(path.read_bytes())
        except (OSError, ValueError):
            return False
        if not isinstance(record, dict):
            return False
        if record.get("title") == title:
            if found or path.stem != target or record.get("sessionId") != target:
                return False
            found = True
    return found


def claude(groups, views):
    active = claude_foreground()
    # Where the system tells that Claude is in front and not with which chat, Claude's own records have to say it. That it is
    # open is no sign that it was read: the user has to go to its text box.
    boxes = views.in_box(last_used() if active and active[1] is None and in_text_box(active[0]) else None)
    for target, notes in groups.items():
        talk = views.talk(target) if re.fullmatch("local_" + UUID, target) else None
        viewed = max(boxes.get(target, 0), views.wrote(talk.session if talk else target))
        if talk and 0 < talk.turned <= time.time()+1:
            viewed = max(viewed, talk.turned)
            # Staying in the same chat doesn't refresh lastFocusedAt.
            if (active and active[1] and active[1].strip() and active[1] == talk.title
                    and not talk.archived and any(at > viewed for _, at in notes)
                    and unique_claude_session(active[1], target) and claude_foreground() == active):
                viewed = time.time()
        yield from (key for key, at in notes if at <= viewed)


def hermes(groups):
    """Each agent's conversations are marked read by that agent's own record.

    A record that cannot say what was read is left for the next look, and the others still can: nothing is
    marked read on its account.
    """
    places = defaultdict(dict)
    profiles = hermes_profiles()
    for target, notes in groups.items():
        place = hermes_record(target, profiles)
        if place:
            places[place[0]][place[1]] = notes
    for path, sessions in places.items():
        try:
            with db(path) as c:
                seen = [(sid, c.execute("SELECT last_read_at FROM sessions WHERE id=?", (sid,)).fetchone()) for sid in sessions]
        except sqlite3.Error:
            continue
        for sid, row in seen:
            if row and isinstance(row[0], (float, int)) and 0 < row[0] <= time.time()+1:
                yield from (key for key, at in sessions[sid] if at <= row[0])


class Receipts:
    def __init__(self, clock=time.time):
        self.views = Views(clock)

    def sync(self, store, app):
        groups = defaultdict(list)
        for key, target, at in store.c.execute(
                "SELECT k,target,at FROM notes WHERE app=? AND unread=1", (app,)):
            groups[target].append((key, at))
        if not groups:
            return False
        reader = (codex, antigravity, partial(claude, views=self.views), hermes, grok.viewed,
                  muse.viewed, duet.viewed, grok_build.viewed)[app]
        try:
            keys = list(reader(groups))
        except (sqlite3.Error, OSError, ValueError, TypeError, KeyError):
            # Missing, locked or partially rewritten client metadata must not
            # block reply delivery or acknowledge an unknown conversation.
            return False
        if not keys:
            return False
        with store.c:
            result = store.c.executemany(
                "UPDATE notes SET unread=0 WHERE app=? AND k=? AND unread=1",
                ((app, key) for key in keys))
        return result.rowcount > 0
