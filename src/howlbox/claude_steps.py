"""What Claude did on its way to a reply, and what it is doing now.

Claude Code writes a line into a conversation's transcript for every step it takes. From such a line only these are taken:
which kind of step it was, which model took it, the name of the file or of the tool, the words with which Claude itself describes a command, how
many lines a change added and took away, when it began and ended, whether it failed, and whether it waits for the user. A command, a result, a search, an
address and what Claude thinks are never handed on. Nothing is kept: the steps behind a reply are read when somebody opens
that reply, and who is at work now is held in memory.

Transcripts grow to a hundred megabytes and more. So they are read from the end, and only as far back as the way began.
"""
import json
from pathlib import Path
import re
import time

import feeds
from claude_way import LONG, Way, as_dict, parts_of

# How much of a transcript's end is read at first to find where a way began, and how much at most.
FIRST, MOST = 2 * 1024 * 1024, 64 * 1024 * 1024
# A conversation in which nothing was done for this many seconds is not said to be at work: its app may have been closed. Thinking
# and writing a long file leave no line either, and in one way of seven that takes longer than two minutes.
# While a step is under way it is waited for longer (`LONG`), because a build can take its time, and a question to the user is held
# for a day: people come back to one after hours.
QUIET, DAY = 600, 86400
# How an answer can break off. An error of the service, such as a limit that was reached, is written down as an answer too.
BROKEN = ("stop_sequence", "refusal")
# What stands in the transcript where the user stopped it.
STOPPED = "[Request interrupted by user"
# One of these is in every line that ends a way, and in some others. Only a line with one of them is looked at closely.
ENDINGS = tuple(mark.encode() for mark in ("end_turn", "isApiErrorMessage", STOPPED, *BROKEN))


def _entry(line):
    """What a line of a transcript holds, or None for one that is damaged or is a subagent's."""
    try:
        entry = json.loads(line)
    except (ValueError, RecursionError):
        return None
    return entry if isinstance(entry, dict) and not entry.get("isSidechain") else None


def _ending(line):
    """Where a way ends: the name of the answer it ends with, "" where it was stopped or broke off, or None for any other line."""
    if not any(mark in line for mark in ENDINGS):
        return None
    entry = _entry(line) or {}
    if entry.get("type") == "assistant":
        message = as_dict(entry.get("message"))
        if entry.get("isApiErrorMessage") is True or message.get("stop_reason") in BROKEN:
            return ""
        return str(message.get("id") or entry.get("uuid")) if message.get("stop_reason") == "end_turn" else None
    stopped = entry.get("type") == "user" and any(str(part.get("text", "")).startswith(STOPPED) for part in parts_of(entry))
    return "" if stopped else None


def _back(file, end, found):
    """Look at the lines before `end`, further and further back, until `found` makes something of them. None where it never does.

    `found(lines, whole)` gets each line with the place where it begins, and whether they go back to the transcript's beginning.
    """
    size = FIRST
    while True:
        begin = max(0, end - size)
        file.seek(begin)
        if begin:
            file.readline()
        lines = []
        while (place := file.tell()) < end and (line := file.readline()).endswith(b"\n"):
            lines.append((place, line))
        answer = found(lines, begin == 0)
        if answer is not None or begin == 0 or size >= MOST:
            return answer
        size = min(MOST, size * 4)


def _start(file, end):
    """Where the way begins that is under way at `end`: behind the last ending before it. None if that is too far back."""
    def found(lines, whole):
        place = next((place + len(line) for place, line in reversed(lines) if _ending(line) is not None), None)
        return 0 if place is None and whole else place
    return _back(file, end, found)


def _transcripts(session):
    """The transcripts of a conversation, the one written to last first. One that went on in another folder has one in each."""
    return sorted((path for path in feeds.CLAUDE.glob("*/" + session + ".jsonl") if path.is_file()), key=lambda path: -path.stat().st_mtime)


def behind(key):
    """The steps behind a stored reply of Claude, by its key. None where there were none or they cannot be told."""
    named = re.fullmatch(f"c:({feeds.UUID}):([\\w-]{{1,200}})", key)

    def found(lines, whole):
        at = next((at for at, (_, line) in enumerate(lines) if named[2].encode() in line and _ending(line) == named[2]), None)
        if at is None:
            return None
        begin = next((before + 1 for before in range(at - 1, -1, -1) if _ending(lines[before][1]) is not None), 0 if whole else None)
        return None if begin is None else [line for _, line in lines[begin:at + 1]]
    for path in _transcripts(named[1]) if named else ():
        with path.open("rb") as file:
            lines = _back(file, path.stat().st_size, found)
        if lines:
            way = Way()
            for line in lines:
                way.take(_entry(line) or {})
            return way.told(ended=way.last)
    return None


class Follower:
    """One transcript, read on from where the last look ended."""

    def __init__(self, path):
        self.path, self.place, self.way = path, None, None
        self.entrypoint, self.inherited, self.folder = "", False, ""

    def follow(self, size):
        if self.place is not None and size == self.place:
            return
        with self.path.open("rb") as file:
            if self.place is None or size < self.place:
                start = _start(file, size)
                # Where the way began too far back, the next one is the first that can be told.
                self.place, self.way = (size, None) if start is None else (start, Way())
            file.seek(self.place)
            while (line := file.readline()).endswith(b"\n"):
                self.place += len(line)
                self._take(line)

    def _take(self, line):
        if _ending(line) is not None:
            self.way = Way()
            return
        entry = _entry(line)
        if entry is None:
            return
        self.entrypoint = entry.get("entrypoint") or self.entrypoint
        self.inherited = entry.get("entrypointInherited") is True or self.inherited
        self.folder = Path(entry["cwd"]).name if isinstance(entry.get("cwd"), str) else self.folder
        if self.way:
            self.way.take(entry)


class Working:
    """The conversations in which Claude is at work. Each look reads only what was written since the one before."""

    def __init__(self, clock=time.time):
        self._clock, self._known, self._listed = clock, None, feeds.Claude()

    def look(self):
        """Who is at work now, the one that did something last first."""
        self._listed.look_up()
        followed, known, found = self._known or {}, {}, []
        for path, size in self._written_to():
            known[path] = follower = followed.get(path) or Follower(path)
            try:
                follower.follow(size)
            except OSError:
                continue
            told = self._told(follower)
            if told:
                found.append(told)
        self._known = known
        return sorted(found, key=lambda one: -one["at"])

    def _written_to(self):
        """The transcripts written to of late, and how long each is. Of a conversation that went on in another folder only the later one."""
        # A question may have waited since before the panel was opened: the first look goes through all of the last day.
        first = self._known is None
        latest, waiting = {}, {path for path, known in (self._known or {}).items() if known.way and known.way.waits()}
        for path in feeds.CLAUDE.glob("*/*.jsonl"):
            if not re.fullmatch(feeds.UUID, path.stem):
                continue
            try:
                state = path.stat()
            except OSError:
                continue
            patience = DAY if first or waiting and path in waiting else LONG
            if self._clock() - state.st_mtime <= patience and (path.stem not in latest or latest[path.stem][0] < state.st_mtime):
                latest[path.stem] = state.st_mtime, path, state.st_size
        return [(path, size) for _, path, size in latest.values()]

    def _told(self, follower):
        session, way = follower.path.stem, follower.way
        if not way or not way.last:
            return None
        # Not when the file was written to: the app adds lines to it that tell of no step.
        quiet = self._clock() - way.last
        listed = session in self._listed.meta
        # Started by another conversation, or not listed by the desktop app yet: see feeds.Claude.
        patience = DAY if way.waits() else LONG if way.out else QUIET
        if quiet > patience or not listed and (follower.inherited or follower.entrypoint == "claude-desktop"):
            return None
        work = way.told()
        link, title = self._listed.meta.get(session, (session, ""))
        return work and {"id": "live:" + session, "app": "claude", "thread": link, "title": title or follower.folder, "at": way.last, "work": work}
