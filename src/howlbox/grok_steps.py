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
CHAT = "transcript.replicas."
SAID = "send-message"
# In 186 turns the first word came after 127 seconds at the latest. A bot that is silent for longer has most likely failed.
PATIENCE = 180
# How many seconds the clock of Grok's servers may be ahead.
AHEAD = 60


def entries(path):
    """What was said in a chat, in its order: the entries that belong to a turn and have a time."""
    said = as_dict(grok.value(path)).get("entries")
    if not isinstance(said, list):
        raise ValueError("Unknown Grok chat format")
    return [one for one in map(as_dict, said) if isinstance(one.get("requestId"), str) and _at(one) is not None and (_by_bot(one) or one.get("role") == "user")]


def _at(entry):
    at = entry.get("timestampMs")
    return at / 1000 if type(at) in (int, float) and 0 < at < 1e14 else None


def _by_bot(entry):
    return entry.get("kind") == SAID


def _chat(account, bot):
    """The file of a bot's chat, or None where none is kept."""
    return next(iter(reversed(grok.saved(account, CHAT + bot))), None)


def behind(key):
    """What a bot said on the way to a stored reply, by its key. None where that was all it said, or its chat is not kept here."""
    named = re.fullmatch(f"x:({grok.BOT_ID}):(.+)", key)
    account = grok.signed_in() if named else None
    path = _chat(account, named[1]) if account else None
    if path is None:
        return None
    said = entries(path)
    place = next((place for place, one in enumerate(said) if _by_bot(one) and one.get("id") == named[2]), None)
    if place is None:
        return None
    reply = said[place]
    turn = [one for one in said[:place] if one["requestId"] == reply["requestId"]]
    words = [(first_words(as_dict(one.get("message")).get("content")), _at(one)) for one in turn if _by_bot(one)]
    words = [(text, at) for text, at in words if text]
    if not words:
        return None
    ended = _at(reply)
    until = [*(at for _, at in words[1:]), ended]
    stages = [stage_of("past", text, 0, max(0, end - at), []) for (text, at), end in zip(words, until)]
    return way_of(stages[-SHOWN:], min(_at(one) for one in turn), ended)


class Working:
    """The bots that were asked something and have not said a word yet. A chat in which nothing was written since the last look is not read."""

    def __init__(self, clock=time.time):
        self._clock, self._chats = clock, {}

    def _asked(self, bot, path):
        """When the user said what a bot has not answered yet, or None."""
        state = path.stat()
        mark, known = (path, state.st_mtime_ns, state.st_size), self._chats.get(bot, (None, None))
        if known[0] == mark:
            return known
        try:
            last = next(reversed(entries(path)), None)
        except (ValueError, KeyError, TypeError):
            # Caught while it is written. What was known stands, and the next look reads it.
            return known
        return mark, _at(last) if last and not _by_bot(last) else None

    def look(self):
        """Who is at work now, the one that was asked last first."""
        account, now, known, found = grok.signed_in(), self._clock(), {}, []
        for bot in grok.bots() if account else ():
            path = None if grok.out_of_sight(bot) else _chat(account, bot["id"])
            if path is None:
                continue
            known[bot["id"]] = mark, asked = self._asked(bot["id"], path)
            if asked is not None and now - PATIENCE < asked <= now + AHEAD:
                at = min(asked, now)
                here = {**stage_of("here", "", 0, 0, []), "does": "work"}
                found.append({"id": f"live:{bot['id']}", "app": APP, "thread": bot["id"], "title": clean(bot.get("name"), 96), "at": at, "work": way_of([here], at)})
        self._chats = known
        return sorted(found, key=lambda one: -one["at"])
