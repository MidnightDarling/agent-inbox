"""Records in the shapes the page draws: a reply, a Grok bot's look, an app's usage."""
from dataclasses import replace

from desktop_feeds import hermes_profile
import usage
from panel_duet import beside
from panel_muse import OWN
from panel_photos import BOT_FACE, photo_name
from panel_prefs import IDS
from questions import PREFIX as QUESTION

GROK = IDS.index("grok")
HERMES = IDS.index("hermes")
MUSE = IDS.index("muse")
DUET = IDS.index("duet")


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


def reply(note, bots=None, portrait=None, channels=None, unanswered=()):
    """A stored reply in the shape the page draws. A reply from one of Grok's bots carries that bot, for its head, and
    one of Muse, where the user's own has a face (`portrait`), names that face. One of Duet carries its channel, by what
    the user gave each (`channels`). A question whose key is among `unanswered` still waits for the user, read or not.

    `thread` names the conversation the reply belongs to, so the page can keep a conversation's replies together.
    """
    bot = (bots or {}).get(note.target, {"id": note.target}) if note.app == GROK else None
    if note.app == MUSE and portrait:
        bot = {"id": IDS[MUSE], "face": OWN}
    return {"id": note.key, "app": IDS[note.app], "thread": note.target or None,
            "title": note.title, "body": note.body, "full": note.body,
            "at": note.at, "unread": bool(note.unread), "agent": hermes_agent(note), "bot": bot,
            # A question is not a finished reply: the agent is waiting for the user to choose.
            "question": note.key.startswith(QUESTION),
            **({"unanswered": True} if note.key in unanswered else {}),
            **(beside(note, channels or {}) if note.app == DUET else {})}


def _length(window):
    return window.span or usage.SPANS.get(window.kind) or float("inf")


def _limit(window):
    """What tells a limit from the others of its app. Not every length has a kind of its own."""
    return window.kind, _length(window), window.group


def _place(window):
    """Where a limit stands among an app's limits: the app's own first, the shorter one before the longer, then those of single models."""
    return window.group is not None, window.group or "", _length(window)


def fresher(here, told, now):
    """An app's limits, made out of the figures on this computer and those its vendor told: each as it was last observed.

    The vendor names every limit there is. So a figure from here counts only if it is newer than the answer, however new
    the others beside it are. Where its record knows no reset time it has the one the vendor told, and is over with it.
    """
    if not told:
        return here
    answered = max(window.seen_at for window in told)
    resets = {_limit(window): usage.believable(window).resets_at for window in told}
    newer = {}
    for window in here:
        limit = _limit(window)
        if window.seen_at <= answered:
            continue
        reset = resets.get(limit) if window.resets_at is None else None
        if reset is None or reset <= window.seen_at:
            newer[limit] = window
        elif reset > now:
            newer[limit] = replace(window, resets_at=reset)
    limits = [kept for window in told if _limit(window) not in newer and (kept := usage.present(window, now)) is not None]
    return tuple(sorted([*limits, *newer.values()], key=_place)) if newer else tuple(limits)


def _drawn(window, newest):
    """A limit in the shape the page draws. One that was observed before the `newest` on its card says when that was."""
    return {"kind": window.kind, "used": window.used, "span": window.span if window.span is not None else usage.SPANS.get(window.kind),
            "resetsAt": window.resets_at, "group": window.group, **({"updatedAt": window.seen_at} if window.seen_at < newest else {})}


def usage_entry(windows, on_request=False, askable=False, days=(), ledger=None, helpless=None):
    """An app's usage in the shape the page draws, or None when there is nothing to show and nobody to ask.

    `windows` are its allowances and `days` its tokens of the last days. `ledger` tells who took those, and with which
    model, for an app that records it on this computer; that is shown where no allowance is known, too. An app that has
    neither has the switch for asking its vendor and nothing else, or, once that is on (`on_request`), the word that an
    answer is awaited. `helpless` names why there will be none until the user does something about the tool that asks:
    sign in to it (`signedOut`), go on with that in the window that is open for it (`signingIn`), or bring it up to date (`tooOld`).
    """
    beside = {**({"askable": True} if askable else {}), **({helpless: True} if helpless else {})}
    if not windows and not ledger:
        beside = {**({"onRequest": True} if on_request else {}), **beside}
        return {"windows": [], **beside} if beside else None
    newest = max((window.seen_at for window in windows), default=None)
    entry = {"windows": [_drawn(window, newest) for window in windows],
             # The tokens of each of the last seven days, today last, where the app keeps a record of them.
             "days": list(days) or None, "onRequest": bool(on_request), "updatedAt": newest,
             **({"ledger": {name: value for name, value in ledger.items() if name != "days"}} if ledger else {})}
    return {**entry, **beside}
