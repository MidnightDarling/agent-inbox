"""What Antigravity did on this computer in the last seven days: tokens by day, by who took them and by model.

Antigravity's desktop app keeps a log beside each conversation and adds a line for every step a model took, with the
tokens of that step, and one for each time it compacted a conversation that had grown long. Those numbers are added up.
Only the numbers, their time and the model's name are taken from a line; what was said, thought or done is not looked at.
Nothing is written, no login is read and no network is used. The sums live in memory and are gone with the program. They
are of this computer only, so they are not the plan's own figure.

The app's list of conversations names only those the user holds. A subagent has a log of its own and no entry there. So
the logs are found by their folders, and the list only tells which of them belong to a conversation of the user's.
"""
from dataclasses import dataclass
from datetime import date, timedelta
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import time

import feeds
from usage_days import BREATH, DAYS, _count

__all__ = ["Ledger", "antigravity"]

# What a step of a model is called among the other lines of a log, and what the app writes when it has compacted the
# conversation by itself. Both take tokens, but the second does not say which model it was.
STEP, COMPACTED = "PLANNER_RESPONSE", "CHECKPOINT"
MARKS = tuple(f'"{kind}"'.encode() for kind in (STEP, COMPACTED))
# Stands where a model's name would, for what compacting took.
COMPACTING = object()
# Where the log lies in a conversation's folder.
LOG = Path(".system_generated", "logs", "transcript.jsonl")
# The most characters of a model's name that are taken.
NAME = 80
# What is known of a log before it was read: the file as it was then, read up to here, the last line's length and hash,
# and what the steps took.
NOTHING = None, 0, (0, hash(b"")), {}


@dataclass(frozen=True)
class Took:
    """What some steps took together. `given` is all that the models were given to read, `cached` the part of it from their cache."""
    steps: int = 0
    given: int = 0
    cached: int = 0
    out: int = 0

    def __add__(self, other):
        return Took(self.steps + other.steps, self.given + other.given, self.cached + other.cached, self.out + other.out)

    @property
    def used(self):
        """The tokens as the days count them, here as for the other apps (`usage_days`): without what was read again from a cache."""
        return self.given - self.cached + self.out

    def told(self):
        """The same under the names the page uses."""
        return {"steps": self.steps, "in": self.given, "cached": self.cached, "out": self.out}


def _step(line):
    """The step in a line of a log: when it was, who took it, and what it took. None where there is none.

    Who took it is the model's name, or None where a step names none. Compacting is a step as well: under the model's
    name if it gives one, which the app does not do so far, and else under COMPACTING.
    """
    if not any(mark in line for mark in MARKS):
        return None
    entry = json.loads(line)
    if entry["type"] not in (STEP, COMPACTED):
        return None
    new, cached, kept, out = (_count(entry.get(f"{name}_tokens")) for name in ("input", "cache_read", "cache_write", "output"))
    if not new + cached + kept + out:
        return None
    model, unnamed = entry.get("model"), COMPACTING if entry["type"] == COMPACTED else None
    who = model[:NAME] if isinstance(model, str) and model else unnamed
    return feeds.stamp(entry["created_at"]), who, Took(1, new + cached + kept, cached, out)


def _logs(folder):
    """Where the log of each conversation would be, by the conversation's id. A folder that is a link could lead anywhere."""
    try:
        with os.scandir(folder) as entries:
            return {entry.name.lower(): Path(entry.path) / LOG for entry in entries
                    if re.fullmatch(feeds.UUID, entry.name) and entry.is_dir(follow_symlinks=False)}
    except FileNotFoundError:
        return {}


def _all(sums):
    return sum(sums, Took())


def _part(week):
    """What some conversations took, and how many they are."""
    return {"conversations": len(week), **_all(took for sums in week.values() for took in sums.values()).told()}


def _by_day(week, first):
    """The tokens of each day, today last."""
    tokens = {}
    for sums in week.values():
        for (day, _), took in sums.items():
            tokens[day] = tokens.get(day, 0) + took.used
    days = [first + timedelta(days=at) for at in range(DAYS)]
    return tuple({"date": day.isoformat(), "tokens": tokens.get(day, 0)} for day in days)


def _by_model(week):
    """What each model took, the one that used most first, and what compacting took, or None. Steps that name no model stand under None."""
    models = {}
    for sums in week.values():
        for (_, who), took in sums.items():
            models[who] = models.get(who, Took()) + took
    compacting = models.pop(COMPACTING, None)
    ordered = sorted(models.items(), key=lambda entry: (-entry[1].used, entry[0] or ""))
    return {"models": [{"name": model, **took.told()} for model, took in ordered], "compacting": compacting and compacting.told()}


def summed(week, first, parts=None):
    """A week in the shape the page draws: the tokens of each day from `first` on, what was done in all, by whom (`parts`), and with which model.

    `week` holds what each conversation took, by the day and by who took it.
    """
    return {"days": _by_day(week, first), **_all(took for sums in week.values() for took in sums.values()).told(),
            "parts": parts, **_by_model(week)}


class Ledger:
    """The sums of the last days. Each call reads only what was added to the logs since the one before."""

    def __init__(self, root, clock=time.time, breath=BREATH):
        self._root = root
        self._clock = clock
        self._breath = breath
        # What is known of each conversation's log, in the shape of NOTHING. Its steps are summed up by day and by who took them.
        self._known = {}
        # The conversations the user holds, as the app last listed them, or None as long as the list could not be read.
        self._held = None

    def _follow(self, path, state, known):
        """What is known of a log now, going on from what was `known` of it. `state` is the file's, from before it is opened."""
        was, place, (length, mark), sums = known
        now = state.st_ino, state.st_size, state.st_mtime_ns
        if now == was:
            return known
        # What is added makes a log longer. Another file in its place, or one written to without growing, was written anew.
        if was and (now[0] != was[0] or now[1] <= was[1]):
            _, place, (length, mark), sums = NOTHING
        last = None
        with path.open("rb") as file:
            file.seek(place - length)
            if hash(file.read(length)) != mark:
                # So was one that has grown past the old mark since: what was read last is not there any more. It starts over.
                _, place, (length, mark), sums = NOTHING
                file.seek(0)
            sums = dict(sums)
            for line in file:
                # A line still being written is left for the next time.
                if not line.endswith(b"\n"):
                    break
                place, last = place + len(line), line
                try:
                    found = _step(line)
                    if found is None:
                        continue
                    at, who, took = found
                    key = date.fromtimestamp(at), who
                except (ValueError, RecursionError, KeyError, TypeError, AttributeError, OverflowError, OSError):
                    continue
                sums[key] = sums.get(key, Took()) + took
        time.sleep(self._breath)
        return now, place, (len(last), hash(last)) if last else (length, mark), sums

    def _look(self, first):
        """Follow every log that was touched since the day `first`. One that is no longer there counts no longer."""
        opened = time.mktime(first.timetuple())
        now = {}
        for talk, path in _logs(self._root / "brain").items():
            known = self._known.get(talk, NOTHING)
            try:
                state = path.lstat()
                # Only a plain file in folders of its own: a pipe would never end, and a link could lead anywhere.
                plain = stat.S_ISREG(state.st_mode) and not any(folder.is_symlink() for folder in path.parents[:2])
                if plain and state.st_mtime >= opened:
                    now[talk] = self._follow(path, state, known)
            except FileNotFoundError:
                continue
            except OSError:
                now[talk] = known
        self._known = now

    def _conversations(self):
        """The conversations the user holds, by id. While the list cannot be read, the last one stands.

        That is not written down here: the reader of replies opens the same list every few seconds, and tells of it.
        """
        try:
            with feeds.db(self._root / feeds.AG.name) as c:
                rows = c.execute("select conversation_id from conversation_summaries where nesting_depth=0").fetchall()
            self._held = {talk.lower() for talk, in rows if isinstance(talk, str)}
        except sqlite3.Error:
            pass
        return self._held

    def __call__(self):
        """The week in the shape the page draws, alone in a tuple; an empty tuple when nothing was done in it."""
        today = date.fromtimestamp(self._clock())
        first = today - timedelta(days=DAYS - 1)
        self._look(first)
        # A log can go back further than the week, and a step that is dated ahead of today waits for its day.
        within = {talk: {key: took for key, took in sums.items() if first <= key[0] <= today} for talk, (*_, sums) in self._known.items()}
        week = {talk: sums for talk, sums in within.items() if sums}
        if not week:
            return ()
        held = self._conversations()
        parts = None if held is None else {
            "own": _part({talk: sums for talk, sums in week.items() if talk in held}),
            "others": _part({talk: sums for talk, sums in week.items() if talk not in held})}
        return (summed(week, first, parts),)


def antigravity(root=None, **options):
    """The ledger of Antigravity's desktop app."""
    return Ledger(feeds.AG.parent if root is None else root, **options)
