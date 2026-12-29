"""What a bot of Grok said on its way to a reply, and that it is at work until its first word.

The bots work on Grok's servers. In the chats that Grok Bot keeps here (`grok.py`) stands what the user said and what a bot said, and
which of it belongs to one turn. No step, no tool and no model is named there, and nothing says that a turn is over. So the way to
a reply is made of what the bot said before it in the same turn, each with its first sentence; and a bot is told to be at work only
from the user's word to its own first one. Of what the user said only the time is taken. Nothing is kept.
"""
import re
import time

import grok
from feeds import clean
from way import SHOWN, as_dict, first_words, stage_of, way_of

APP = "grok"
SAID = "send-message"
# What a bot puts into a chat: its words and cards, and in a few turns a message or an app. An event or a file of the user's is none of it.
ANSWERS = (SAID, "message", "mcp-app")
# In 186 turns the first word came after 127 seconds at the latest. A bot that is silent for longer has most likely failed.
PATIENCE = 180
# How many seconds the clock of Grok's servers may be ahead.
AHEAD = 60


def entries(path):
    """What stands in a chat, in its order."""
    said = as_dict(grok.value(path)).get("entries")
    if not isinstance(said, list):
        raise ValueError("Unknown Grok chat format")
    return [as_dict(one) for one in said]


def _at(entry):
    at = entry.get("timestampMs")
    return at / 1000 if type(at) in (int, float) and 0 < at < 1e14 else None


def _by_user(entry):
    return entry.get("role") == "user"


def _words(entry):
    """The first sentence of what a bot said. A card has none, and a link alone says nothing."""
    message = as_dict(entry.get("message"))
    words = first_words(message.get("content")) if entry.get("kind") == SAID and message.get("type") == "text" else ""
    return "" if words == "\u2026" else words


def _turn(paths, name):
    """A reply and what was said before it in the same turn, from the chat that holds it. None where none does."""
    for path in paths:
        said = entries(path)
        place = next((place for place, one in enumerate(said) if one.get("kind") == SAID and one.get("id") == name), None)
        if place is not None:
            reply = said[place]
            known = isinstance(reply.get("requestId"), str) and _at(reply) is not None
            return reply, [one for one in said[:place] if known and one.get("requestId") == reply["requestId"] and _at(one) is not None]
    return None


def behind(key):
    """What a bot said on the way to a stored reply, by its key. None where that was all it said, or its chat is not kept here."""
    named = re.fullmatch(f"x:({grok.BOT_ID}):(.+)", key)
    account = grok.signed_in() if named else None
    found = _turn(grok.chats(account).get(named[1], ()), named[2]) if account else None
    if not found:
        return None
    reply, turn = found
    words = [(text, _at(one)) for one in turn if (text := _words(one))]
    if not words:
        return None
    ended = _at(reply)
    until = [*(at for _, at in words[1:]), ended]
    stages = [stage_of("past", text, 0, max(0, end - at), []) for (text, at), end in zip(words, until)]
    return way_of(stages[-SHOWN:], min(_at(one) for one in turn), ended)


def _waits_since(said):
    """When the user said what no answer came after, or None. Of two messages Grok answers the last, and now and then under another turn:
    so whatever a bot says ends it."""
    place = next((place for place in reversed(range(len(said))) if _by_user(said[place])), None)
    if place is None or any(one.get("kind") in ANSWERS for one in said[place + 1:]):
        return None
    return _at(said[place])


class Working:
    """The bots that were asked something and have not said a word yet. A chat in which nothing was written since the last look is not read."""

    def __init__(self, clock=time.time):
        self._clock, self._account, self._bots, self._chats = clock, None, [], {}

    def _asked(self, path, now):
        """The state a chat was last read in, and since when its bot has owed a word, or None."""
        known = self._chats.get(path, (None, None))
        try:
            state = path.stat()
            mark = state.st_mtime_ns, state.st_size
            if known[0] == mark:
                return known
            since = _waits_since(entries(path))
        except (OSError, ValueError, KeyError, TypeError):
            # Caught while it is written, or not to be read just then. What was known stands, and the next look tries again.
            return known
        # The clock of Grok's servers may be a little ahead. A time that lies far off is none.
        return mark, min(since, now) if since is not None and since <= now + AHEAD else None

    def look(self):
        """Who is at work now, the one that was asked last first."""
        now, known, found = self._clock(), {}, []
        try:
            account = grok.signed_in()
            if account != self._account:
                # The same bot can be in two accounts. Nothing that was known of one is told of the other.
                self._account, self._bots, self._chats = account, [], {}
            self._bots = grok.bots_of(account) if account else []
        except ValueError:
            # Grok Bot writes its list anew with every message. Those known before stand until it can be read.
            pass
        chats = grok.chats(self._account) if self._account else {}
        for bot in self._bots:
            if bot["id"] not in chats or grok.out_of_sight(bot):
                continue
            path = chats[bot["id"]][0]
            known[path] = _, at = self._asked(path, now)
            if at is not None and now - at < PATIENCE:
                here = {**stage_of("here", "", 0, 0, []), "does": "work"}
                found.append({"id": f"live:{bot['id']}", "app": APP, "thread": bot["id"], "title": clean(bot.get("name"), 96), "at": at, "work": way_of([here], at)})
        self._chats = known
        return sorted(found, key=lambda one: -one["at"])
