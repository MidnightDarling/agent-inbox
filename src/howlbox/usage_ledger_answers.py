"""What Claude Code and Codex did on this computer in the last seven days: tokens by day and by model.

Both write down, with every answer, how many tokens it took, and they name the model: Claude Code beside each answer,
Codex when a turn begins. The records are the same ones the days are added up from (`usage_days.py`), read the same way:
only the numbers, their time, the name an answer goes by and the model's name are taken, and what was said is not looked
at. Nothing is written, no login is read and no network is used. The sums live in memory and are gone with the program.

The sums are of this computer only, and of every model the app used. They are not the plan's own figure: that is asked of
the app's own tool (`usage_claude.py`, `usage_codex.py`).
"""
from datetime import date, timedelta

import feeds
from usage_days import DAYS, Days, claude_said, codex_said, rollouts
from usage_ledger import NAME, Took, summed

__all__ = ["Ledger", "claude", "codex"]

# What Claude Code writes where no model spoke.
NOBODY = "<synthetic>"


# How much of the end of a long name is kept where it is shortened for the page: models of one family differ there.
TAIL = 12


def _name(model):
    """A model's name as its app wrote it, whole, or None where it gives none. The sums are kept by it."""
    return model if isinstance(model, str) and model and model != NOBODY else None


def _shown(name):
    """A model's name as the page shows it: one longer than NAME keeps its beginning and its end."""
    return name if name is None or len(name) <= NAME else f"{name[:NAME - TAIL - 1]}…{name[-TAIL:]}"


class Ledger(Days):
    """The sums of the last days by model. Each call reads only what was added to the records since the one before."""

    def _keep(self, name, day, taken):
        """Keep what an answer took, under the model it names.

        Of an answer written down more than once the time it took most counts, on the day it was written down last, as
        the days have it (`Days._keep`): a conversation that is taken up again can copy an answer under a later time.
        """
        model, counts = taken
        took = Took(1, *counts)
        known = self._answers.get(name)
        if known is None and not took.used:
            # What took no tokens is no step, as it adds nothing to the days.
            return
        kept = (_name(model), took) if known is None or took.used > known[2].used else known[1:]
        self._answers[name] = (day, *kept)

    def __call__(self):
        """The week in the shape the page draws, alone in a tuple; an empty tuple when nothing was done in it."""
        today = date.fromtimestamp(self._clock())
        first = today - timedelta(days=DAYS - 1)
        self._look(first)
        week = {}
        # An answer that is dated ahead of today waits for its day.
        for day, model, took in self._answers.values():
            if day <= today:
                week[day, model] = week.get((day, model), Took()) + took
        if not week:
            return ()
        # Conversations are not told apart by whom they were for, so they are one part.
        told = summed({None: week}, first)
        return ({**told, "models": [{**model, "name": _shown(model["name"])} for model in told["models"]]},)


def claude(root=None, **options):
    """The ledger of Claude Code, over the conversations of the user and of its subagents."""
    root = feeds.CLAUDE if root is None else root
    return Ledger(lambda: root.rglob("*.jsonl"), claude_said, **options)


def codex(root=None, **options):
    """The ledger of Codex, over its sessions and the archived ones."""
    return Ledger(rollouts(feeds.CODEX if root is None else root), codex_said, **options)
