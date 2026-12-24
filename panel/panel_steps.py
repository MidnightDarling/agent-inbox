"""Who is at work now, and the steps behind a reply: the part of the link to the real records that tells of them.

Only Claude's records are read for this so far, and only while Claude is connected. What is under way is held in memory. The
steps behind a reply are read when the user opens it. Nothing of either is written down.
"""
import claude_steps
from feeds import Note
from panel_prefs import IDS, connected

CLAUDE = IDS.index("claude")


class Steps:
    """What the service (`service.py`) takes in to tell of steps. It has the settings (`prefs`) and `_attempt`."""

    _follower = None
    _at_work = ()

    def _reads_claude(self):
        return bool(connected(self.prefs())[CLAUDE])

    def follow_work(self):
        """Look who is at work now. Returns whether anything of that has changed."""
        before = self._at_work
        if self._reads_claude():
            self._follower = self._follower or claude_steps.Working()
            self._at_work = tuple(self._attempt(CLAUDE, "work", self._follower.look) or ())
        else:
            # Nothing is held of an app that is not connected.
            self._follower, self._at_work = None, ()
        return self._at_work != before

    def working(self):
        """Who is at work, as last looked at, for the page."""
        return list(self._at_work) if self._reads_claude() else []

    def steps(self, key):
        """The steps behind one reply, for the page that has just opened it, or None where there are none to show."""
        if not isinstance(key, str) or not self._reads_claude():
            return None
        return self._attempt(CLAUDE, "steps", lambda: claude_steps.behind(key))

    def _note_at_work(self, key):
        """What is needed to open the conversation of somebody at work, or None if `key` names nobody who is."""
        one = next((one for one in self.working() if one["id"] == key), None)
        return Note(CLAUDE, key, one["thread"], one["title"], "", one["at"]) if one else None
