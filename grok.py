"""Messages from the bots in Grok Bot desktop. Read-only.

The bots run on Grok's servers. The desktop app saves its bot list about a quarter
of a second after any change, with each bot's latest message and last view time.
"""
import base64
import json
import re
import time

from feeds import Note, clean
import system

RECORDS = system.client_data() / "Grok Bot/sand-client-persistence"
ROSTER = re.compile(r"sand\.client\.slice\.account\..+\.roster\.last-roster")
BOT_ID = r"[A-Za-z0-9_-]{1,128}"
# A turn's own prompt and its attachments end in "u". Offers to buy more usage aren't replies.
NOT_A_REPLY = re.compile(r"t[0-9a-z]+u(a\d+)?|usage-offer:.*")
DAY = 86400
REPEAT = 30


def _record_name(path):
    """Each record is named after its contents, in lowercase base32 without padding."""
    stem = path.stem.upper()
    try:
        return base64.b32decode(stem + "=" * (-len(stem) % 8)).decode("utf8")
    except ValueError:
        return ""


def rosters():
    """The saved bot list of every account used on this computer."""
    return [path for path in RECORDS.glob("*.blob") if ROSTER.fullmatch(_record_name(path))]


def bots():
    """Every bot in the saved lists."""
    paths = rosters()
    if not paths:
        raise FileNotFoundError("No Grok bot list")
    for path in paths:
        rows = json.loads(path.read_bytes())["value"]["rows"]
        valid = [row for row in rows if isinstance(row, dict) and "lastMessageId" in row
                 and isinstance(row.get("id"), str) and re.fullmatch(BOT_ID, row["id"])]
        if rows and not valid:
            raise ValueError("Unknown Grok bot list format")
        yield from valid


def _time(value):
    """Milliseconds to seconds, or None for a bot without that time."""
    return value / 1000 if type(value) in (int, float) and value > 0 else None


def _note(bot):
    message, at = bot["lastMessageId"], _time(bot.get("lastActivityAt"))
    if not isinstance(message, str) or not message or at is None or NOT_A_REPLY.fullmatch(message):
        return None
    preview = (bot.get("lastEntry") or {}).get("text")
    return Note(6, f"x:{bot['id']}:{message}", bot["id"], clean(bot.get("name"), 96), clean(preview), at)


def _silenced(bot):
    return (bot.get("isHiddenFromSidebar") or bot.get("isRemovedFromSidebar")
            or not bot.get("notifyOnUpdatesEnabled", True))


class Grok:
    def __init__(self):
        self.seen = None  # When each message joined the list, or 0 if it was there first or silenced.

    def scan(self, since):
        now, first = time.time(), self.seen is None
        seen, fresh = dict(self.seen or {}), []
        for bot in bots():
            note, silenced = _note(bot), _silenced(bot)
            if not note:
                continue
            seen.setdefault(note.key, 0 if first or silenced else now)
            # A message can reach this computer long after it was written, so one that joins the
            # list counts whatever its time, for a few scans in case the panel couldn't save it.
            # The first scan can't tell what is new and allows unread messages an extra day.
            late = note.at >= since - DAY and bot.get("hasUnread") if first else now - seen[note.key] < REPEAT
            if not silenced and (note.at >= since or late):
                fresh.append(note)
        self.seen = seen
        yield from fresh


def viewed(groups):
    """Keys of the notes written before their bot was last viewed, on any device."""
    for bot in bots():
        at = _time(bot.get("lastViewedAt"))
        if at and at <= time.time() + 1:
            yield from (key for key, written in groups.get(bot["id"], ()) if written <= at)
