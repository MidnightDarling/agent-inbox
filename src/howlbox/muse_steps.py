"""Which model gave a reply of Muse, how long it took, and what Muse does in its browser.

Muse works on Meta's servers, and the file its app keeps here (`muse.py`) says little of the way to a reply. Only a task in Muse's
own browser has a card there, which the app writes anew with every step or two. From it this is taken: whether the task is under
way, how many steps it has had, when it was begun and when it was last changed. What the task is, which pages it opens and the
picture of them are never handed on. Whatever else Muse does shows only once it has answered. Nothing is kept.
"""
import time

from feeds import clean
import muse
from way import Way, as_dict, at_work, name_of

APP = "muse"
CARD, RUNNING, DONE = "browser_task", "Running", "Completed"
# Between two steps up to 68 seconds went by, and 13 between the last one and the answer. What the user writes within this many
# seconds is added to what is under way. After that it asks for something new.
PAUSE = 90
# The longest task seen took 14 minutes. A card that was changed more than LONGEST seconds after it was made was touched afterwards.
LONGEST = 1800
# How many seconds the clock of Meta's servers may be ahead.
AHEAD = 60
# No moment in milliseconds is later.
LAST = 1e14


def _known(at):
    return type(at) in (int, float) and 0 < at < LAST


def _task(message):
    """The task in Muse's browser that a message is the card of: when it was begun and last changed, its steps, whether it is under way, and whether it was stopped."""
    cards = message.get("widgets")
    for card in map(as_dict, cards if isinstance(cards, list) else ()):
        task = as_dict(as_dict(card.get("data")).get("browserTask")) if card.get("kind") == CARD else {}
        count, until, runs = task.get("step_count"), task.get("updated_at_ms"), task.get("status") == RUNNING
        # The app touches the card of a task that is over again, also an hour later. Its last picture is of its last step.
        pictured = as_dict(task.get("latest_screenshot")).get("updated_at_ms")
        exact = runs or _known(pictured)
        until = until if runs or not exact else pictured
        if type(count) is int and count > 0 and _known(until):
            begun = muse.moment(message["createdAt"])
            return {"begun": begun, "until": max(begun, until / 1000), "count": count, "runs": runs, "exact": exact, "stopped": task.get("status") not in (RUNNING, DONE)}
    return None


def _model(message):
    return name_of(as_dict(message.get("analytics")).get("finalModel"))


def _end(message):
    """When a finished reply ended, or None for any other message."""
    if message["role"] != muse.REPLY or not clean(message["content"]) or message.get("isTextStreaming") is True:
        return None
    return muse.ended(message) or muse.moment(message["createdAt"])


def _last_step(task, talk):
    """When a task that is over had its last step, where only the last change of its card is known. `talk` begins with that card.

    It is that change if a reply came after it. If none did, or if it came later than any task takes, the card was touched long
    afterwards, and the task led to the last reply before the user wrote again, or, if there was none yet, to the next one. A card
    that is touched sooner, just before a reply to something else, cannot be told from one whose task was still going on.
    """
    late = task["until"] - task["begun"] > LONGEST
    ends, wrote = [], False
    for message in talk:
        if message["role"] == "user":
            if task["stopped"] or muse.moment(message["createdAt"]) - task["until"] > PAUSE:
                break
            wrote = True
        elif (end := _end(message)) is not None and end >= task["begun"]:
            if end >= task["until"] and not late:
                return task["until"]
            if not wrote or not ends:
                ends.append(end)
    return min(ends[-1], task["until"]) if ends else task["until"]


def _follow(talk):
    """Every finished reply with the tasks that led to it, and at last, with None for the reply, the tasks that led to none yet and
    the model that spoke last on that way.

    A reply takes in the tasks that had their last step before it ended. Muse says a word in between, too. When the user writes, a
    task that was stopped or has long stood still is left behind.
    """
    tasks, model = [], ""
    for place, message in enumerate(talk):
        task = _task(message)
        if task:
            tasks.append(task if task["exact"] else {**task, "until": _last_step(task, talk[place:])})
        if message["role"] == "user":
            wrote = muse.moment(message["createdAt"])
            tasks = [one for one in tasks if not one["stopped"] and wrote - one["until"] <= PAUSE]
            model = model if tasks else ""
        elif (end := _end(message)) is not None:
            model = _model(message)
            led = [one for one in tasks if one["until"] <= end]
            yield message, led, model
            tasks = [one for one in tasks if one not in led]
    yield None, tasks, model


def _way(tasks, model, now=None):
    """The way that these tasks make. The clock of Meta's servers may be ahead: nothing on it is later than `now`."""
    way = Way()
    for task in tasks:
        begun, until = (at if now is None else min(at, now) for at in (task["begun"], task["until"]))
        way.end(way.begin("web", "", begun, count=task["count"]), until)
        way.began = begun if way.began is None else min(way.began, begun)
        way.last = until if way.last is None else max(way.last, until)
    way.model = model
    return way


def behind(key):
    """What is known of the way to a stored reply, by its key. None where the reply has left the file, or nothing is known."""
    message, tasks, model = next((one for one in _follow(muse.messages()) if one[0] and "m:" + one[0]["id"] == key), (None, [], ""))
    if not tasks and not model:
        return None
    noted = as_dict(message.get("analytics"))
    begun, end = noted.get("serverStartedAtMs"), noted.get("serverCompletedAtMs")
    if tasks:
        way = _way(tasks, model)
        # An answer that was begun before the task took all that time.
        way.began = min(way.began, begun / 1000) if _known(begun) else way.began
        return way.told(ended=muse.ended(message) or muse.moment(message["createdAt"]))
    return {"model": model, "calls": 0, "took": (end - begun) / 1000 if _known(begun) and _known(end) and begun <= end else None, "stages": []}


class Working:
    """Whether Muse is at work in its browser. A file in which nothing was written since the last look is not read again."""

    def __init__(self, clock=time.time):
        self._clock, self._mark, self._tasks, self._model, self._title = clock, None, [], "", muse.NAMES[muse.APP]

    def _read(self):
        """Read the file, if it is another than at the last look."""
        state = (muse.CACHE / muse.TALK).stat()
        mark = state.st_mtime_ns, state.st_size
        if mark != self._mark:
            *_, (_, self._tasks, self._model) = _follow(muse.messages())
            self._mark, self._title = mark, muse.called(self._title)

    def look(self):
        """Muse, if it is at work now."""
        if muse.CACHE is None:
            return []
        try:
            self._read()
        except FileNotFoundError:
            self._mark, self._tasks = None, []
        except ValueError:
            # Caught while it is written. What was known stands, and the next look reads it. That it cannot be read at all the replies say.
            pass
        now, last = self._clock(), self._tasks[-1] if self._tasks else None
        if last is None or not last["runs"] or last["until"] > now + AHEAD:
            return []
        way = _way(self._tasks, self._model, now)
        if now - way.last > way.patience():
            return []
        return [at_work(APP, muse.MAIN, self._title, way)]
