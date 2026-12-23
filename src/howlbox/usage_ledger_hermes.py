"""What Hermes did on this computer in the last seven days: tokens by day and by model.

Hermes keeps a record for each of its agents. In it stand, for every conversation and every model that worked in it, the
sums of what the model read and wrote, and when they were first and last added to. Those sums are added up over all
agents. Only the numbers, their times, the names the conversation and the model go by and the times of the replies are
taken; what was said or done is not looked at. The records are opened read-only, nothing is written, no login is read and
no network is used.

The sums do not say on which day they grew. For a conversation that stayed within one day that is plain. One that ran
over several days is shared out by how often it was answered on each of them, which is close, but not exact.

The sums are of this computer only, and of every model Hermes used. They have nothing to do with how much of a plan is
used: that is asked of Hermes itself (`usage_hermes.py`).
"""
from collections import Counter
from datetime import date, timedelta
import re
import sqlite3
import time

import desktop_feeds
from feeds import db
from usage_days import BREATH, DAYS, _count
from usage_ledger import NAME, Took, summed

__all__ = ["Ledger", "hermes"]

SUMS = """SELECT session_id, model, api_call_count, input_tokens, cache_read_tokens, cache_write_tokens, output_tokens, first_seen, last_seen
          FROM session_model_usage WHERE last_seen >= ?"""
REPLIES = "SELECT timestamp FROM messages WHERE session_id = ? AND role = 'assistant' AND timestamp >= ? AND timestamp < ?"


def _day(moment):
    """The day of a moment, as this computer counts days, or None where it is no moment."""
    try:
        return date.fromtimestamp(moment)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _begins(day):
    return time.mktime(day.timetuple())


def _name(model):
    """A model's own name, without the company it was had from or the folder it lies in. None where it has none."""
    return (re.split(r"[/\\]", model)[-1][:NAME] if isinstance(model, str) else "") or None


def _took(calls, new, cached, kept, out):
    """What a line of sums comes to, or None where it is nothing. What took tokens was at least one step."""
    new, cached, kept, out = (_count(value) for value in (new, cached, kept, out))
    return Took(_count(calls) or 1, new + cached + kept, cached, out) if new + cached + kept + out else None


def _shared(took, replies):
    """What `took` comes to on each day, by how many `replies` each had. The days together make up the whole, to the last token."""
    parts = took.steps, took.given - took.cached, took.cached, took.out
    whole, so_far, before, shares = sum(replies.values()), 0, (0,) * len(parts), {}
    for day in sorted(replies):
        so_far += replies[day]
        until = tuple(part * so_far // whole for part in parts)
        steps, fresh, cached, out = (now - then for now, then in zip(until, before))
        shares[day], before = Took(steps, fresh + cached, cached, out), until
    return shares


def _read(path, opened):
    """What each conversation in a record took since the moment `opened`, by day and model, and whether that had to be shared out."""
    talks = {}
    with db(path) as c:
        for talk, model, *counts, first, last in c.execute(SUMS, (opened,)).fetchall():
            took, began, ended = _took(*counts), _day(first), _day(last)
            if took is None or ended is None:
                continue
            days, over = {ended: took}, began is not None and began < ended
            if over:
                rows = c.execute(REPLIES, (talk, _begins(began), _begins(ended + timedelta(days=1))))
                days = _shared(took, replies) if (replies := Counter(day for at, in rows if (day := _day(at)) is not None)) else days
            sums, spread = talks.get(talk, ({}, False))
            for day, part in days.items():
                key = day, _name(model)
                sums[key] = sums.get(key, Took()) + part
            talks[talk] = sums, spread or over
    return talks


def _state(path):
    """What tells that a record was written to since. Something new stands in the file beside it (`-wal`) at first. None where there is no record."""
    def of(file):
        try:
            state = file.stat()
        except FileNotFoundError:
            return None
        return state.st_ino, state.st_size, state.st_mtime_ns
    return (of(path), of(path.with_name(path.name + "-wal"))) if path.is_file() else None


class Ledger:
    """The sums of the last days over all of Hermes's agents. Each call reads only the records that were written to since the one before."""

    def __init__(self, clock=time.time, breath=BREATH):
        self._clock = clock
        self._breath = breath
        # What each agent's record told last, by the agent's name: from when on it was read, how the record was then, and what it told.
        self._known = {}

    def _look(self, opened):
        """Read every agent's record. One that cannot be read now, or is of an older Hermes without these sums, counts with what it told last.

        That is not written down here: the reader of replies opens the same records every few seconds, and tells of it.
        """
        agents = desktop_feeds.hermes_profiles(strict=True)
        records = {desktop_feeds.DEFAULT: desktop_feeds.HERMES_DB, **{name: folder / "state.db" for name, folder in agents.items()}}
        now = {}
        for agent, path in records.items():
            # How it is is looked at first: what is written meanwhile is then noticed the next time.
            state = _state(path)
            if state is None:
                continue
            known = self._known.get(agent, (None, None, {}))
            if known[:2] != (opened, state):
                try:
                    known = opened, state, _read(path, opened)
                except sqlite3.Error:
                    known = None, None, known[2]
                time.sleep(self._breath)
            now[agent] = known
        self._known = now

    def __call__(self):
        """The week in the shape the page draws, alone in a tuple; an empty tuple when nothing was done in it.

        `spread` says that some of it was shared out among days, and so is not exact by day.
        """
        today = date.fromtimestamp(self._clock())
        first = today - timedelta(days=DAYS - 1)
        self._look(_begins(first))
        week, spread = {}, False
        for agent, (_, _, talks) in self._known.items():
            for talk, (sums, over) in talks.items():
                # A conversation can go back further than the week, and one that is dated ahead of today waits for its day.
                within = {key: took for key, took in sums.items() if first <= key[0] <= today}
                if within:
                    week[agent, talk], spread = within, spread or over
        return ({**summed(week, first), "spread": spread},) if week else ()


def hermes(**options):
    """The ledger of Hermes, over the main agent and all others."""
    return Ledger(**options)
