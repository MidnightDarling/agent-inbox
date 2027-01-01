"""Who is at work now, and the steps behind a reply: the part of the link to the real records that tells of them.

An app's records are read for this only while the app is connected. What is under way is held in memory. The steps behind a
reply are read when the user opens it. Nothing of either is written down.
"""
from functools import partial
import sqlite3
import time

import antigravity_steps
import claude_steps
import gpt_steps
import grok_build
import grok_steps
import hermes_steps
import muse_steps
from desktop_feeds import passing
from feeds import Note
from panel_prefs import IDS, connected
from panel_shapes import hermes_agent
from way import LONG

GPT = IDS.index("gpt")
HERMES = IDS.index("hermes")
# What tells who is at work and of the way to a reply, for each app whose records say so. Muse's do only while it is in its browser, and Grok's
# until a bot's first word.
WORKING = {GPT: gpt_steps, IDS.index("ag"): antigravity_steps, IDS.index("claude"): claude_steps, HERMES: hermes_steps,
           IDS.index("muse"): muse_steps, IDS.index("grok"): grok_steps, IDS.index("build"): grok_build}
# Whose a reply is, by how its key begins.
BEHIND = {"g:": GPT, "a:": IDS.index("ag"), "c:": IDS.index("claude"), "h:": HERMES, "m:": IDS.index("muse"), "x:": IDS.index("grok"), "b:": IDS.index("build")}


class Steps:
    """What the service (`service.py`) takes in to tell of steps. It has the settings (`prefs`) and `_attempt`."""

    _followers = {}
    _at_work = {}

    def _connected(self, apps):
        """Those of these apps that are connected, by their places in feeds.NAMES."""
        chosen = connected(self.prefs())
        return [app for app in apps if chosen[app]]

    def follow_work(self, questions=None):
        """Look who is at work now. Returns whether anything of that has changed. `questions` knows which of GPT's turns wait for a choice."""
        before = self._at_work
        # Nothing is held of an app that is not connected.
        self._followers = {app: self._followers.get(app) or WORKING[app].Working() for app in self._connected(WORKING)}
        asking = questions.waiting() if questions else set()
        tools = questions.tools() if questions and GPT in self._followers else {}
        looks = {app: partial(follower.look, asking, tools) if app == GPT else follower.look for app, follower in self._followers.items()}
        found = {app: tuple(self._attempt(app, "work", partial(self._look_for_work, app, look)) or ()) for app, look in looks.items()}
        self._at_work = {app: ones for app, ones in found.items() if ones}
        return self._at_work != before

    def _look_for_work(self, app, look):
        """Who is at work in one app. Where it holds its record for a moment, what was known stands: the line would go, and an open one shut."""
        try:
            return look()
        except sqlite3.Error as error:
            if not passing(error):
                raise
            patience = gpt_steps.PAUSE if app == GPT else LONG
            return [one for one in self._at_work.get(app, ()) if time.time() - one["at"] <= patience]

    def working(self):
        """Who is at work, as last looked at, for the page: the one that did something last first."""
        # The page asks on a thread of its own, and meanwhile the next look may put another record in its place.
        held = self._at_work
        ones = [self._named(app, one) for app in self._connected(held) for one in held[app]]
        return sorted(ones, key=lambda one: -one["at"])

    @staticmethod
    def _named(app, one):
        """One of Hermes's agents at work says which it is, as a reply of it does."""
        agent = hermes_agent(Note(app, one["id"], one["thread"], one["title"], "", one["at"])) if app == HERMES else None
        return {**one, "agent": agent} if agent else one

    def steps(self, key):
        """The steps behind one reply, for the page that has just opened it, or None where there are none to show."""
        app = BEHIND.get(key[:2]) if isinstance(key, str) else None
        if app is None or not self._connected([app]):
            return None
        return self._attempt(app, "steps", lambda: WORKING[app].behind(key))

    def _note_at_work(self, key):
        """What is needed to open the conversation of somebody at work, or None if `key` names nobody who is."""
        one = next((one for one in self.working() if one["id"] == key), None)
        return Note(IDS.index(one["app"]), key, one["thread"], one["title"], "", one["at"]) if one else None
