"""Where each app's usage comes from, by the app's place in feeds.NAMES: its records here, its vendor's own tool, or the user's account.

The modules shared with the system layer lie in src/howlbox, which `service.py` puts on the search path before it takes this one in.
"""
import usage
import usage_antigravity
import usage_claude
import usage_codex
import usage_grok
import usage_hermes
import usage_ledger
import usage_ledger_answers
import usage_ledger_hermes
from vendor_tool import SignedOut, TooOld

import panel_muse_account
from panel_asking import Asked

# What reads each app's usage from the records it leaves on this computer, by the app's place in feeds.NAMES.
FIGURES = {0: usage_codex.codex, 2: usage.claude, 4: usage_grok.grok_bot}
# What asks an app's vendor for its usage, through the vendor's own tool. Only for an app the user has allowed.
ASKING = {0: usage_codex.ask, 1: usage_antigravity.read, 2: usage_claude.ask, 3: usage_hermes.ask, 4: usage_grok.ask}
# The file, beside the panel's settings, that keeps what an app's vendor last told, by the app's name in lower case.
TOLD = "{}-usage.json"
# What finds that tool on this computer. Where it is missing there is nothing to allow, so the switch is not offered.
TOOLS = {0: usage_codex.find, 1: usage_antigravity.find, 2: usage_claude.find, 3: usage_hermes.find, 4: usage_grok.find, 5: panel_muse_account.find}
# The apps whose vendor is asked by Howlbox itself, as whoever signs in to it in a window of Howlbox's.
ACCOUNTS = {5: panel_muse_account.Account}
# Why such a tool cannot answer where only the user can change that, and by which name the page is told.
HELPLESS = {SignedOut: "signedOut", TooOld: "tooOld"}
# What adds up an app's tokens by day from its records here. A week of records takes a while, so it has a thread of its
# own, and is looked through again this many seconds later. Every app whose records tell that has a ledger instead.
DAYS = {}
# The same for an app whose records also tell with which model the tokens were taken: its days come with that.
LEDGERS = {0: usage_ledger_answers.codex, 1: usage_ledger.antigravity, 2: usage_ledger_answers.claude, 3: usage_ledger_hermes.hermes}
ADD_UP = 60


def aside(ours, given, real):
    """What adds up each app's tokens on a thread of its own: the readers `given`, or `ours` where the real records are read."""
    readers = {app: make() for app, make in ours.items()} if given is None and real else given or {}
    return {app: Asked(reader, every=ADD_UP, failed="Tokens by day could not be added up: %s") for app, reader in readers.items()}
