"""Replies from Muse, Meta's agent, as its desktop app keeps them. Read-only.

Muse works on Meta's servers. So that its window is not empty when it opens, the desktop app writes the last 40 messages
of the main chat into a file, again after every finished reply and with every step in its browser. That file is all there
is on this computer: side chats are not in it, and it catches up only while the app is open. It is a cache Meta does not
document, so nothing in it is taken on trust.
"""
from datetime import datetime
import json
import re
import time

from feeds import NAMES, Note, clean
import system

CACHE = system.muse_cache()
# In that folder: the main chat, what the user's own Muse is called, and its picture.
TALK = "chat-main-transcript.json"
LOOK = "avatar-manifest.json"
PICTURE = "avatar-image.json"
APP = NAMES.index("Muse")
# The one conversation there is.
MAIN = "main"
MESSAGE_ID = re.compile(r"[A-Za-z0-9_:.\-]{1,128}")
# What Muse calls its own part in the chat.
REPLY = "assistant"


def kept(name):
    """What the app keeps in a file of its cache."""
    if CACHE is None:
        raise FileNotFoundError("Muse is not read on this system")
    return json.loads((CACHE / name).read_bytes())


def moment(value):
    """A moment as Muse writes it, in seconds, or None. One without its time zone could be hours off."""
    try:
        at = datetime.fromisoformat(value)
        return at.timestamp() if at.tzinfo else None
    except (TypeError, ValueError, OverflowError):
        return None


def called(known=NAMES[APP]):
    """What the user calls their Muse. While that cannot be read it is the name `known` before."""
    try:
        given = kept(LOOK)["payload"]["name"]
        return (clean(given, 96) if isinstance(given, str) else "") or NAMES[APP]
    except (OSError, ValueError, KeyError, TypeError):
        return known


def _message(raw):
    """Whether this is a message as Muse keeps one."""
    return (isinstance(raw, dict) and isinstance(raw.get("role"), str) and isinstance(raw.get("content"), str)
            and isinstance(raw.get("id"), str) and MESSAGE_ID.fullmatch(raw["id"]) and moment(raw.get("createdAt")) is not None)


def messages():
    """The messages of the main chat, in its order. One that is damaged is left out.

    Where not one reply can be made out among several entries that are some, the format has changed. That is an error, or
    Muse would fall silent without a word.
    """
    talk = kept(TALK)
    order, held = (talk.get("messageIds"), talk.get("messagesById")) if isinstance(talk, dict) else (None, None)
    if not isinstance(order, list) or not isinstance(held, dict):
        raise ValueError("Unknown Muse chat format")
    given = [held.get(name) for name in order if isinstance(name, str)]
    found = [raw for raw in given if _message(raw)]
    said = any(isinstance(raw, dict) and raw.get("role") == REPLY for raw in given)
    if order and not found or said and not any(message["role"] == REPLY for message in found):
        raise ValueError("Unknown Muse message format")
    return found


def ended(message):
    """When a reply was finished, or None as long as Muse has not noted it. `createdAt` is when it was begun."""
    noted = message.get("analytics")
    at = noted.get("serverCompletedAtMs") if isinstance(noted, dict) else None
    # Later than any clock says it can be is no time.
    return max(at / 1000, moment(message["createdAt"])) if type(at) in (int, float) and 0 < at < 1e14 else None


def _note(message, title):
    """The note of a finished reply, or None. Cards without words, and a reply that is still being written, say nothing yet."""
    body = clean(message["content"])
    if message["role"] != REPLY or not body or message.get("isTextStreaming") is True:
        return None
    return Note(APP, "m:" + message["id"], MAIN, title, body, ended(message) or moment(message["createdAt"]))


class Muse:
    def __init__(self):
        self.title = NAMES[APP]
        # The replies in the file at the last look, each with the start of the scans that deliver it although it is older;
        # every message that was in it then; and the time of the newest reply so far.
        self.seen, self.held, self.newest = {}, set(), None

    def _new(self, note, after, common):
        """Whether a reply that was not among those of the last look has been said since.

        Its time does not tell: what was said while the app was closed reaches this computer long after, and a long reply can
        end after a later one. So it is new where it stands `after` a message that was there then. Where the file has
        nothing in `common` with what was there, it is new if it is later. At the first look every reply is.
        """
        return after or not common and (self.newest is None or note.at > self.newest)

    def scan(self, since):
        talk, self.title = messages(), called(self.title)
        held = {message["id"] for message in talk}
        common = bool(held & self.held)
        seen, fresh, newest, after = {}, [], self.newest, False
        for message in talk:
            after = after or message["id"] in self.held
            note = _note(message, self.title)
            if not note:
                continue
            late = self.seen[note.key] if note.key in self.seen else since if self._new(note, after, common) else None
            seen[note.key] = late
            newest = note.at if newest is None else max(newest, note.at)
            # The start moves on once the panel has saved a reply, so a failed save is repeated.
            if note.at >= since or late == since:
                fresh.append(note)
        self.seen, self.held, self.newest = seen, held, newest
        yield from fresh
    # The store is handed all the file holds, also after a start, and leaves out what was said before Muse was connected.
    scan.whole = True


def _sent(message):
    """When the user sent a message, or None where nothing says that a person did. The device's clock may be ahead."""
    sent = moment(message.get("clientSentAt")) if message["role"] == "user" else None
    return None if sent is None else min(sent, moment(message["createdAt"]))


def viewed(groups):
    """Keys of the replies after whose end the user wrote in the chat. The app does not note here what was only looked at.

    What the user adds while a reply is still being written says nothing of it. So one whose end is not noted yet stays unread.
    """
    talk = messages()
    last = max((at for at in map(_sent, talk) if at is not None and at <= time.time() + 1), default=None)
    if last is None:
        return
    ends = {"m:" + message["id"]: ended(message) for message in talk}
    for key, at in groups.get(MAIN, ()):
        # A reply that has left the file is older than all in it. There the time it was stored with counts.
        end = ends.get(key, at)
        if end is not None and end < last:
            yield key
