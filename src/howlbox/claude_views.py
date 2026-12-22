"""Until when the user has seen a conversation of Claude, beyond what Claude's desktop app says of it.

The app writes down when the user turned to a conversation. It writes nothing when they stay in one, and nothing when
they come back to Claude from another app with a conversation still open: a reply that came meanwhile would stay
unread although it was read. Two more signs say that a conversation was seen:

* The user wrote in it. What it had said by then stood above their own line.
* They put the pointer into its text box: with Claude in front they moved it into the text box at the foot of its window
  or did something else while it lay there, and this was the conversation they had turned to last. That it was open is
  not enough.

Which part of Claude's window the text box belongs to is not known. Somebody who leaves a conversation for the app's chat
and goes to the text box there is in that of the conversation, as far as this can tell. Nor is it known whether the
pointer was moved there or Claude was called up by a key where it lay: both count.

Only times, names and where a conversation was begun are taken from the records, and from a line of a transcript only
who wrote it and when.
"""
from collections import deque
from dataclasses import dataclass
import json
import re
import time

from feeds import CLAUDE, DESKTOP, UUID, stamp

# Claude writes down where the user turned some seconds later, and up to 31 were measured while a conversation was at
# work. So whose text box it was at a moment is judged only this many seconds after it: too early, a reply could be taken
# for read in a conversation that the user had just left.
SETTLE = 60
# Looks further apart than this many seconds do not belong together: the computer slept, or its clock was put right.
GAP = 10
# The pointer has to have been in the text box for this many seconds before it counts. On its way to somewhere else it may
# cross it, and called up for one conversation, Claude shows for a blink the one that was open before.
GLANCE = 2
# After this many seconds a conversation is looked for again under every folder: with a worktree it moves to another one.
AGAIN = 60
# How much of a transcript's end is looked through for what the user wrote last: as much as the reader of replies takes.
TAIL = 524288
# Versions of Claude Code before 2.1.334 do not say when a line was sent, and the queue has to tell. What it lets out within
# this many seconds is taken not to have waited there: of 2322 lines that had no reply to wait for, 96 in 100 were out by
# then, and the shortest wait for one was over two seconds.
AT_ONCE = 1
# How many lines of a transcript are looked through for who began it.
HEAD = 200
HUMAN = "human"
# Lines under the user's name that are not theirs. Newer versions say so. Versions 2.1.2xx do not, and there the beginning
# tells: it is what another conversation sent, or what a scheduled task begins with.
OTHERS = "others"
OF_OTHERS = ("<cross-session-message", "<scheduled-task")
# What the app writes into the record of a conversation that was not begun on the page for a new one: it was begun on
# another device, out of another conversation, or as a copy of one.
CAME_FROM = ("firstMessageFromElsewhere", "spawnedFrom", "forkedFromSessionId")


@dataclass(frozen=True)
class Talk:
    """What is needed of a conversation's record in the desktop app."""
    target: str
    # The name of its transcript.
    session: str
    title: str | None
    archived: bool
    # Whether it came from elsewhere, and not from the page for a new conversation.
    came: bool
    # When it was begun, and when the user turned to it last: 0 where the record does not say.
    began: float
    turned: float


@dataclass(frozen=True, order=True)
class Turn:
    """That a conversation may have come in front of the user: they turned to it, or it was begun."""
    when: float
    begun: bool
    target: str
    session: str
    came: bool


def _seconds(value):
    """A time the app wrote in thousandths of a second, or 0 for anything else."""
    return value / 1000 if type(value) is int and value > 0 else 0


def _talk(target, record):
    """The conversation a record tells of, or None when it is not the one its file is named after."""
    if not isinstance(record, dict) or record.get("sessionId") != target:
        return None
    session = record.get("cliSessionId")
    return Talk(target, session if isinstance(session, str) else "", record.get("title"), bool(record.get("isArchived")),
                any(record.get(name) for name in CAME_FROM), _seconds(record.get("createdAt")), _seconds(record.get("lastFocusedAt")))


def _of_others(said):
    """Whether a line under the user's name is not theirs, as far as it says so itself or its beginning tells."""
    if said.get("turnOrigin") not in (None, HUMAN):
        return True
    content = said["prompt"] if "prompt" in said else (said.get("message") or {}).get("content")
    if isinstance(content, list):
        content = next((part["text"] for part in content if part.get("type") == "text"), None)
    return isinstance(content, str) and content.lstrip().startswith(OF_OTHERS)


def _writer(entry):
    """Who wrote a line on the user's side of a transcript, or None where it does not say.

    Results, notices and the words of other agents are written down on that side too, under other names. What the
    user writes while Claude is at work is kept as an attachment.
    """
    if not isinstance(entry, dict) or entry.get("isSidechain") or entry.get("isMeta"):
        return None
    said = entry.get("attachment") if entry.get("type") == "attachment" else entry
    if not isinstance(said, dict) or said.get("type") not in ("user", "queued_command"):
        return None
    origin = said.get("origin")
    who = origin.get("kind") if isinstance(origin, dict) else None
    return OTHERS if who == HUMAN and _of_others(said) else who


def _first_writer(path, began):
    """Who wrote the first line on the user's side of a transcript, or None where that is not there or does not say.

    Nor is it known where the line is older than the conversation: that one is a copy, and the line came with it.
    """
    try:
        with path.open("rb") as file:
            for _, line in zip(range(HEAD), file):
                if b'"user"' not in line:
                    continue
                entry = json.loads(line)
                if entry.get("type") == "user" and not entry.get("isMeta") and not entry.get("isSidechain"):
                    return _writer(entry) if stamp(entry["timestamp"]) >= began - 1 else None
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        pass
    return None


class Transcript:
    """A conversation's transcript, read on from where the last look ended, for when the user wrote in it last."""

    def __init__(self, path):
        self._path, self._place = path, None
        # What is typed goes through a queue, and waits there while Claude is at work. When those were put there that are
        # still in it, and those that were let out and are not written down yet.
        self._waiting, self._let_out = [], []
        # The lines that were taken in. Claude Code may copy them to the end later, with their time and without the queue.
        self._taken = set()
        self._last = 0

    def wrote(self, now):
        """When the user last wrote in it themselves, or 0 where its end does not say."""
        try:
            size = self._path.stat().st_size
            if self._place is None or self._place > size:
                self._place, self._waiting, self._let_out = max(0, size - TAIL), [], []
            if self._place < size:
                self._read(now)
        except OSError:
            pass  # Gone. What it said before still holds.
        if self._last > now + 1:
            self._last = 0  # The clock was put back since. Kept, that time would call every reply read that comes until then.
        return self._last

    def _read(self, now):
        with self._path.open("rb") as file:
            file.seek(self._place)
            for line in file:
                if not line.endswith(b"\n"):
                    break  # Still being written.
                self._place += len(line)
                if b'"queue-operation"' not in line and b'"origin"' not in line:
                    continue
                try:
                    entry = json.loads(line)
                    self._take(entry, stamp(entry["timestamp"]), now)
                except (ValueError, AttributeError, KeyError, TypeError):
                    continue

    def _queue(self, what, at):
        """Follow what is put into the queue and what leaves it.

        Which one is let out is not said. It is taken to be the one that was put in first, and one in doubt to be older than
        it may be: taken for later than it was, a line would call a reply read that came after it.
        """
        if what == "enqueue":
            self._waiting = [*self._waiting, at]
        elif what == "dequeue":
            if self._waiting and at - self._waiting[-1] < AT_ONCE:
                # It did not have to wait, so nothing else is taken to. Much leaves the queue without a word of it here.
                self._waiting, self._let_out = self._waiting[-1:], []
            # One that is not known came with the one before it, or lies before the part that is looked through.
            first, *self._waiting = self._waiting or self._let_out[-1:] or [0]
            self._let_out = [*self._let_out, first]
        elif what in ("remove", "popAll", "popOne"):
            # Claude took one up at once, or the user took it back. The earliest is taken to wait still.
            self._waiting = self._waiting[:-1]

    def _take(self, entry, at, now):
        if entry.get("type") == "queue-operation":
            self._queue(entry.get("operation"), at)
            return
        name = entry.get("uuid")
        if name in self._taken:
            return
        if name:
            self._taken.add(name)
        # A line that had to wait for the reply is written down after it, with the time of that. It was sent before.
        sent = at
        if entry.get("origin") and self._let_out:
            sent, *self._let_out = self._let_out
        at = min(at, _seconds(entry.get("sentAtMs")) or sent)
        # A line from the future was written while the computer's clock was ahead.
        if _writer(entry) == HUMAN and at <= now + 1:
            self._last = max(self._last, at)


class Views:
    """What is known, from one look at the records to the next, of what the user has seen."""

    def __init__(self, clock=time.time):
        self._clock = clock
        # Each record as it was last read, with its file's time stamp: it is read again only once that has changed.
        self._records = {}
        # The transcripts of each conversation, and when they were looked for.
        self._transcripts = {}
        self._beginners = {}
        # Moments at which the pointer had been in Claude's text box for long enough, each with when the user had done
        # something last, as long as it is not judged in which conversation that was.
        self._moments = deque()
        self._turns = set()
        # When the last look was, and since when the pointer has been in the text box at every look, or None where it is not.
        self._looked, self._since = 0, None
        # What the user did up to here says nothing new: it was before the pointer was in the box, or has been counted.
        self._told = 0

    def talk(self, target):
        """What the desktop app's record says of a conversation, or None for one it does not list, like the terminal's."""
        found = (self._read(path) for path in DESKTOP.glob("*/*/" + target + ".json"))
        return max((talk for talk in found if talk), key=lambda talk: talk.turned, default=None)

    def _read(self, path):
        try:
            changed = path.stat().st_mtime_ns
            if path not in self._records or self._records[path][0] != changed:
                self._records[path] = changed, _talk(path.stem, json.loads(path.read_bytes()))
        except (OSError, ValueError):
            return None  # Gone, or only half written: the next look reads it.
        return self._records[path][1]

    def wrote(self, session):
        """When the user last wrote in a conversation themselves, or 0 where the end of its transcript does not say."""
        if not re.fullmatch(UUID, session):
            return 0
        now = self._clock()
        asked, known = self._transcripts.get(session, (0, {}))
        if not known or not 0 <= now - asked < AGAIN:
            known = {path: known.get(path) or Transcript(path) for path in CLAUDE.glob("*/" + session + ".jsonl")}
            self._transcripts[session] = now, known
        return max((transcript.wrote(now) for transcript in known.values()), default=0)

    def in_box(self, used):
        """Until when the user has been in the text box of each conversation, by its name, as far as that is certain by now.

        `used` is when somebody last used the computer, where Claude is in front at this moment and the pointer in its
        text box, or else None. To be asked at every look.
        """
        now, before = self._clock(), self._looked
        if not 0 <= now - before <= GAP:
            # A turn made just before may never have been written down, and is not known to be missing. Nor is it known
            # since when the pointer has been where it is.
            self._moments.clear()
            self._since, before = None, now
        self._looked = now
        if used is None:
            self._since = None
        elif self._since is None:
            # At the last look it was not there yet. Only what the user has done since then can have put it there: Claude
            # may as well have come up under a pointer that was left lying.
            self._since, self._told = now, before
        elif self._told < used and self._since + GLANCE <= now:
            self._moments.append((max(used, self._since + GLANCE), used))
            self._told = used
        until = {}
        if self._moments:
            for path in DESKTOP.glob("*/*/local_*.json"):
                if talk := self._read(path):
                    self._turns |= {Turn(talk.began, True, talk.target, talk.session, talk.came),
                                    Turn(talk.turned, False, talk.target, talk.session, talk.came)}
            while self._moments and self._moments[0][0] <= now - SETTLE:
                moment, done = self._moments.popleft()
                # Only what was said before the user did something last is certain to have been there for them to see.
                if target := self._at(moment):
                    until[target] = done
        self._forget()
        return until

    def _at(self, moment):
        """The conversation that was open at a moment, or None where that is not certain."""
        for turn in sorted(self._turns, reverse=True):
            # Before a conversation is begun its page is open for a while. No record says since when: perhaps by then already.
            if not 0 < turn.when <= moment + (SETTLE if turn.begun else 0):
                continue
            by = self._beginner(turn) if turn.begun else HUMAN
            if by == HUMAN:
                return turn.target
            if by is None:
                return None
            # The app began it by itself, behind whatever was open.
        return None

    def _beginner(self, turn):
        """Who began a conversation, or None where that is not known: it may not be written down yet."""
        session = turn.session
        if session not in self._beginners and re.fullmatch(UUID, session):
            path = next(CLAUDE.glob("*/" + session + ".jsonl"), None)
            by = _first_writer(path, turn.when) if path else None
            if by:
                # Whether somebody who began it elsewhere has it in front of them here is not known either.
                self._beginners[session] = None if turn.came and by == HUMAN else by
        return self._beginners.get(session)

    def _forget(self):
        """Let go of the turns that no moment still to be judged can need: all before the last one the user made by then."""
        first = self._moments[0][0] if self._moments else float("inf")
        last = max((turn.when for turn in self._turns if not turn.begun and turn.when <= first), default=0)
        self._turns = {turn for turn in self._turns if turn.when >= last}
