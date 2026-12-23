"""Antigravity's subscription usage, asked of Google's own command-line tool.

Antigravity writes down on this computer what each step took
(`usage_ledger.py`), but not how much of its limits is used. Its command-line
tool, `agy`, has a command that prints that, and Google's terms allow another
program to run the unmodified tool. This module checks `agy --version` first
(versions before 1.5.15 pruned saved CLI conversations past 500 on startup,
versions before 1.5.22 had no `usage` command, and 1.5.22 to 1.5.27 could
delete `plugin_data/` for manifest-loaded plugins) and then runs
`agy usage --json` and nothing else. It never reads the tool's login, never
talks to Google itself, and never sends a prompt; asking for usage spends none
of the allowance.

The tool goes online to answer. So, unlike the figures other apps leave on
this computer, these are only to be asked for once the user has allowed it,
and not often.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time

import feeds
from usage import Window, _number

__all__ = ["MINIMUM", "Window", "find", "parse", "read"]

TOOL = "agy"
# Versions before 1.5.28 either lacked `agy usage`, pruned CLI conversations past 500, or swept manifest plugin_data/.
MINIMUM = (1, 5, 28)
_VERSION = re.compile(r"\bv?(\d+)\.(\d+)\.(\d+)(?:[-+\s]|$)")
_CHECKED = {}
_LOCK = threading.Lock()
# How the tool names a window, and the window it is: its kind and how long it lasts in seconds.
WINDOWS = {"5h": ("five_hour", 5 * 3600), "weekly": ("seven_day", 7 * 86400)}
# Limits whose id starts like this are for Antigravity's own models; "3p-" marks the models of other makers.
OWN = "gemini-"
OTHERS = "3p-"
# How long the tool may take to answer, in seconds.
PATIENCE = 30


def find(path=None, home=None):
    """The tool on this computer, or None: on the search path, or where its installer puts it.

    Only a full path counts. A search path with an empty or relative entry would
    otherwise let a file named like the tool in the current folder be run in its place.
    """
    found = shutil.which(TOOL, path=os.environ.get("PATH", "") if path is None else path)
    if found and Path(found).is_absolute():
        return Path(found)
    installed = (Path.home() if home is None else Path(home)) / ".local" / "bin" / TOOL
    return installed if installed.is_file() and os.access(installed, os.X_OK) else None


def _reset(value):
    try:
        return feeds.stamp(value) if isinstance(value, str) else None
    except (ValueError, OverflowError, OSError):
        return None


def _window(raw, group, now):
    """One limit of the report, or None when it is of an unknown kind or its figures cannot be used."""
    if not isinstance(raw, dict) or raw.get("window") not in WINDOWS:
        return None
    left = _number(raw.get("remaining_fraction"))
    if left is None or not 0 <= left <= 1:
        return None
    kind, span = WINDOWS[raw["window"]]
    identifier = raw.get("id") if isinstance(raw.get("id"), str) else ""
    belongs = None if identifier.startswith(OWN) else "third_party" if identifier.startswith(OTHERS) else group
    return Window(kind, (1 - left) * 100, now, _reset(raw.get("reset_time")), span, belongs)


def parse(text, now):
    """The windows in the tool's answer. The tool reports what is left; a window says what is used.

    The windows of Antigravity's own models come first, and within a group the
    shorter window first. An answer that is not a usage report raises ValueError.
    """
    try:
        report = json.loads(text)
        command = report["command"]
        groups = command["data"]["groups"]
        usable = report["status"] == "SUCCESS" and command["name"] == "usage" and isinstance(groups, list)
    except (ValueError, RecursionError, KeyError, TypeError) as error:
        raise ValueError("not a usage report") from error
    if not usable:
        raise ValueError("not a usage report")
    found = []
    for group in groups:
        if not isinstance(group, dict) or not isinstance(group.get("buckets"), list):
            continue
        name = group["name"] if isinstance(group.get("name"), str) else None
        found.extend(window for raw in group["buckets"] if (window := _window(raw, name, now)) is not None)
    return tuple(sorted(found, key=lambda window: (window.group is not None, window.group or "", window.span)))


def _stamp(path):
    try:
        info = os.stat(path)
    except OSError:
        return None
    return (str(path), info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size)


def _version(text):
    line = next((row.strip() for row in text.splitlines() if row.strip()), "")
    match = _VERSION.search(line)
    return tuple(int(part) for part in match.groups()) if match else None


def _require_minimum(path, run, cache):
    stamp = _stamp(path) if cache is not None else None
    with _LOCK:
        version = cache.get(stamp) if stamp is not None else None
    if version is None:
        asked = run([str(path), "--version"], capture_output=True, text=True, timeout=PATIENCE, stdin=subprocess.DEVNULL)
        if asked.returncode != 0:
            raise OSError(f"{TOOL} --version ended with {asked.returncode}")
        version = _version(asked.stdout if isinstance(asked.stdout, str) else "")
        if version is None:
            raise OSError(f"{TOOL} did not report a version")
        if stamp is not None:
            with _LOCK:
                if len(cache) >= 8:
                    cache.clear()
                cache[stamp] = version
    if version < MINIMUM:
        shown = ".".join(str(part) for part in version)
        needed = ".".join(str(part) for part in MINIMUM)
        raise OSError(f"{TOOL} {shown} is older than {needed}")


def read(now=None, run=subprocess.run, tool=find, cache=None):
    """Ask the tool for usage. No tool on this computer is simply no usage.

    A tool older than `MINIMUM` or one that ends with an error raises OSError,
    one that takes too long subprocess.TimeoutExpired, and an answer that is no
    usage report ValueError.
    """
    path = tool() if callable(tool) else tool
    if path is None:
        return ()
    _require_minimum(path, run, _CHECKED if cache is None and run is subprocess.run else cache)
    asked = run([str(path), "usage", "--json"], capture_output=True, text=True, timeout=PATIENCE, stdin=subprocess.DEVNULL)
    if asked.returncode != 0:
        raise OSError(f"{TOOL} usage ended with {asked.returncode}")
    return parse(asked.stdout, time.time() if now is None else now)
