"""Claude's subscription usage, asked of Claude Code itself.

What Claude's own apps leave on this computer (`usage.py`) can be a day old. When the user has the
command-line `claude`, signed in to it and allowed asking, `ask()` starts it the way other programs drive it
and puts to it the question that its own `/usage` screen is made from. It is given no prompt, so asking takes
nothing from the allowance, and it goes online with its own login, which is never read here.

Anthropic calls that question experimental: with any release it may change or go away. Then asking fails,
and the figures from this computer stay, with their age.
"""
import json
import subprocess
import tempfile
import time

import feeds
from usage import SPANS, Window, _number
import vendor_tool

__all__ = ["Window", "ask", "find", "parse"]

TOOL = "claude"
# How long it may take to answer, in seconds.
PATIENCE = 30
# Once it has run for some five seconds it deletes conversations that are older than 30 days, or than the user told it.
# Nobody is to lose one because figures were asked for, so while it is asked the period is this many days, which is what
# Anthropic names for keeping them long. It takes no zero, and a period that an organization set goes before this one.
KEEP_DAYS = 3650
# It keeps to itself: it runs none of the user's hooks and none of their MCP servers, and keeps no record of a conversation.
# The user's own settings do count, because they may say how it gets online.
ARGUMENTS = ("--print", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
             "--no-session-persistence", "--strict-mcp-config", "--setting-sources", "user",
             "--settings", json.dumps({"disableAllHooks": True, "cleanupPeriodDays": KEEP_DAYS}))
# Nor does it look for connectors of the account, or for an editor to connect to or to put its extension in.
QUIET = {"ENABLE_CLAUDEAI_MCP_SERVERS": "false", "CLAUDE_CODE_AUTO_CONNECT_IDE": "0", "CLAUDE_CODE_IDE_SKIP_AUTO_INSTALL": "1"}
# The weekly limit that counts what one model uses, as the server names it.
ONE_MODEL = "weekly_scoped"
# Limits of that kind that have a place of their own in the answer, and what they are called.
OLDER = {"seven_day_opus": "Opus", "seven_day_sonnet": "Sonnet"}


def find(path=None, home=None):
    """The command-line `claude` on this computer, or None. `vendor_tool.find` says where it is looked for."""
    return vendor_tool.find(TOOL, path, home)


def _reset(value):
    try:
        return feeds.stamp(value) if isinstance(value, str) else None
    except (ValueError, OverflowError, OSError):
        return None


def _window(kind, used, resets, now, model=None):
    """One limit, or None where its figure cannot be used. One that is passed is used up, and shown as that."""
    used = _number(used)
    if used is None or used < 0:
        return None
    return Window(kind, min(used, 100.0), now, _reset(resets), SPANS[kind], model)


def _by_model(limits):
    """The weekly limits of single models: each model's name, how much is used, and when it resets.

    They come by themselves, except in some answers, which have them among the rows for all meters.
    """
    apart = limits.get("model_scoped")
    if isinstance(apart, list):
        return [(row.get("display_name"), row.get("utilization"), row.get("resets_at")) for row in apart if isinstance(row, dict)]
    rows = limits.get("limits")
    found = []
    for row in rows if isinstance(rows, list) else ():
        if isinstance(row, dict) and row.get("kind") == ONE_MODEL and isinstance(scope := row.get("scope"), dict) and isinstance(model := scope.get("model"), dict):
            found.append((model.get("display_name"), row.get("percent"), row.get("resets_at")))
    return found


def parse(report, now):
    """The windows in its answer: the plan's own, the shorter one first, and then the weekly limits of single models.

    A login without a plan, such as an API key, has none. An answer without the limits a plan does have means that
    it could not fetch them, which is an OSError; one that is no report is a ValueError.
    """
    if not isinstance(report, dict) or not isinstance(report.get("rate_limits_available"), bool):
        raise ValueError("not a usage report")
    if not report["rate_limits_available"]:
        return ()
    limits = report.get("rate_limits")
    if limits is None:
        raise OSError("claude could not fetch the limits")
    if not isinstance(limits, dict):
        raise ValueError("not a usage report")
    own = [_window(kind, limits[kind].get("utilization"), limits[kind].get("resets_at"), now) for kind in SPANS if isinstance(limits.get(kind), dict)]
    named = [(name, used, resets) for name, used, resets in _by_model(limits) if isinstance(name, str) and name]
    known = {name.lower() for name, _, _ in named}
    named += [(name, limits[key].get("utilization"), limits[key].get("resets_at")) for key, name in OLDER.items()
              if isinstance(limits.get(key), dict) and name.lower() not in known]
    models = [_window("seven_day", used, resets, now, name) for name, used, resets in named]
    return tuple(window for window in (*own, *models) if window is not None)


def _signed_out(account):
    """Whether the account it tells of is nobody's. An API key, or a cloud provider in Anthropic's place, needs no signing in."""
    return (account.get("tokenSource") == "none" and account.get("apiProvider", "firstParty") == "firstParty"
            and account.get("apiKeySource") in (None, "none"))


def _request(talk, name, **more):
    """What it answers to a request of this name."""
    talk.say({"type": "control_request", "request_id": name, "request": {"subtype": name, **more}})
    answer = talk.hear(lambda message: message.get("type") == "control_response" and isinstance(message.get("response"), dict)
                       and message["response"].get("request_id") == name)["response"]
    if answer.get("subtype") != "success" or not isinstance(answer.get("response"), dict):
        raise OSError(f"claude refused the request {name}")
    return answer["response"]


def ask(now=None, popen=subprocess.Popen, tool=find):
    """Ask `claude` for the plan's limits as they are now. Without the tool on this computer there is simply no usage.

    Where nobody signed in to it that is a `vendor_tool.SignedOut`.
    """
    path = tool() if callable(tool) else tool
    if path is None:
        return ()
    # In a folder with nothing in it there are no settings of a project that could count.
    with (tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nowhere,
          vendor_tool.talking([str(path), *ARGUMENTS], PATIENCE, popen, cwd=nowhere, env=vendor_tool.environment(**QUIET)) as talk):
        account = _request(talk, "initialize").get("account")
        if isinstance(account, dict) and _signed_out(account):
            raise vendor_tool.SignedOut("nobody signed in to claude")
        report = _request(talk, "get_usage", skip_behaviors=True)
    return parse(report, time.time() if now is None else now)
