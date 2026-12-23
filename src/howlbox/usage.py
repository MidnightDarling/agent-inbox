"""Subscription usage, read only from records the apps leave on this computer.

Nothing here reads a login or a token, and nothing here uses the network.
Claude is covered by two sources that Anthropic's own apps write:

* the usage history Claude desktop keeps. It is written at irregular moments,
  a few times a day at most and sometimes not for days, and has no reset
  times, so its figures can be a day or more behind;
* the rate limits Claude Code hands to a status line command. A status line
  that runs this file passes them to `record_status`, and they are read back
  with their reset times. Only the command-line Claude Code runs a status
  line command; the Claude desktop app does not.

Claude's separate weekly limit for one model appears in neither source, so it
is not reported.
"""
from dataclasses import dataclass, replace
import json
import logging
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import system

__all__ = ["Window", "SPANS", "claude", "claude_history", "claude_status", "record_status", "believable", "current", "present"]

HISTORY = system.client_data() / "Claude/plan-usage-history.json"
STATUS = system.data_dir() / "claude-usage.json"
# How long each subscription window lasts, in seconds, in the order they are reported.
SPANS = {"five_hour": 5 * 3600, "seven_day": 7 * 86400}
_HISTORY_KEYS = {"five_hour": "fh", "seven_day": "sd"}
SPEND = "spend_limit"
_SPEND_PERIODS = {
    "daily": ("spend_day", 86400),
    "weekly": ("spend_week", 7 * 86400),
    "monthly": ("spend_month", 31 * 86400),
}
_SPEND_KINDS = {kind for kind, _ in _SPEND_PERIODS.values()} | {SPEND}
# Upper bound for trusting or retiring a spend record whose period was omitted, without assigning it a display span.
_MAX_SPEND_AGE = 31 * 86400
# How far, in seconds, this computer's clock may differ from the clock that dated a figure or set a reset time.
SKEW = 3600


@dataclass(frozen=True)
class Window:
    """How much of one allowance was used when an app last recorded it."""
    kind: str
    used: float
    seen_at: float
    resets_at: float | None = None
    # How long the window lasts, in seconds, for an app whose windows are not the ones named in SPANS.
    span: float | None = None
    # Which of an app's allowances the window belongs to, for an app that has more than one.
    group: str | None = None


def _number(value):
    """A finite number that is not a boolean, or None."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def _percent(value):
    number = _number(value)
    return number if number is not None and 0 <= number <= 100 else None


def _spend_percent(value):
    """Spend limits can exceed 100% once the gateway cap is passed."""
    number = _number(value)
    return number if number is not None and number >= 0 else None


def _moment(value):
    number = _number(value)
    return number if number is not None and number > 0 else None


def _load(path):
    """The JSON object in a file. None when there is no file; None with a warning when it cannot be used."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError, RecursionError) as error:
        logging.warning("Usage record %s could not be read: %s", Path(path).name, type(error).__name__)
        return None
    if not isinstance(data, dict):
        logging.warning("Usage record %s is not a JSON object", Path(path).name)
        return None
    return data


def claude_history(path=None):
    """The newest sample in Claude desktop's usage history.

    Only the two percentages and the time of the sample are taken; the
    organisation identifier stored beside them is never read.
    """
    path = HISTORY if path is None else path
    data = _load(path)
    if data is None:
        return ()
    samples = data.get("samples")
    if not isinstance(samples, list):
        logging.warning("Usage history %s has no list of samples", Path(path).name)
        return ()
    dated = [(seen, entry) for entry in samples
             if isinstance(entry, dict) and (seen := _moment(entry.get("t"))) is not None]
    if not dated:
        return ()
    milliseconds, newest = max(dated, key=lambda pair: pair[0])
    figures = newest.get("u")
    if not isinstance(figures, dict):
        return ()
    return tuple(Window(kind, used, milliseconds / 1000) for kind, key in _HISTORY_KEYS.items()
                 if (used := _percent(figures.get(key))) is not None)


def _limits(source):
    """The subscription and gateway spend windows found in a `rate_limits` object, as plain figures."""
    found = {}
    for kind in SPANS:
        window = source.get(kind)
        if not isinstance(window, dict):
            continue
        used = _percent(window.get("used_percentage"))
        if used is not None:
            found[kind] = {"used_percentage": used, "resets_at": _moment(window.get("resets_at"))}
    spend = source.get(SPEND)
    if isinstance(spend, dict):
        used = _spend_percent(spend.get("used_percentage"))
        if used is not None:
            entry = {"used_percentage": used, "resets_at": _moment(spend.get("resets_at"))}
            if spend.get("period") in _SPEND_PERIODS:
                entry["period"] = spend["period"]
            found[SPEND] = entry
    return found


def _replace(path, text):
    """Write a file in one step, so a reader never finds half of it."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            file.write(text)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def record_status(text, path=None, now=None):
    """Keep the rate limits from one status line input, given as text or UTF-8 bytes. True when a record was written.

    Claude Code leaves `rate_limits` out until the first reply of a session,
    so input without usable limits keeps the previous record. Nothing else
    from the input is stored.
    """
    try:
        payload = json.loads(text)
    except (ValueError, RecursionError):
        return False
    source = payload.get("rate_limits") if isinstance(payload, dict) else None
    limits = _limits(source) if isinstance(source, dict) else {}
    if not limits:
        return False
    record = {"seen_at": time.time() if now is None else now, "rate_limits": limits}
    _replace(STATUS if path is None else path, json.dumps(record))
    return True


def _status_window(kind, figures, seen):
    if kind == SPEND:
        spend_kind, span = _SPEND_PERIODS.get(figures.get("period"), (SPEND, None))
        return Window(spend_kind, figures["used_percentage"], seen, figures["resets_at"], span)
    return Window(kind, figures["used_percentage"], seen, figures["resets_at"])


def claude_status(path=None):
    """The rate limits last kept by `record_status`."""
    path = STATUS if path is None else path
    data = _load(path)
    if data is None:
        return ()
    seen, source = _moment(data.get("seen_at")), data.get("rate_limits")
    if seen is None or not isinstance(source, dict):
        logging.warning("Usage record %s has no time or no limits", Path(path).name)
        return ()
    return tuple(_status_window(kind, figures, seen) for kind, figures in _limits(source).items())


def _slot(kind):
    return SPEND if kind in _SPEND_KINDS else kind if kind in SPANS else None


def _max_age(window):
    return (window.span or _MAX_SPEND_AGE) if window.kind in _SPEND_KINDS else SPANS[window.kind]


def _believable(window, now):
    """A figure as far as its dates can be trusted: None when dated in the future, and without a reset time no window could have."""
    if _slot(window.kind) is None or window.seen_at > now + SKEW:
        return None
    if window.resets_at is not None and window.resets_at > window.seen_at + _max_age(window) + SKEW:
        return replace(window, resets_at=None)
    return window


def believable(window):
    """A window that carries its own length, without its reset time if that lies further away than the window lasts."""
    beyond = window.resets_at is not None and window.span is not None and window.resets_at > window.seen_at + window.span + SKEW
    return replace(window, resets_at=None) if beyond else window


def present(window, now):
    """A window that carries its own length, as far as it still describes the present, or None.

    It is out of date when it is dated in the future, when its reset time has
    passed, or, with no reset time, when it is older than the window is long.
    A reset time further away than the window lasts is not believed.
    """
    if window.span is None or window.seen_at > now + SKEW:
        return None
    window = believable(window)
    if window.resets_at is not None:
        return window if window.resets_at > now else None
    return window if now - window.seen_at < window.span else None


def current(windows, now):
    """The freshest figure for each window, leaving out any that no longer describes the present.

    A figure is out of date once its own reset time has passed, once any
    source shows that the window reset after the figure was recorded, or,
    when no reset time is known, once it is older than the window is long.
    """
    trusted = [checked for window in windows if (checked := _believable(window, now)) is not None]
    slots = (*SPANS, SPEND)
    newest = {}
    for slot in slots:
        candidates = [window for window in trusted if _slot(window.kind) == slot]
        resets = [window.resets_at for window in candidates if window.resets_at is not None and window.resets_at <= now]
        last_reset = max(resets, default=None)
        live = [window for window in candidates
                if (window.resets_at is None or window.resets_at > now)
                and (last_reset is None or window.seen_at >= last_reset)
                and (window.resets_at is not None or now - window.seen_at < _max_age(window))]
        if live:
            newest[slot] = max(live, key=lambda window: window.seen_at)
    return tuple(newest[slot] for slot in slots if slot in newest)


def claude(now=None, history=None, status=None):
    """Claude's current usage from both local sources."""
    now = time.time() if now is None else now
    return current(claude_history(history) + claude_status(status), now)


def main(argv=None):
    """Status line entry. Claude Code pipes its status line input here.

    The input is read as bytes because it is UTF-8 whatever encoding the
    console uses. With no arguments nothing is printed; given another command
    (optionally after `--`), the same bytes are piped on to it so an existing
    status line keeps working. A record that cannot be written is left for the
    next run.
    """
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments[:1] == ["--"]:
        arguments = arguments[1:]
    raw = sys.stdin.buffer.read()
    try:
        record_status(raw)
    except OSError as error:
        logging.warning("Usage record %s could not be written: %s", STATUS.name, type(error).__name__)
    if not arguments:
        return 0
    try:
        return subprocess.run(arguments, input=raw).returncode
    except OSError as error:
        logging.warning("Status line command could not be run: %s", type(error).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
