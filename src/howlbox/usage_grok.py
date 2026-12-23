"""Grok's weekly usage, as Grok Bot wrote it down on this computer.

Grok Bot asks its own server how much of the week is used: when it starts, when its account menu is opened, and when a
message is sent. It keeps the answer beside its list of bots, and that record is read here. Nothing goes online for
this, and no login is opened.

On The X Subscription the week is one allowance for Grok Bot, Grok Build and the Grok apps together. On an older plan
it is Grok Bot's own.
"""
import math
import time

import grok
from usage import SPANS, Window, _moment, _number, present

__all__ = ["Window", "grok_bot"]

RECORD = "weekly-usage.cache"
WEEK = "seven_day"


def _whole(used):
    """A figure in whole percents as Grok's own screens have it, so that both say the same: a begun percent does not count, but the first one does."""
    return float(min(max(math.floor(used), 1), 100)) if used > 0 else 0.0


def _week(kept):
    """The window in what Grok Bot keeps of its last look, or None where there was no weekly limit to tell of.

    A plan without Grok Bot has none, nor has a trial: what that allows does not come back every week. Whoever has a seat
    in a team has the team's week, also while a trial of their own is running. A limit that is passed is used up, and
    shown as that. The number of the record's format is not looked at: a newer one may only have more in it.
    """
    try:
        if kept["kind"] == "absent":
            return None
        reading = kept["reading"]
        usage = reading["usage"]
        used, seen, resets = _number(usage["percentUsed"]), _moment(reading["readAtMs"]), _moment(usage.get("nextResetMs"))
        trial = usage["isSandTrial"] and usage.get("isTeamSeat") is not True
        weekly = usage["hasNonZeroIncludedLimit"] and not trial
        known = kept["kind"] == "present"
    except (KeyError, TypeError) as error:
        raise ValueError("Unknown Grok usage format") from error
    if not known or used is None or used < 0 or seen is None:
        raise ValueError("Unknown Grok usage format")
    return Window(WEEK, _whole(used), seen / 1000, resets and resets / 1000, SPANS[WEEK]) if weekly else None


def grok_bot(now=None):
    """The week as Grok Bot last looked at it, as long as it describes the present. Nothing without Grok Bot, or signed out.

    Of several teams the one it looked at last counts. A record that is there and is not understood raises ValueError.
    """
    try:
        account = grok.signed_in()
        paths = [] if account is None else grok.saved(account, RECORD)
        window = _week(grok.value(paths[-1])) if paths else None
    except FileNotFoundError:
        return ()
    current = window and present(window, time.time() if now is None else now)
    return (current,) if current else ()
