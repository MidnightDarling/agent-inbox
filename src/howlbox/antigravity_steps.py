"""What Antigravity did on its way to a reply, and what it is doing now.

Antigravity's desktop app keeps a log beside each conversation, with a line for what the user wrote, one for every step a model
took and one for each result. From these only this is taken: what kind of step it was, which model took it, the name of the file
or of the tool, the words with which Antigravity itself describes a command or names a helper, the entries of the list it writes
itself for the work, how many lines a change added and took away, when it began and ended, whether it waits for a choice and
whether it failed. A background task's id connects it to its exit notice in memory only. A command, a
result, a search, an address and what it thinks are never handed on. Nothing is kept: the steps behind a reply are read when
somebody opens that reply, and who is at work now is held in memory.
"""
import json
import re
import stat
import time

import feeds
from claude_steps import back
from claude_way import changed
from feeds import clean, db, stamp
from usage_ledger import LOG, STEP
from way import AHEAD, DOING, DONE, ToolWay, as_dict, at_work, file_name, lines_of, model_name, name_of

APP = "ag"
# What the lines of a log are called: what the user wrote, and what came of a step.
ASKED, RESULT = "USER_INPUT", "GENERIC"
# What each tool does, in the words the page has for it. Tools of others are told by their names.
KINDS = {"read_file": "read", "write_file": "edit", "edit_file": "edit", "run_command": "run", "search_web": "web", "invoke_subagent": "ask",
         "ask_question": "wait"}
# The step with which it writes its own list, and others that only look after what is under way already. They are no work, and are not counted.
LIST = "update_steps"
KEEPS = ("update_focus", "manage_task", "manage_subagents", "schedule")
STATES = {"done": DONE, "skipped": DONE, "failed": DONE, "in_progress": DOING}
# Only the app's headers and exit notice are metadata. Tool output never supplies a plan or a result for another task.
# The part before the slash is shared by every task of a conversation. Never match a prefix of an id.
TASK_ID = r"[\w.-]*[\w-](?:/[\w.-]*[\w-])?"
BACKGROUND = re.compile(rf"(?m)^Tool is running as a background task with task id:[ \t]*({TASK_ID})\.?(?=\s|$)")
# Match only the first message, bare or in Antigravity's envelope. A quoted message in the body is not a notice.
HEADER = (r"(?:(?:The following is a <SYSTEM_MESSAGE> not actually sent by the user\.[^\r\n]*\r?\n\r?\n)?<SYSTEM_MESSAGE>\r?\n)?"
          rf"\[Message\] timestamp=(\S+) sender=({TASK_ID}) (?:[\w.-]+=\S+ )*?content=")
FINISHED = re.compile(HEADER + r'Task id "\2" finished with result:\s*')
CANCELED = re.compile(HEADER + r'Task id "\2" was canceled\b')
STOPPED = re.compile(HEADER + r"\[Notice\] All your (?:subagents and )?background tasks have been stopped\b")
EXIT = re.compile(r"(?m)^Command exited with code (-?\d{1,10})\.")
# Within how many seconds the moment in the app's list and the one in the log are the same. The log leaves out the fractions.
SAME = 2


def _entry(line):
    try:
        entry = json.loads(line)
    except (ValueError, RecursionError):
        return {}
    return as_dict(entry)


def _asked(line):
    """When the user wrote what is in a line, or None for any other line."""
    if ASKED.encode() not in line:
        return None
    entry = _entry(line)
    try:
        return stamp(entry["created_at"]) if entry.get("type") == ASKED else None
    except (KeyError, TypeError, ValueError):
        return None


def _answers(line):
    """Whether a line is an answer: words of a model without a step in it. One with neither broke off, and is tried again."""
    entry = _entry(line)
    return entry.get("type") == STEP and bool(entry.get("content")) and not entry.get("tool_calls")


def _given(args, name):
    """What a tool was given under a name. The log has each value as JSON; one that was cut short is none."""
    value = as_dict(args).get(name)
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except (ValueError, RecursionError):
        return None


def _step(tool, args):
    """What a step does and with what. Neither a command nor an address is taken."""
    does = KINDS.get(tool, "web" if re.search("browser|chrome", tool, re.I) else "use")
    if does in ("read", "edit"):
        return does, file_name(_given(args, "Path"))
    if does in ("run", "ask"):
        return does, name_of(_given(args, "toolSummary" if does == "run" else "Role"))
    named = _given(args, "ToolName") if tool == "call_mcp_tool" else tool
    return does, name_of(named.replace("_", " ")) if does == "use" and isinstance(named, str) else ""


def _lines(tool, args):
    """How many lines a change added and took away: 0 and 0 where what it was given does not tell."""
    if tool == "write_file":
        return (len(lines_of(_given(args, "Content"))), 0) if _given(args, "Overwrite") is not True else (0, 0)
    edits = _given(args, "Edits")
    edits = [as_dict(edit) for edit in edits] if isinstance(edits, list) else [{name: _given(args, name) for name in ("Target", "Replacement")}]
    return changed([(edit.get("Target"), edit.get("Replacement")) for edit in edits])


def _time(value):
    try:
        return stamp(value)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _completed(content):
    """Only the leading timestamp lines describe the tool. A matching line in its output is just text."""
    header = content[:256].split("\n", 2)
    index = 1 if header[0].startswith("Created At:") else 0
    if index < len(header) and header[index].startswith("Completed At:"):
        return _time(header[index].partition(":")[2].strip())
    return None


class Steps(ToolWay):
    """What was done since the user wrote something, line by line."""

    def __init__(self):
        super().__init__()
        # In a batch, results occupy their calls' original slots, including plan updates. A background job outlives the batch.
        self._calls, self._answered, self._made = [], [], 0
        self._background = {}

    def take(self, line):
        """Take in one line of the log."""
        entry = _entry(line)
        try:
            at = stamp(entry["created_at"])
        except (KeyError, TypeError, ValueError):
            return
        self.last = at if self.last is None else max(self.last, at)
        kind = entry.get("type")
        if kind == RESULT:
            self._result(entry, at)
            return
        if kind == "SYSTEM_MESSAGE":
            self._notice(entry, at)
            return
        for step, bad in self._answered:
            self.end(step, at, bad)
        self._answered = []
        self.began = at if self.began is None else self.began
        if kind == STEP:
            self.model = model_name(entry.get("model")) or self.model
            for key in self._calls:
                self.out.pop(key, None)
            self._calls = []
            calls = [as_dict(call) for call in entry["tool_calls"]] if isinstance(entry.get("tool_calls"), list) else []
            # The app cuts long lines short, and says so.
            cut = entry.get("truncated_fields")
            whole = not cut or isinstance(cut, list) and "tool_calls" not in cut
            # A plan update and the first action of the new stage can come in either order in the same batch.
            for call in calls:
                if call.get("name") == LIST:
                    self._plan(call.get("args"), at)
            for call in calls:
                self._begin(call.get("name"), call.get("args"), at, whole)

    def _plan(self, args, at):
        said = _given(args, "steps")
        if isinstance(said, list):
            items = [(name_of(item.get("title")), str(item.get("status"))) for item in map(as_dict, said)]
            self.listed([(name, STATES.get(status, AHEAD)) for name, status in items], at)
            for stage, status in zip(self.plan, (status for name, status in items if name)):
                stage["outcome"] = status

    def told(self, ended=None):
        work = super().told(ended)
        if work and self.plan:
            for item, stage in zip(self.plan, (s for s in work["stages"] if s["said"])):
                if item["outcome"] == "failed":
                    stage["bad"] = True
                if item["outcome"] == "skipped":
                    stage["skipped"] = True
        return work

    def _result(self, entry, at):
        key = self._calls.pop(0) if self._calls else None
        step = self.out.get(key)
        if not step:
            return
        content = entry.get("content") if isinstance(entry.get("content"), str) else ""
        step["at"] = max(step["at"], at)
        if entry.get("status") == "RUNNING" and step["does"] == "run" and not step["daemon"]:
            if task := BACKGROUND.search(content):
                self._background[task[1]] = key
            return
        del self.out[key]
        bad = entry.get("status") == "ERROR" or entry.get("exit_code") not in (None, 0)
        end = _completed(content)
        if end is not None and end >= step["at"]:
            self.end(step, end, bad)
            self.last = max(self.last, end)
        else:
            # Without a completion header only the next response gives an upper bound.
            self.end(step, at, bad)
            self._answered.append((step, bad))

    def _notice(self, entry, at):
        content = entry.get("content")
        if not self._background or not isinstance(content, str):
            return
        if notice := STOPPED.match(content):
            if notice[2] == "system":
                for task in list(self._background):
                    self._finish(task, _time(notice[1]) or at, termination="stopped")
            return
        if notice := CANCELED.match(content):
            self._finish(notice[2], _time(notice[1]) or at, termination="canceled")
        elif notice := FINISHED.match(content):
            if code := EXIT.search(content[notice.end():]):
                self._finish(notice[2], _time(notice[1]) or at, exit_code=int(code[1]))

    def _finish(self, task, end, *, exit_code=None, termination=None):
        key = self._background.pop(task, None)
        if key is None:
            return  # A different turn, or a late notice for a task that has already ended.
        step = self.out.pop(key)
        self.end(step, end, exit_code not in (None, 0))
        if termination:
            step["termination"] = termination
        else:
            step["exitCode"] = exit_code
        self.last = max(self.last, end)

    def _begin(self, tool, args, at, whole):
        self._made += 1
        self._calls.append(self._made)
        if isinstance(tool, str) and tool != LIST and tool not in KEEPS:
            does, what = _step(tool, args)
            step = self.begin(does, what, at, *(_lines(tool, args) if does == "edit" and whole else (0, 0)), key=self._made)
            step["key"] = self._made
            if does == "run":
                step["daemon"] = _given(args, "IsDaemon") is True


def _log(talk):
    """The log of a conversation, or None where it has none. Only a plain file in folders of its own: a link could lead anywhere."""
    if not re.fullmatch(feeds.UUID, talk):
        return None
    folder = feeds.AG.parent / "brain" / talk
    path = folder / LOG
    try:
        plain = stat.S_ISREG(path.lstat().st_mode) and not any(part.is_symlink() for part in (path.parent, path.parent.parent, folder))
    except OSError:
        return None
    return path if plain else None


def behind(key):
    """The steps behind a stored reply of Antigravity, by its key. None where there were none or they cannot be told.

    The key says when the user wrote what the reply answers. A reply to nothing the user wrote has its place in the log there instead.
    """
    named = re.fullmatch(f"a:({feeds.UUID}):(.{{1,60}})", key)
    path = _log(named[1]) if named else None
    if path is None:
        return None
    place = int(named[2]) if named[2].isdecimal() else None
    try:
        asked = None if place is not None else stamp(named[2])
    except ValueError:
        return None

    def found(lines, whole):
        if place is not None:
            at = next((at for at, (_, line) in enumerate(lines) if _entry(line).get("step_index") == place), None)
            before = next((before + 1 for before in range((at or 0) - 1, -1, -1) if _answers(lines[before][1])), 0 if whole else None)
            return None if at is None or before is None else [line for _, line in lines[before:at + 1]]
        moments = [_asked(line) for _, line in lines]
        # Of two that are as near, the reply answers the later.
        near = [(abs(moment - asked), -at) for at, moment in enumerate(moments) if moment is not None and abs(moment - asked) < SAME]
        if not near:
            return None
        begin = -min(near)[1]
        return [line for _, line in lines[begin:next((at for at in range(begin + 1, len(lines)) if moments[at] is not None), len(lines))]]
    with path.open("rb") as file:
        lines = back(file, path.stat().st_size, found) or ()
    steps = Steps()
    for line in lines:
        steps.take(line)
    return steps.told(ended=steps.last)


class Follower:
    """One log, read on from where the last look ended."""

    def __init__(self, path):
        self.path, self.place, self.steps = path, None, Steps()

    def follow(self):
        size = self.path.stat().st_size
        if size == self.place:
            return self.steps
        with self.path.open("rb") as file:
            if self.place is None or size < self.place:
                start = back(file, size, self._start)
                # Where the way began too far back, the next one is the first that can be told.
                self.place, self.steps = size if start is None else start, Steps()
            file.seek(self.place)
            while (line := file.readline()).endswith(b"\n"):
                self.place += len(line)
                if _asked(line) is not None:
                    self.steps = Steps()
                self.steps.take(line)
        return self.steps

    @staticmethod
    def _start(lines, whole):
        """Where the user wrote last, or the beginning where they never did."""
        return next((place for place, line in reversed(lines) if _asked(line) is not None), 0 if whole else None)


class Working:
    """The conversations in which Antigravity is at work, by the app's own list. Each look reads only what was added to their logs."""

    def __init__(self, clock=time.time):
        self._clock, self._known = clock, {}

    def look(self):
        """Who is at work now, the one that did something last first."""
        with db(feeds.AG) as c:
            # The opposite of what makes a reply a finished one: see feeds.antigravity.
            rows = c.execute("""select conversation_id, title from conversation_summaries
                where (status!='CASCADE_RUN_STATUS_IDLE' or not_fully_idle!=0) and killed=0 and nesting_depth=0""").fetchall()
        known, found = {}, []
        for talk, title in rows:
            path = _log(talk)
            if path is None:
                continue
            known[talk] = follower = self._known.get(talk) or Follower(path)
            try:
                steps = follower.follow()
            except OSError:
                continue
            if steps.steps and self._clock() - steps.last <= steps.patience():
                found.append(at_work(APP, talk, clean(title, 96), steps))
        self._known = known
        return sorted(found, key=lambda one: -one["at"])
