"""Codex's subscription usage, from local session logs or Codex's own app server.

Codex writes the limits it was last told about into each session's log, in
its `token_count` events: for each window, how much is used, how long the
window lasts, and when it resets. Reading those logs opens no login or token
and uses no network, and gives a snapshot as of the last local Codex turn.

When the user has installed the `codex` command-line tool and allowed asking
for GPT's usage, `ask()` starts `codex app-server` over standard input and
output and sends one read-only `account/rateLimits/read` request under this
panel's own client name. It never opens `~/.codex/auth.json` and never starts
a conversation turn.
"""
from contextlib import suppress
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import threading
import time

import alerts
import feeds
from questions import session_path
from usage import Window, _number, present

__all__ = ["Window", "ask", "codex", "find", "parse_limits"]

TOOL = "codex"
PATIENCE = 30
# Plans whose primary window is monthly when the server omits `windowDurationMins`.
_MONTHLY_PLANS = {"free", "go"}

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


def _extra_paths():
    if sys.platform == "darwin":
        return ("/opt/homebrew/bin", "/usr/local/bin")
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        return (str(Path(os.environ["APPDATA"]) / "npm"),)
    return ()


def find(path=None, home=None):
    """The `codex` command-line tool on this computer, or None.

    Only full paths on `PATH` (plus standard package-manager bin folders when
    `path` is not overridden) or `~/.local/bin` count, so a file in the current
    working folder is never run in the tool's place.
    """
    entries = (os.environ.get("PATH", "").split(os.pathsep) + list(_extra_paths())) if path is None else path.split(os.pathsep)
    safe = os.pathsep.join(entry for entry in entries if entry and Path(entry).is_absolute())
    found = shutil.which(TOOL, path=safe) if safe else None
    if found and Path(found).is_absolute():
        return Path(found)
    local_bin = (Path.home() if home is None else Path(home)) / ".local" / "bin"
    if local_bin.is_absolute():
        in_home = shutil.which(TOOL, path=str(local_bin))
        if in_home and Path(in_home).is_absolute():
            return Path(in_home)
    return None


def _rpc_window(raw, fallback_minutes, now):
    if not isinstance(raw, dict):
        return None
    used = _number(raw.get("usedPercent"))
    if used is None or not 0 <= used <= 100:
        return None
    minutes = _number(raw.get("windowDurationMins"))
    if minutes is None:
        minutes = fallback_minutes
    if minutes <= 0:
        return None
    resets = _number(raw.get("resetsAt"))
    return Window(KINDS.get(minutes, OTHER), used, now, resets if resets and resets > 0 else None, minutes * 60)


def parse_limits(result, now):
    """The windows in a `GetAccountRateLimitsResponse` result object."""
    if not isinstance(result, dict):
        raise ValueError("not a rate-limit report")
    by_id = result.get("rateLimitsByLimitId")
    snapshot = by_id.get(LIMIT) if isinstance(by_id, dict) and isinstance(by_id.get(LIMIT), dict) else result.get("rateLimits")
    if not isinstance(snapshot, dict):
        raise ValueError("not a rate-limit report")
    limit_id = snapshot.get("limitId")
    if limit_id is not None and limit_id != LIMIT:
        return ()
    primary_default = 43200 if snapshot.get("planType") in _MONTHLY_PLANS else 300
    defaults = (("primary", primary_default), ("secondary", 10080))
    return tuple(window for name, fallback in defaults if (window := _rpc_window(snapshot.get(name), fallback, now)) is not None)


def _await_reply(stream, request_id):
    """Read newline-delimited JSON messages until the response for `request_id` arrives."""
    for line in stream:
        try:
            message = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if isinstance(message, dict) and message.get("id") == request_id:
            if "error" in message:
                raise OSError("codex app-server refused the request")
            return message.get("result")
    raise OSError("codex app-server closed before answering")


def ask(now=None, popen=subprocess.Popen, tool=find):
    """Ask `codex app-server` for live rate limits via `account/rateLimits/read`."""
    path = tool() if callable(tool) else tool
    if path is None:
        return ()
    command = [str(path), "app-server"]
    flags = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" and hasattr(subprocess, "CREATE_NO_WINDOW") else {}
    process = popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    text=True, encoding="utf-8", errors="replace", **flags)
    timed_out = threading.Event()

    def stop():
        timed_out.set()
        with suppress(OSError):
            process.kill()

    timer = threading.Timer(PATIENCE, stop)
    timer.daemon = True
    timer.start()
    try:
        init = {"id": 1, "method": "initialize",
                "params": {"clientInfo": {"name": "agent-inbox", "title": "Agent Inbox", "version": alerts.VERSION}}}
        process.stdin.write(json.dumps(init) + "\n")
        process.stdin.flush()
        if not isinstance(_await_reply(process.stdout, 1), dict):
            raise ValueError("codex app-server did not initialize")
        process.stdin.write(json.dumps({"method": "initialized"}) + "\n")
        read_limits = {"id": 2, "method": "account/rateLimits/read", "params": {"excludeResetCreditDetails": True}}
        process.stdin.write(json.dumps(read_limits) + "\n")
        process.stdin.flush()
        result = _await_reply(process.stdout, 2)
    except BaseException as error:
        if timed_out.is_set():
            raise subprocess.TimeoutExpired(command, PATIENCE) from error
        raise
    finally:
        timer.cancel()
        for pipe in (process.stdin, process.stdout):
            with suppress(OSError):
                pipe.close()
        if process.poll() is None:
            with suppress(OSError):
                process.kill()
        with suppress(OSError):
            process.wait(timeout=1)
    return parse_limits(result, time.time() if now is None else now)
