"""Tokens used on each of the last seven days, added up from records the apps leave on this computer.

Claude Code and Codex write down, with every answer, how many tokens it took. Those numbers are added up by day.
Only the numbers, their time, the name an answer goes by and the model's name are taken from a record; what was said
is not looked at. The model's name is for the ledger that adds the same answers up by model (`usage_ledger_answers.py`).
Nothing is written, no login is read and no network is used. The sums live in memory and are gone with the program.

What an app reads again from its own cache is left out: it repeats with every answer, would drown everything else,
and counts for little against a plan. The sums are of this computer only, so they are not the plan's own figure.
"""
from datetime import date, timedelta
import json
import stat
import time

import feeds

__all__ = ["Days", "claude_answer", "claude_days", "claude_said", "codex_answer", "codex_days", "codex_said", "rollout", "rollouts"]

DAYS = 7
# A breath between two files, so that the first look at a week of records does not hold up the panel.
BREATH = .002
# A forked session writes its copy of the other one in one go: two of its lines are never this many seconds apart.
COPYING = 1
# No answer, and no session, takes this many tokens. A number that large is none that a record can mean.
MOST = 10 ** 12


def _count(value):
    return value if type(value) is int and 0 < value < MOST else 0


def _used(given, cached, out):
    """An answer's tokens as the days count them, from its three counts: without what it read again from its cache."""
    return given - cached + out


def claude_said(line, before):
    """One answer in a line of Claude Code's record, or None: its name, when it was, the model it names, and its counts.

    The counts are three: what the model was given to read, the part of that it read again from its cache, and what it
    wrote. An answer is written down several times while it grows, each time under the same name and with the count so far.
    """
    if b'"usage"' not in line or b'"assistant"' not in line:
        return None, before
    entry = json.loads(line)
    message = entry["message"]
    used = message["usage"]
    if entry["type"] != "assistant":
        return None, before
    new, made, cached, out = (_count(used.get(name)) for name in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"))
    return ((message["id"], entry.get("requestId")), feeds.stamp(entry["timestamp"]), message.get("model"), (new + made + cached, cached, out)), before


def claude_answer(line, before):
    """One answer in a line of Claude Code's record: its name, when it was, and its tokens, or None."""
    found, before = claude_said(line, before)
    if found is None:
        return None, before
    name, at, _, counts = found
    return (name, at, _used(*counts)), before


def _counts(usage):
    """What a note of Codex's counts, as the three counts of `claude_said`. Codex counts what was read again from a cache within what was read."""
    given = _count(usage.get("input_tokens"))
    return given, min(given, _count(usage.get("cached_input_tokens"))), _count(usage.get("output_tokens"))


def _grown(now, before, tokens):
    """What one answer took, from the counts of the sum after it and before it. They make `tokens` as the days count them, also where a count went down."""
    out = min(max(0, now[2] - before[2]), tokens)
    cached = max(0, now[1] - before[1])
    return tokens - out + cached, cached, out


def _copied(entry, fork):
    """Whether a line of a forked session was copied from the one it came from, and the fork as the next line needs it."""
    at, bound = feeds.stamp(entry["timestamp"]), fork[1]
    if type(bound) is int and type(entry.get("ordinal")) is int:
        copied = entry["ordinal"] < bound
    else:
        copied = at - fork[0] <= COPYING
    return copied, (at, bound) if copied else None


def _counted(line, before):
    """One answer in a line of Codex's session log, or None: its name, when it was, its tokens and its counts.

    Codex notes the sum of the whole session and what the last answer took. It repeats a note when only the limits
    have changed, so an answer counts only when the sum has moved. `before` is the counts of that sum so far; while the
    history of a forked session goes by, the fork: it starts with a copy of the other session under new times, which is
    counted there already; and the session's id, as its log says it at the start. The name of an answer begins with that
    id, or with None where the log does not say it (`Days` then puts the file's name in its place).
    """
    summed, fork, session = before or (None, None, None)
    if before is None and b'"session_meta"' in line:
        entry = json.loads(line)
        source = entry["payload"]
        meta = entry["type"] == "session_meta"
        forked = meta and isinstance(source.get("forked_from_id"), str)
        own = source.get("id") if meta else None
        return None, (None, (feeds.stamp(entry["timestamp"]), source.get("forked_from_ordinal_exclusive")) if forked else None,
                      own if isinstance(own, str) and own else None)
    counted = b'"token_count"' in line and b'"total_token_usage"' in line
    if not counted and not fork:
        return None, before
    entry = json.loads(line)
    copied, fork = _copied(entry, fork) if fork else (False, None)
    payload = entry["payload"]
    if not counted or entry["type"] != "event_msg" or payload["type"] != "token_count":
        return None, (summed, fork, session)
    total, last = payload["info"]["total_token_usage"], payload["info"].get("last_token_usage")
    counts = _counts(total)
    now = _used(*counts)
    if copied or (summed is not None and now == _used(*summed)):
        return None, (counts, fork, session)
    # A log that goes on from another session starts with that one's sum: only the last answer is its own.
    if summed is not None and now > _used(*summed):
        grown = _grown(counts, summed, now - _used(*summed))
    else:
        grown = _counts(last) if isinstance(last, dict) else counts
    # An answer goes by its session, its moment and the counts of the sum after it. A session found in two places says them
    # alike and counts once; two sessions count apart, even where they noted the same tokens at the same moment.
    return ((session, entry["timestamp"], counts), feeds.stamp(entry["timestamp"]), _used(*grown), grown), (counts, None, session)


def codex_answer(line, before):
    """One answer in a line of Codex's session log, as `claude_answer` gives it."""
    found, before = _counted(line, before)
    return (None if found is None else found[:3]), before


def codex_said(line, before):
    """One answer in a line of Codex's session log, as `claude_said` gives it. Its model is the one its turn named.

    Codex names the model when a turn begins (`turn_context`). A turn that names none has no model: it does not take the
    one of the turn before. `before` is what `codex_answer` remembers, and the model of the turn.
    """
    counting, model = before or (None, None)
    if b'"turn_context"' in line:
        entry = json.loads(line)
        if isinstance(entry, dict) and entry.get("type") == "turn_context":
            given = entry.get("payload")
            named = given.get("model") if isinstance(given, dict) else None
            model = named if isinstance(named, str) and named else None
    found, counting = _counted(line, counting)
    if found is None:
        return None, (counting, model)
    name, at, _, counts = found
    return (name, at, model, counts), (counting, model)


class Days:
    """The sums of the last days. Each call reads only what was added to the records since the one before."""

    def __init__(self, files, answer, clock=time.time, breath=BREATH, apart=None):
        self._files = files
        self._answer = answer
        # What tells the answers of a file apart from those of another, where they are not named by their session: by its path.
        self._apart = apart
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
                    name, at, *taken = found
                    if self._apart and name[0] is None:
                        name = (self._apart(path), *name[1:])
                    day = date.fromtimestamp(at)
                    if day >= first:
                        self._keep(name, day, taken)
                except (ValueError, RecursionError, KeyError, TypeError, AttributeError, OverflowError, OSError):
                    continue
        self._places[path] = (place, before)

    def _keep(self, name, day, taken):
        """Keep what an answer took, as its reader gives it: here its tokens. Of an answer written down more than once, the most counts."""
        known = self._answers.get(name)
        self._answers[name] = (day, max(taken[0], known[1]) if known else taken[0])

    def _look(self, first):
        """Read what was added to the records since the last look, and forget what is older than the day `first`."""
        opened = time.mktime(first.timetuple())
        self._answers = {name: kept for name, kept in self._answers.items() if kept[0] >= first}
        for path in self._files():
            try:
                state = path.lstat()
                # Only a plain file: a pipe would never end, and a link could lead anywhere.
                if stat.S_ISREG(state.st_mode) and state.st_mtime >= opened:
                    self._read(path, state.st_size, first)
                    time.sleep(self._breath)
            except OSError:
                continue

    def __call__(self):
        """The tokens of each of the last seven days, today last, or nothing when there were none."""
        today = date.fromtimestamp(self._clock())
        first = today - timedelta(days=DAYS - 1)
        self._look(first)
        sums = {}
        for day, tokens in self._answers.values():
            sums[day] = sums.get(day, 0) + tokens
        days = [first + timedelta(days=at) for at in range(DAYS)]
        return tuple({"date": day.isoformat(), "tokens": sums.get(day, 0)} for day in days) if any(sums.get(day) for day in days) else ()


def claude_days(root=None, **options):
    root = feeds.CLAUDE if root is None else root
    return Days(lambda: root.rglob("*.jsonl"), claude_answer, **options)


def rollout(path):
    """What a session goes by where its log does not say its id: the log's name, which holds the id and stays when it is archived."""
    return path.name


def rollouts(root):
    """What finds Codex's session logs under its folder `root`: those of its sessions and of the archived ones."""
    return lambda: (path for folder in ("sessions", "archived_sessions") for path in (root / folder).rglob("rollout-*.jsonl"))


def codex_days(root=None, **options):
    return Days(rollouts(feeds.CODEX if root is None else root), codex_answer, apart=rollout, **options)
