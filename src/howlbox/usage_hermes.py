"""How much is used of a plan that Hermes runs on, asked of Hermes itself.

Hermes has no allowance of its own. It works through the models of others, each with a login or a key the user gave
it. One of those can be the key of a Kimi coding plan, whose limits no other app here knows of. Hermes has a command
that tells such limits, `hermes usage`. This module runs that command and nothing else: it never sees the key, never
talks to Kimi itself and never sends a prompt, so asking takes nothing from the plan.

As Hermes comes, the command cannot tell Kimi's limits. It can where a provider plugin for Kimi lies in Hermes's own
folder, such as the one in `integrations/hermes/kimi-coding-usage/`, which the user installs with Hermes's own command. Without one
there is nothing to ask for, so `find` finds no tool, and the switch is not offered.

Everybody who holds a key of the plan draws on the same limits. What is told is the use of all of them together.
"""
import calendar
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time

import feeds
import system
from usage import SPANS, Window, _number
import vendor_tool

__all__ = ["Window", "ask", "find", "parse"]

TOOL = "hermes"
# The provider to ask for, as Hermes calls it, and the name its limits have on the card.
PROVIDER, PLAN = "kimi-coding", "Kimi"
# Where such a plugin lies among those of Hermes: ours, in a folder that goes by the name in its manifest, as Hermes
# installs it, or a provider for Kimi that was put in the place of Hermes's own by hand.
TAUGHT = (Path("kimi-coding-usage"), Path("model-providers", PROVIDER))
# Hermes keeps its agents apart, each with keys of its own, and starts as the one that was used last. So the main one is
# asked for by name: its folder is the one `find` looks into.
ARGUMENTS = ("-p", "default", "usage", "--provider", PROVIDER, "--json")
# How long an answer is waited for, in seconds. It usually takes a few. As long as gateways of Hermes were not restarted
# after an update, it first asks each of them how old it is, for up to two seconds, and there is one for every agent.
PATIENCE = 90
# Under this name Hermes is told until when that is, in seconds since 1970. It keeps it through its own restarts, so that
# the plugin does not ask Kimi when nobody waits any more, or when the leave to ask was taken back meanwhile.
UNTIL = "HOWLBOX_WAITS_UNTIL"
# It is started apart from this program, so that it can go on when this one is quit. On Windows no console comes up for it.
APART = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if sys.platform == "win32" else {"start_new_session": True}
# What kind of limit it is, by a word in the name Hermes gives it.
KINDS = {"5h": "five_hour", "week": "seven_day", "month": "month"}
LONGEST_MONTH = 31 * 86400

# The question nobody waits for any more, for as long as Hermes is still busy with it.
_unfinished = None


def find(path=None, home=None, data=None):
    """The command-line `hermes` on this computer, if it was taught to tell the plan's limits, or None.

    `vendor_tool.find` says where the tool is looked for; `data` stands for Hermes's own folder.
    """
    folder = (system.hermes_data() if data is None else Path(data)) / "plugins"
    taught = any((folder / place / "__init__.py").is_file() for place in TAUGHT)
    return vendor_tool.find(TOOL, path, home) if taught else None


def _reset(value):
    try:
        moment = feeds.stamp(value) if isinstance(value, str) else None
    except (ValueError, OverflowError, OSError):
        return None
    return moment if moment is not None and moment > 0 else None


def _month(end):
    """How long the plan's month is that ends at this moment, in seconds: it began on the same day of the month before."""
    if end is None:
        return LONGEST_MONTH
    last = datetime.fromtimestamp(end, timezone.utc)
    year, before = divmod(last.year * 12 + last.month - 2, 12)
    first = last.replace(year=year, month=before + 1, day=min(last.day, calendar.monthrange(year, before + 1)[1]))
    return (last - first).total_seconds()


def _window(row, now):
    """One limit, or None where it is of an unknown kind or its figure cannot be used. One that is passed is used up."""
    if not isinstance(row, dict) or not isinstance(row.get("label"), str):
        return None
    kind = next((kind for word, kind in KINDS.items() if word in row["label"].lower()), None)
    used = _number(row.get("used_percent"))
    if kind is None or used is None or used < 0:
        return None
    resets = _reset(row.get("resets_at"))
    return Window(kind, min(used, 100.0), now, resets, SPANS.get(kind) or _month(resets), PLAN)


def parse(text, now):
    """The plan's limits in Hermes's answer, the shorter one first. An answer that is no usage report raises ValueError."""
    try:
        report = json.loads(text)
        provider, rows = report["provider"], report["windows"]
    except (ValueError, RecursionError, KeyError, TypeError) as error:
        raise ValueError("not a usage report") from error
    if provider != PROVIDER or not isinstance(rows, list):
        raise ValueError("not a usage report")
    return tuple(sorted((window for row in rows if (window := _window(row, now)) is not None), key=lambda window: window.span))


def ask(now=None, popen=subprocess.Popen, tool=find):
    """Ask Hermes for the plan's limits as they are now. Where it cannot tell them there is simply no usage.

    A tool that ends with an error, as it does without a key for the plan, raises OSError, one that takes too long
    subprocess.TimeoutExpired, and an answer that is no usage report ValueError.

    One that takes too long is not stopped. The first time Hermes is started after an update that was broken off, it
    finishes the update, which can take minutes and must not be broken off again. Until it is done it is not asked anew.
    """
    global _unfinished
    path = tool() if callable(tool) else tool
    if path is None:
        return ()
    if _unfinished is not None and _unfinished.poll() is None:
        raise OSError(f"{TOOL} is still busy with an earlier question")
    process = popen([str(path), *ARGUMENTS], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                    encoding="utf-8", errors="replace", env=vendor_tool.environment(**{UNTIL: str(time.time() + PATIENCE)}), **APART)
    try:
        answer, _ = process.communicate(timeout=PATIENCE)
    except subprocess.TimeoutExpired:
        _unfinished = process
        raise
    if process.returncode != 0:
        raise OSError(f"{TOOL} usage ended with {process.returncode}")
    return parse(answer, time.time() if now is None else now)
