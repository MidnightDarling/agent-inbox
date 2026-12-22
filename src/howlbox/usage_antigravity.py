"""Antigravity's subscription usage, asked of Google's own command-line tool.

Antigravity writes down on this computer what each step took
(`usage_ledger.py`), but not how much of its limits is used. Its command-line
tool, `agy`, has a command that prints that, and Google's terms allow another
program to run the unmodified tool. This module runs `agy usage --json` and
nothing else. It never reads the tool's login, never talks to Google itself,
and never sends a prompt; asking for usage spends none of the allowance.

The tool goes online to answer. So, unlike the figures other apps leave on
this computer, these are only to be asked for once the user has allowed it,
and not often.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

import feeds
from usage import Window, _number

__all__ = ["Window", "find", "parse", "read"]

TOOL = "agy"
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


def read(now=None, run=subprocess.run, tool=find):
    """Ask the tool for usage. No tool on this computer is simply no usage.

    A tool that ends with an error raises OSError, one that takes too long
    subprocess.TimeoutExpired, and an answer that is no usage report ValueError.
    """
    path = tool() if callable(tool) else tool
    if path is None:
        return ()
    asked = run([str(path), "usage", "--json"], capture_output=True, text=True, timeout=PATIENCE, stdin=subprocess.DEVNULL)
    if asked.returncode != 0:
        raise OSError(f"{TOOL} usage ended with {asked.returncode}")
    return parse(asked.stdout, time.time() if now is None else now)
