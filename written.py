"""When the user last wrote in a Claude conversation, according to its transcript.

What it had said by then, they have seen. Never write to client data.
"""
import json
import re
import time

from feeds import CLAUDE, UUID, stamp

# How much of a transcript's end is searched at first. The reader of replies takes as much.
TAIL = 524288
# After this many seconds, a transcript is looked for again. With a worktree it moves to another folder.
AGAIN = 60


def writer(entry):
    """Who wrote a line on the user's side, or None if the transcript doesn't say.

    Notices and other agents' messages are on that side too, under other names. A line the user writes
    while Claude is at work is kept as an attachment if Claude takes it up before it has finished.
    """
    if not isinstance(entry, dict) or entry.get("isSidechain") or entry.get("isMeta"):
        return None
    said = entry.get("attachment") if entry.get("type") == "attachment" else entry
    if not isinstance(said, dict) or said.get("type") not in ("user", "queued_command"):
        return None
    origin = said.get("origin")
    return origin.get("kind") if isinstance(origin, dict) else None


class Transcript:
    """One transcript, read on from where the last look ended."""

    def __init__(self, path):
        self.path, self.place = path, None
        # What is typed while Claude is at work waits in a queue. When something was put into it last,
        # and whether something was let out since the last line on the user's side.
        self.queued, self.let_out = 0, False
        self.last = 0

    def wrote(self, now):
        try:
            size = self.path.stat().st_size
            if self.place is None or self.place > size:
                self.place, self.queued, self.let_out = max(0, size-TAIL), 0, False
            if self.place < size:
                self.read(now)
        except OSError:
            pass  # Gone. What it said before still holds.
        if self.last > now+1:
            self.last = 0  # The clock was set back. Kept, that time would acknowledge replies yet to come.
        return self.last

    def read(self, now):
        with self.path.open("rb") as file:
            file.seek(self.place)
            for line in file:
                if not line.endswith(b"\n"):
                    break  # Still being written.
                self.place += len(line)
                if b'"queue-operation"' not in line and b'"origin"' not in line:
                    continue
                try:
                    entry = json.loads(line)
                    self.take(entry, stamp(entry["timestamp"]), now)
                except (ValueError, KeyError, TypeError):
                    continue

    def take(self, entry, at, now):
        if entry.get("type") == "queue-operation":
            if entry.get("operation") == "enqueue":
                self.queued = at
            elif entry.get("operation") == "dequeue":
                self.let_out = True
            return
        if entry.get("type") == "user" and entry.get("origin"):
            # A line that waited for the reply is recorded after it, with that time. It was typed before.
            if self.let_out:
                at = min(at, self.queued)
            self.let_out = False
        if writer(entry) == "human" and at <= now+1:
            self.last = max(self.last, at)


class Written:
    """When the user last wrote in each conversation."""

    def __init__(self):
        self.transcripts = {}

    def last(self, session):
        """A time in seconds, or 0 if the end of the transcript doesn't say."""
        if not isinstance(session, str) or not re.fullmatch(UUID, session):
            return 0
        now = time.time()
        asked, known = self.transcripts.get(session, (None, {}))
        if asked is None or not 0 <= now-asked < AGAIN:
            known = {path: known.get(path) or Transcript(path) for path in CLAUDE.glob("*/"+session+".jsonl")}
            self.transcripts[session] = now, known
        return max((transcript.wrote(now) for transcript in known.values()), default=0)
