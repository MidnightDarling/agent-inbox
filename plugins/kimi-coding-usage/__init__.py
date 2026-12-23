"""Lets Hermes tell how much of a Kimi coding plan is used, in `/usage`, in `hermes usage` and where a model is picked.

Hermes brings a provider for Kimi, but no way to ask how much of the plan is left. This plugin takes that provider as
it is, whatever version of Hermes it comes with, and adds the one question. The question goes to Kimi and to nobody
else, with the key Hermes already holds. The plugin itself writes nothing down, and no prompt is sent.

Kimi does not describe this address in its documents; its own command-line tool uses it. If it goes away, the figure
goes away with it, and nothing else changes. Once Hermes can ask by itself, this plugin is no longer needed.
"""
from copy import copy
from datetime import datetime, timezone
import os
import sys
import time
from urllib.parse import urlsplit

from providers import register_provider

from .limits import windows

PROVIDER = "kimi-coding"
ADDRESS = "https://api.kimi.com/coding/v1/usages"
# What the key of a plan starts with. Other keys for this provider are paid by use and have no limits to tell of.
PLAN = "sk-kimi-"
# Where Hermes takes a key for Kimi. It keeps the address beside each key, and beside one that was added by hand that is
# the second, whatever kind of key it is. A key with any other address was given out by somebody else, such as the
# gateway of a company, and must not go to Kimi.
OWN = ("api.kimi.com", "api.moonshot.ai")
# What Kimi answers to a key it does not know, or knows no longer. Hermes may hold another one that is good.
REFUSED = (401, 403)
# How long one answer may take, in seconds. Hermes gives a plugin ten in all.
PATIENCE = 8
# A program that asks through `hermes usage` can say here until when it waits, in seconds since 1970, as Howlbox does.
UNTIL = "HOWLBOX_WAITS_UNTIL"
# Hermes sets this to 1 in the program of its own in which it runs plugins with `plugins.isolation: host`.
APART = "HERMES_PLUGIN_HOST_PROCESS"


def _too_late():
    """Whether nobody waits for the answer any more. A Hermes that had an update to finish first may get here minutes later.

    That is told to the command that was started for the answer. One of Hermes's own gateways, brought up again by that
    command after the update, keeps what it was told for as long as it runs, and is not meant.
    """
    if "gateway" in sys.argv:
        return False
    try:
        return time.time() > float(os.environ.get(UNTIL) or "inf")
    except ValueError:
        return False


def _brought():
    """The provider for Kimi as Hermes brings it. Where this plugin is loaded first, it is looked up apart."""
    profile = getattr(sys.modules.get("plugins.model_providers.kimi_coding"), "kimi", None)
    if profile is None:
        from providers import bundled_profiles
        profile = next(found for found in bundled_profiles() if found.name == PROVIDER)
    return profile


_profile = copy(_brought())


def _switched_off():
    """Whether the user told Hermes to leave Kimi alone, with `providers.kimi-coding.enabled: false`."""
    from hermes_cli.config import is_provider_enabled, load_config_readonly
    told = load_config_readonly().get("providers")
    return isinstance(told, dict) and not is_provider_enabled(told.get(PROVIDER))


def _own(address):
    """Whether a key with this address beside it is one for Kimi. Where there is none, Hermes takes its own."""
    return not address or urlsplit(address).hostname in OWN


def _keys(given, address):
    """The keys of a plan to ask with: the one that is given, or else all that Hermes holds for Kimi, the one in use first.

    They are only looked at. Which one Hermes takes next for a chat stays as it was. One that Hermes has set aside
    because the plan is used up is among them, for that is when the figures matter most.
    """
    if given:
        found = [(given, address)]
    else:
        from agent.credential_pool import load_pool
        pool = load_pool(PROVIDER)
        found = [(entry.runtime_api_key, entry.runtime_base_url) for entry in (pool.peek(), *pool.entries()) if entry is not None]
    return list(dict.fromkeys(key.strip() for key, address in found if key and key.strip().startswith(PLAN) and _own(address)))


def _ask(keys):
    """Kimi's answer to the first key it knows. None where there is no key to ask with, or nobody waits any more."""
    import httpx

    answer = None
    with httpx.Client(timeout=PATIENCE) as client:
        for key in keys:
            if _too_late():
                return None
            answer = client.get(ADDRESS, headers={**_profile.default_headers, "Accept": "application/json", "Authorization": f"Bearer {key}"})
            if answer.status_code not in REFUSED:
                break
    return answer


class KimiWithUsage(type(_profile)):
    """Hermes's own provider for Kimi, which can also be asked how much of the plan is used."""

    def fetch_account_usage(self, *, base_url=None, api_key=None):
        from agent.account_usage import AccountUsageSnapshot, AccountUsageWindow

        answer = None if _switched_off() else _ask(_keys(api_key, base_url))
        if answer is None:
            return None
        answer.raise_for_status()
        limits = windows(answer.json())
        if not limits:
            raise ValueError("Kimi told of no limits")
        return AccountUsageSnapshot(
            provider=self.name, source="kimi_coding_usages", fetched_at=datetime.now(timezone.utc),
            windows=tuple(AccountUsageWindow(label=name, used_percent=used, reset_at=resets) for name, used, resets in limits))


# A provider does not come whole through the wall between Hermes and plugins that run apart: the mark for "send no
# temperature" is lost, and chats with Kimi would go wrong. So there this plugin stays out, and Hermes keeps its own.
if os.environ.get(APART) != "1":
    _profile.__class__ = KimiWithUsage
    register_provider(_profile)
