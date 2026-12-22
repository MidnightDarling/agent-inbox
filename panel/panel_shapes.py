"""Records in the shapes the page draws: a reply, a Grok bot's look, an app's usage."""
from desktop_feeds import hermes_profile
import usage
from panel_photos import BOT_FACE, photo_name
from panel_prefs import IDS
from questions import PREFIX as QUESTION

GROK = IDS.index("grok")
HERMES = IDS.index("hermes")


def hermes_agent(note):
    """The agent of Hermes that said a reply, by its profile's name, or None for the default agent.

    Its face is handed over beside the replies, once for every reply of that agent, under the same name.
    """
    profile = hermes_profile(note.target or "") if note.app == HERMES else None
    return {"name": profile, "face": profile} if profile else None


def bot_looks(rows):
    """Each of Grok's bots by id, with the look it was given, under the names the page uses.

    Grok's record calls the look `avatarShape` and `avatarColor`. A look that is not text is left out, and the page
    then gives the bot the look that follows from its id. A bot that was given a photo has it handed over beside the
    replies, once for every reply of that bot, under the name in `face`.
    """
    looks = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            continue
        look = {name: row.get(key) for name, key in (("shape", "avatarShape"), ("color", "avatarColor")) if isinstance(row.get(key), str)}
        photo = photo_name(row)
        looks[row["id"]] = {"id": row["id"], **look, **({"face": BOT_FACE + photo} if photo else {})}
    return looks


def reply(note, bots=None):
    """A stored reply in the shape the page draws. A reply from one of Grok's bots carries that bot, for its head.

    `thread` names the conversation the reply belongs to, so the page can keep a conversation's replies together.
    """
    bot = (bots or {}).get(note.target, {"id": note.target}) if note.app == GROK else None
    return {"id": note.key, "app": IDS[note.app], "thread": note.target or None,
            "title": note.title, "body": note.body, "full": note.body, "steps": [],
            "at": note.at, "unread": bool(note.unread), "agent": hermes_agent(note), "bot": bot,
            # A question is not a finished reply: the agent is waiting for the user to choose.
            "question": note.key.startswith(QUESTION)}


def usage_entry(windows, on_request=False, askable=False, days=(), ledger=None):
    """An app's usage in the shape the page draws, or None when there is nothing to show and nobody to ask.

    `windows` are its allowances and `days` its tokens of the last days. `ledger` tells who took those, and with which
    model, for an app that records it on this computer; that is shown where no allowance is known, too. An app that has
    neither, and whose vendor could be asked, has the switch for asking and nothing else.
    """
    if not windows and not ledger:
        return {"windows": [], "askable": True} if askable else None
    entry = {"windows": [{"kind": window.kind, "used": window.used,
                          "span": window.span if window.span is not None else usage.SPANS.get(window.kind),
                          "resetsAt": window.resets_at, "group": window.group} for window in windows],
             # The tokens of each of the last seven days, today last, where the app keeps a record of them.
             "days": list(days) or None, "onRequest": bool(on_request), "updatedAt": max((window.seen_at for window in windows), default=None),
             **({"ledger": {name: value for name, value in ledger.items() if name != "days"}} if ledger else {})}
    return {**entry, "askable": True} if askable else entry
