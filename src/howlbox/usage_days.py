"""Tokens used on each of the last seven days, added up from records the apps leave on this computer.

Claude Code and Codex write down, with every answer, how many tokens it took. Those numbers are added up by day.
Only the numbers, their time and the name an answer goes by are taken from a record; what was said is not looked at.
Nothing is written, no login is read and no network is used. The sums live in memory and are gone with the program.

What an app reads again from its own cache is left out: it repeats with every answer, would drown everything else,
and counts for little against a plan. The sums are of this computer only, so they are not the plan's own figure.
"""
from datetime import date, timedelta
import json
import stat
import time

import feeds

__all__ = ["Days", "claude_days", "codex_days"]

DAYS = 7
# A breath between two files, so that the first look at a week of records does not hold up the panel.
BREATH = .002


def _count(value):
    return value if type(value) is int and value > 0 else 0


def claude_answer(line, before):
    """One answer in a line of Claude Code's record: its name, when it was, and its tokens, or None.

    An answer is written down several times while it grows, each time under the same name and with the count so far.
    """
    if b'"usage"' not in line or b'"assistant"' not in line:
        return None, before
    entry = json.loads(line)
    message = entry["message"]
    used = message["usage"]
    if entry["type"] != "assistant":
        return None, before
    tokens = sum(_count(used.get(name)) for name in ("input_tokens", "cache_creation_input_tokens", "output_tokens"))
    return ((message["id"], entry.get("requestId")), feeds.stamp(entry["timestamp"]), tokens), before


def _spent(counts):
    return max(0, _count(counts.get("input_tokens")) - _count(counts.get("cached_input_tokens"))) + _count(counts.get("output_tokens"))


def codex_answer(line, before):
    """One answer in a line of Codex's session log, as `claude_answer` gives it. `before` is the session's sum so far.

    Codex notes the sum of the whole session and what the last answer took. It repeats a note when only the limits
    have changed, so an answer counts only when the sum has moved.
    """
    if b'"token_count"' not in line or b'"total_token_usage"' not in line:
        return None, before
    entry = json.loads(line)
    payload = entry["payload"]
    if entry["type"] != "event_msg" or payload["type"] != "token_count":
        return None, before
    total, last = payload["info"]["total_token_usage"], payload["info"].get("last_token_usage")
    now = _spent(total)
    if now == before:
        return None, before
    # A log that goes on from another session starts with that one's sum: only the last answer is its own.
    grown = now - before if before is not None and now > before else _spent(last) if isinstance(last, dict) else now
    return ((entry["timestamp"], now), feeds.stamp(entry["timestamp"]), grown), now


class Days:
    """The sums of the last days. Each call reads only what was added to the records since the one before."""

    def __init__(self, files, answer, clock=time.time, breath=BREATH):
        self._files = files
        self._answer = answer
        self._clock = clock
        self._breath = breath
        # How far each file has been read, with what its reader has to remember; and every answer of the last days.
        self._places = {}
        self._answers = {}

    def _read(self, path, size, first):
        place, before = self._places.get(path, (0, None))
        if size < place:
            place, before = 0, None
        if size == place:
            return
        with path.open("rb") as file:
            file.seek(place)
            for line in file:
                # A line still being written is left for the next time.
                if not line.endswith(b"\n"):
                    break
                place += len(line)
                try:
                    found, before = self._answer(line, before)
                    if found is None:
                        continue
                    name, at, tokens = found
                    day = date.fromtimestamp(at)
                    if day >= first:
                        known = self._answers.get(name)
                        self._answers[name] = (day, max(tokens, known[1]) if known else tokens)
                except (ValueError, RecursionError, KeyError, TypeError, AttributeError, OverflowError, OSError):
                    continue
        self._places[path] = (place, before)

    def __call__(self):
        """The tokens of each of the last seven days, today last, or nothing when there were none."""
        today = date.fromtimestamp(self._clock())
        first = today - timedelta(days=DAYS - 1)
        opened = time.mktime(first.timetuple())
        self._answers = {name: (day, tokens) for name, (day, tokens) in self._answers.items() if day >= first}
        for path in self._files():
            try:
                state = path.lstat()
                # Only a plain file: a pipe would never end, and a link could lead anywhere.
                if stat.S_ISREG(state.st_mode) and state.st_mtime >= opened:
                    self._read(path, state.st_size, first)
                    time.sleep(self._breath)
            except OSError:
                continue
        sums = {}
        for day, tokens in self._answers.values():
            sums[day] = sums.get(day, 0) + tokens
        days = [first + timedelta(days=at) for at in range(DAYS)]
        return tuple({"date": day.isoformat(), "tokens": sums.get(day, 0)} for day in days) if any(sums.get(day) for day in days) else ()


def claude_days(root=None, **options):
    root = feeds.CLAUDE if root is None else root
    return Days(lambda: root.rglob("*.jsonl"), claude_answer, **options)


def codex_days(root=None, **options):
    root = feeds.CODEX if root is None else root
    return Days(lambda: (path for folder in ("sessions", "archived_sessions") for path in (root / folder).rglob("rollout-*.jsonl")),
                codex_answer, **options)
