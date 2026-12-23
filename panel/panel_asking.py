"""Usage that has to be asked for, and sums that take a while to add up.

Some apps keep no usage figures on this computer: their own tool has to go and ask the vendor.
Such figures are asked for only once the user has allowed it for that app, never more often
than `every` seconds, and on a thread of their own so that a slow answer holds nothing up.

A tool can take many seconds to answer. So what it last told is kept in a file (`LastAnswer`), and
the next start shows that at once, with its age, while it asks again.
"""
from dataclasses import asdict
import json
import logging
import threading
import time

from usage import Window, _load, _number, _replace

# Seconds between two scheduled questions to the same vendor, and the shortest pause before asking again on demand.
EVERY = 300
SOONEST = 15
# Seconds from a question that failed to the next. Each further failure doubles them, up to the usual pause.
AGAIN = 30
# What the thread of a question is called, so that it can be told from the others and waited for.
THREAD = "asking"


def _window(row):
    """A usage window from what a file holds of it, or None when it is none."""
    if not isinstance(row, dict):
        return None
    kind, group = row.get("kind"), row.get("group")
    used, seen, resets, span = (_number(row.get(name)) for name in ("used", "seen_at", "resets_at", "span"))
    if not isinstance(kind, str) or used is None or used < 0 or seen is None or span is None or span <= 0:
        return None
    return Window(kind, used, seen, resets, span, group if isinstance(group, str) else None)


class LastAnswer:
    """The usage windows a vendor's tool last told, in a file of the panel's own: figures and times, nothing else.

    `allowed` is handed the writing of it. Whoever gives the leave to ask does that only if the leave still stands, and
    lets nobody take it back meanwhile: another panel that did so and deleted the file would find it there again.
    """

    def __init__(self, path, allowed=lambda write: write()):
        self._path = path
        self._allowed = allowed
        self._failure = None

    def load(self):
        """The windows as they were kept, or nothing where there are none. How old they are, they say themselves."""
        rows = (_load(self._path) or {}).get("windows")
        return tuple(window for row in rows if (window := _window(row)) is not None) if isinstance(rows, list) else ()

    def save(self, windows):
        text = json.dumps({"windows": [asdict(window) for window in windows]})
        self._change("kept", lambda: self._allowed(lambda: _replace(self._path, text)))

    def clear(self):
        self._change("removed", lambda: self._path.unlink(missing_ok=True))

    def _change(self, what, act):
        """Change the file. What goes wrong is written down once: the panel goes on with what it has in memory."""
        failure = None
        try:
            act()
        except (OSError, ValueError, RecursionError) as error:
            failure = type(error).__name__
            if failure != self._failure:
                logging.warning("The last usage answer could not be %s: %s", what, failure)
        self._failure = failure


class Asked:
    """The last answer of one such reader, asked again when it has grown old or when refreshed.

    With `kept` (a `LastAnswer`) the answer outlives the program: a new start has the last one until its own arrives.
    `check` is called when an answer has come, before it is taken in: whoever gives the leave to ask looks once more
    whether it still stands, and calls `forget` if it does not.

    `turn` goes up whenever what was told is forgotten. Whoever looks up the leave notes the turn before that and hands
    it to `get` or `refresh`: if it has moved on, the leave was taken back in the same moment, and nothing is asked.
    """

    def __init__(self, reader, every=EVERY, soonest=SOONEST, clock=time.time, failed="Usage could not be asked for: %s", kept=None,
                 check=lambda: None):
        self._reader = reader
        self._every = every
        self._soonest = soonest
        self._clock = clock
        self._failed = failed
        self._kept = kept
        self._check = check
        self._lock = threading.Lock()
        # None as long as nobody wanted what is kept: only then is it read, and a damaged file told of.
        self._answer = None if kept else ()
        self._asked_at = None
        # How long after the last question the next one is due.
        self._pause = every
        # The same for a question that fails.
        self._again = AGAIN
        self.turn = 0
        self._asking = False
        # What kind of error the last question ended in, or None when it was answered.
        self._failure = None

    def _start(self):
        self._asking = True
        # The time is taken now, so that a reader that fails is not asked again at every look.
        self._asked_at = self._clock()
        self._pause = self._every
        threading.Thread(target=self._ask, args=(self.turn,), name=THREAD, daemon=True).start()

    def _may_start(self, pause, turn):
        due = self._asked_at is None or self._clock() - self._asked_at >= pause
        return due and not self._asking and turn in (None, self.turn)

    def get(self, turn=None):
        """The last answer, at once. If it is old, or there is none yet, the question is put again in the background."""
        with self._lock:
            if self._answer is None:
                self._answer = self._kept.load()
            if self._may_start(self._pause, turn):
                self._start()
            return self._answer

    def refresh(self, turn=None):
        """Put the question again ahead of schedule, unless one is running or just ran within `soonest` seconds.

        What there is to ask for may have come too late for that one, so the next `get` after those seconds puts it again.
        """
        with self._lock:
            if not self._may_start(self._soonest, turn):
                if turn in (None, self.turn):
                    self._pause = min(self._pause, self._soonest)
                return False
            self._start()
            return True

    def failed_with(self, kind):
        """Whether the last question ended in an error of this kind."""
        with self._lock:
            return self._failure is not None and issubclass(self._failure, kind)

    def forget(self):
        """Drop what was told, here and in its file: the leave to ask for it is gone. Given again, it is asked for anew."""
        with self._lock:
            self._answer, self.turn, self._pause = (), self.turn + 1, self._soonest
            self._failure, self._again = None, AGAIN
            if self._kept:
                self._kept.clear()

    def _ask(self, turn):
        try:
            answer, failure = tuple(self._reader()), None
            self._check()
        except Exception as error:  # Whatever the vendor's tool does, the panel carries on with what it had.
            answer, failure = None, type(error)
        with self._lock:
            if failure and failure != self._failure:
                logging.warning(self._failed, failure.__name__)
            self._failure = failure
            if failure:
                # Often it is over soon, as after a Mac woke up and has no network yet. A tool that hung gets the same pause after that.
                took = self._clock() - self._asked_at
                self._pause, self._again = min(self._pause, took + self._again), min(self._every, 2 * self._again)
            else:
                self._again = AGAIN
            if answer is not None and turn == self.turn:
                self._answer = answer
                if self._kept:
                    self._kept.save(answer)
            self._asking = False
