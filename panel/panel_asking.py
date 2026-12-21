"""Usage that has to be asked for, and sums that take a while to add up.

Some apps keep no usage figures on this computer: their own tool has to go and ask the vendor.
Such figures are asked for only once the user has allowed it for that app, never more often
than `every` seconds, and on a thread of their own so that a slow answer holds nothing up.
"""
import logging
import threading
import time

# Seconds between two scheduled questions to the same vendor, and the shortest pause before asking again on demand.
EVERY = 300
SOONEST = 15


class Asked:
    """The last answer of one such reader, asked again when it has grown old or when refreshed."""

    def __init__(self, reader, every=EVERY, soonest=SOONEST, clock=time.time, failed="Usage could not be asked for: %s"):
        self._reader = reader
        self._every = every
        self._soonest = soonest
        self._clock = clock
        self._failed = failed
        self._lock = threading.Lock()
        self._answer = ()
        self._asked_at = None
        self._asking = False
        self._failure = None

    def _start(self):
        self._asking = True
        # The time is taken now, so that a reader that fails is not asked again at every look.
        self._asked_at = self._clock()
        threading.Thread(target=self._ask, daemon=True).start()

    def get(self):
        """The last answer, at once. If it is old, or there is none yet, the question is put again in the background."""
        with self._lock:
            due = self._asked_at is None or self._clock() - self._asked_at >= self._every
            if due and not self._asking:
                self._start()
            return self._answer

    def refresh(self):
        """Put the question again ahead of schedule, unless one is running or just ran within `soonest` seconds."""
        with self._lock:
            ready = self._asked_at is None or self._clock() - self._asked_at >= self._soonest
            if not ready or self._asking:
                return False
            self._start()
            return True

    def _ask(self):
        try:
            answer, failure = tuple(self._reader()), None
        except Exception as error:  # Whatever the vendor's tool does, the panel carries on with what it had.
            answer, failure = None, type(error).__name__
        with self._lock:
            if failure and failure != self._failure:
                logging.warning(self._failed, failure)
            self._failure = failure
            if answer is not None:
                self._answer = answer
            self._asking = False
