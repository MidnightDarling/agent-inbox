"""Grok's usage: as Grok Bot wrote it down on this computer, and as xAI's own command-line tool tells it.

Grok Bot asks its own server how much of the week is used: when it starts, when its account menu is opened, and when a
message is sent. It keeps the answer beside its list of bots, and `grok_bot()` reads that record. Nothing goes online for
this, and no login is opened.

When the user has the command-line `grok`, signed in to it and allowed asking, `ask()` puts to it the question that its
own `/usage` screen is made from. It is given no prompt, so asking takes nothing from the allowance, and it goes online
with its own login, which is never read here.

On The X Subscription there is one allowance for Grok Bot, Grok Build and the Grok apps together, and both tell of that
one. On an older plan each has its own, and each is called by its name.
"""
from dataclasses import replace
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile
import time

import feeds
import grok
from usage import SKEW, SPANS, Window, _moment, _number, present
import vendor_tool

__all__ = ["Window", "ask", "find", "grok_bot", "parse"]

RECORD = "weekly-usage.cache"
WEEK = "seven_day"
BOT, BUILD = "Grok Bot", "Grok Build"
TOOL = "grok"
# What it says to `--version`. Another program of that name says something else, if only without the mark of its build.
NAMED = re.compile(r"grok (\d+)\.(\d+)\.(\d+)\S* \([0-9a-f]{7,}")
# The oldest versions that are asked: a public one, and one of the 2.x, which are a channel of their own and made out of the
# public ones. One from before may delete conversations as soon as it runs, and is only asked which it is: 1.0.13 deleted
# those older than 30 days. These two were tried with old conversations, and all were left.
OLDEST, OLDEST_2 = (1, 0, 116), (2, 0, 25)
# How long it may take to answer, in seconds. A 2.x first starts a service of its own in the background.
PATIENCE = 60
# Meanwhile it does not update itself, and does not clear away the copies of projects it made for conversations (worktrees).
QUIET = {"GROK_DISABLE_AUTOUPDATER": "1", "GROK_WORKTREE_AUTO_GC": "0"}
# How it calls the time an allowance is for, and the window that is: its kind and how long it lasts in seconds.
PERIODS = {"weekly": (WEEK, SPANS[WEEK]), "monthly": ("month", 31 * 86400)}
# The error by which a program is told, in the protocol a 1.x speaks, that a login is missing, and what it adds where there is
# one that is not xAI's, as of a company of one's own.
NOBODY, ANOTHER_LOGIN = -32000, "requires auth with grok.com"
# What a 2.x says in the place of figures where the login has no allowance of its own.
WITHOUT = {"managedByTeam", "apiKey", "modelEndpoint", "selfMetered", "noBillingData"}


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
        # Only a plan that is one for all of Grok has this name.
        group = None if usage.get("unifiedPlanName") else BOT
    except (KeyError, TypeError) as error:
        raise ValueError("Unknown Grok usage format") from error
    if not known or used is None or used < 0 or seen is None:
        raise ValueError("Unknown Grok usage format")
    return Window(WEEK, _whole(used), seen / 1000, resets and resets / 1000, SPANS[WEEK], group) if weekly else None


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


def find(path=None, home=None):
    """The command-line `grok` on this computer, or None: where xAI's installer puts it, or else where `vendor_tool.find` looks.

    That folder goes first, because another program goes by that name, too.
    """
    return vendor_tool.find(TOOL, path, home, first=((Path.home() if home is None else Path(home)) / ".grok" / "bin",))


def _version(path, options):
    """Which version the tool is. Another program of that name is not asked for anything else: it could take it for a prompt."""
    named = NAMED.match(vendor_tool.run([str(path), "--version"], PATIENCE, **options).stdout)
    if not named:
        raise OSError("this grok is not the one of xAI")
    return tuple(map(int, named.groups()))


def _request(talk, number, method, params):
    """What a 1.x answers to one request."""
    talk.say({"jsonrpc": "2.0", "id": number, "method": method, "params": params})
    # It may have questions of its own, which it counts by itself.
    message = talk.hear(lambda message: message.get("id") == number and "method" not in message)
    if "error" not in message:
        return message["result"]
    if message["error"].get("code") != NOBODY:
        raise OSError(f"grok refused {method}")
    if ANOTHER_LOGIN in str(message["error"].get("data")):
        # It has no plan at xAI. To sign in there as well could change who pays, so nobody is told to.
        return {"config": None}
    raise vendor_tool.SignedOut("nobody signed in to grok")


def _asked(path, options):
    """What a 1.x answers to the question about the plan."""
    with vendor_tool.talking([str(path), "agent", "--no-leader", "stdio"], PATIENCE, **options) as talk:
        _request(talk, 1, "initialize", {"protocolVersion": 1, "clientCapabilities": {}})
        return _request(talk, 2, "_x.ai/billing", {})


def _printed(path, options):
    """What a 2.x prints about it."""
    said = vendor_tool.run([str(path), "usage", "--json"], PATIENCE, **options)
    if said.returncode:
        # Why it could not, it says only in words, and names the command that helps.
        raise (vendor_tool.SignedOut if "grok login" in said.stderr else OSError)("grok could not tell the usage")
    return json.loads(said.stdout)


def _figures(answer):
    """The time an allowance is for, how much of it is used and when it ends, in the answer of either. None where there is none.

    There is none for a login without a plan, such as an API key, or where a team looks after it.
    """
    if "status" in answer:
        if answer["status"] in WITHOUT:
            return None
        if answer["status"] != "ok":
            raise ValueError("Unknown Grok usage format")
        return answer["period"], answer["usedPercent"], answer.get("resetsAt")
    config = answer["config"] or {}
    period, used = config.get("currentPeriod"), config.get("creditUsagePercent")
    if not period:
        return None
    if used is None and (config.get("used") or {}).get("val"):
        # An older form of the answer, which counts in money.
        raise ValueError("Unknown Grok usage format")
    # The server leaves out a figure that is zero.
    return period["type"].rpartition("_")[2].lower(), 0 if used is None else used, period.get("end")


def parse(answer, now):
    """The allowance in an answer as a window, or None. One that is passed is used up, and shown as that.

    A figure that is missing means that it could not be fetched, which is an OSError; an answer in another shape is a ValueError.
    """
    try:
        figures = _figures(answer)
        if not figures:
            return None
        name, used, resets = figures
        (kind, span), ends = PERIODS[name], feeds.stamp(resets) if resets else None
    except (AttributeError, KeyError, TypeError) as error:
        raise ValueError("Unknown Grok usage format") from error
    if used is None:
        raise OSError("grok could not fetch the usage")
    used = _number(used)
    if used is None or used < 0:
        raise ValueError("Unknown Grok usage format")
    return Window(kind, _whole(used), now, ends, span)


def _beside(told, now):
    """What the tool told, and before it Grok Bot's week where that is another allowance: on an older plan, or with somebody else signed in there.

    It is the same one where the plan is one for all of Grok and both end at the same moment.
    """
    try:
        bot = next(iter(grok_bot(now)), None)
    except (OSError, ValueError, KeyError, TypeError):
        # That there is something wrong with that record is said where it is read for itself.
        bot = None
    if bot is None or (bot.group is None and bot.kind == told.kind
                       and (None in (bot.resets_at, told.resets_at) or abs(bot.resets_at - told.resets_at) <= SKEW)):
        return (told,)
    return (bot, replace(told, group=BUILD))


def ask(now=None, popen=subprocess.Popen, tool=find):
    """Ask `grok` for the plan's allowance as it is now. Without the tool on this computer, or without a plan, there is simply no usage.

    Where nobody signed in to it that is a `vendor_tool.SignedOut`, and a version from before it could tell is a `vendor_tool.TooOld`.
    """
    path = tool() if callable(tool) else tool
    if path is None:
        return ()
    # In a folder with nothing in it there are no settings of a project that could count.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nowhere:
        options = {"popen": popen, "cwd": nowhere, "env": vendor_tool.environment(**QUIET)}
        version = _version(path, options)
        prints = version >= (2,)
        if version < (OLDEST_2 if prints else OLDEST):
            raise vendor_tool.TooOld("this grok is not asked")
        answer = (_printed if prints else _asked)(path, options)
    now = time.time() if now is None else now
    told = parse(answer, now)
    return _beside(told, now) if told else ()
