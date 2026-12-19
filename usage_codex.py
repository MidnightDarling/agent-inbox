"""Codex's subscription usage, read only from records the Codex desktop app leaves on this computer.

Codex writes the limits it was last told about into each session's log, in
its `token_count` events: for each window, how much is used, how long the
window lasts, and when it resets. Nothing here reads a login or a token, and
nothing here uses the network.

A session log also holds everything said in that session. Only lines that are
`token_count` events are parsed, and only the limit figures and the time of
the event are taken from them.

The figures are as old as the last reply Codex gave, or the last it has got to
in a turn that is still running: they are a snapshot, not a live reading.
"""
import json
import stat
import time

import feeds
from questions import session_path
from usage import Window, _number, present

__all__ = ["Window", "codex"]

# The allowance shared by ChatGPT and Codex. Limits of single models or features carry other names and are left out.
LIMIT = "codex"
# Window lengths, in minutes, that have a name of their own. Any other length is kept as it is.
KINDS = {300: "five_hour", 10080: "seven_day"}
OTHER = "window"
# How many of the most recently used sessions are looked at.
RECENT = 8
# How much of the end of a session log is read, in bytes.
TAIL = 524288
# The sessions by what they did last, newest first. `{0}` is when a turn last did something.
_ORDER = """SELECT thread_id, max({0}) FROM thread_turns WHERE {0} IS NOT NULL
    GROUP BY thread_id ORDER BY 2 DESC LIMIT ?"""
# A turn that is still running has no end yet, so when it began stands in for it.
BY_ACTIVITY = _ORDER.format("coalesce(completed_at, started_at)")
# A history that keeps no start times can only be read by when turns ended.
BY_END = _ORDER.format("completed_at")

# What each log last gave, by its size and time of change, so an unchanged log is not read again.
_seen = {}


def _window(raw, seen):
    """One window of a snapshot, or None when its figures cannot be used."""
    if not isinstance(raw, dict):
        return None
    used, minutes, resets = (_number(raw.get(name)) for name in ("used_percent", "window_minutes", "resets_at"))
    if used is None or used < 0 or minutes is None or minutes <= 0:
        return None
    return Window(KINDS.get(minutes, OTHER), used, seen, resets if resets and resets > 0 else None, minutes * 60)


def _snapshot(line):
    """The windows in one line of a session log, if it is a `token_count` event that carries limits."""
    try:
        entry = json.loads(line)
        payload = entry["payload"]
        limits = payload["rate_limits"]
        if entry["type"] != "event_msg" or payload["type"] != "token_count" or limits.get("limit_id", LIMIT) != LIMIT:
            return ()
        seen = feeds.stamp(entry["timestamp"])
    except (ValueError, RecursionError, KeyError, TypeError, AttributeError, OverflowError, OSError):
        return ()
    return tuple(found for name in ("primary", "secondary") if (found := _window(limits.get(name), seen)) is not None)


def _newest(path):
    """The last snapshot in a session log, read from its end. Empty when it has none or cannot be read."""
    try:
        state = path.stat()
        # Anything but an ordinary file, a pipe for one, could hold the reader up for good.
        if not stat.S_ISREG(state.st_mode):
            return ()
        mark = (state.st_size, state.st_mtime_ns)
        if _seen.get(path, (None,))[0] == mark:
            return _seen[path][1]
        with path.open("rb") as file:
            file.seek(max(0, state.st_size - TAIL))
            lines = file.read().split(b"\n")
    except OSError:
        return ()
    # The first piece may start mid-line; the last is empty, or a line still being written.
    whole = lines[1 if state.st_size > TAIL else 0:-1]
    found = next((windows for line in reversed(whole)
                  if b'"token_count"' in line and b'"rate_limits"' in line and (windows := _snapshot(line))), ())
    _seen[path] = (mark, found)
    return found


def _recent(history):
    """The most recently used sessions, newest first, including sessions whose turn is still running."""
    columns = {column[1] for column in history.execute("PRAGMA table_info(thread_turns)")}
    return history.execute(BY_ACTIVITY if "started_at" in columns else BY_END, (RECENT,)).fetchall()


def _logs(root):
    """The logs of the most recently used sessions, newest first. Only files inside the sessions folder are named."""
    with feeds.db(root / "thread_history_1.sqlite") as history, feeds.db(root / "state_5.sqlite") as state:
        threads = _recent(history)
        paths = []
        for thread, _ in threads:
            row = state.execute("SELECT rollout_path FROM threads WHERE id=?", (thread,)).fetchone()
            path = session_path(root / "sessions", row[0], thread) if row and isinstance(thread, str) else None
            if path is not None:
                paths.append(path)
    return paths


def codex(now=None, root=None):
    """Codex's usage as of its newest snapshot: one window per limit the plan has, or none.

    With no Codex records on this computer there is simply no usage. Records
    that exist but cannot be opened raise, so the caller can say so.
    """
    now = time.time() if now is None else now
    root = feeds.CODEX if root is None else root
    if not (root / "state_5.sqlite").is_file() or not (root / "thread_history_1.sqlite").is_file():
        return ()
    # Out-of-date windows go first, so that a snapshot dated in the future cannot stand in front of the others.
    snapshots = [kept for path in _logs(root)
                 if (kept := tuple(checked for window in _newest(path) if (checked := present(window, now)) is not None))]
    return max(snapshots, key=lambda windows: windows[0].seen_at, default=())
