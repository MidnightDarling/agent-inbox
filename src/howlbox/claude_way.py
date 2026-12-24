"""The way Claude went from what the user wrote to its answer, made out of the lines of a transcript.

What is taken from a line, and what never is, stands in `claude_steps.py`, which reads the transcripts.
"""
from difflib import SequenceMatcher
import re

from feeds import clean, stamp

# How many steps are handed on when Claude wrote no list of its own, and how many of the step it is at.
SHOWN, DEEDS = 5, 3
# The most characters of a name or a description, and the most lines of a change that are compared.
WORDS, LINES = 120, 2000

# What each tool does, in the words the page has for it. Tools of others are told by their names.
KINDS = {"Read": "read", "Edit": "edit", "MultiEdit": "edit", "Write": "edit", "NotebookEdit": "edit", "Bash": "run", "PowerShell": "run",
         "Grep": "look", "Glob": "look", "LS": "look", "ToolSearch": "look", "WebSearch": "web", "WebFetch": "web", "Agent": "ask", "Task": "ask",
         "AskUserQuestion": "wait", "ExitPlanMode": "wait"}
# Steps with which Claude writes its own list, and others that only keep one. They are no work, and are not counted. The list
# kept with the Task tools is not followed: it goes on over many ways, and its lines are named by numbers given long before.
LISTS = ("ccd_turn__update_plan", "TodoWrite")
KEEPS = ("ccd_turn__wrap_up", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet")
DONE, DOING, AHEAD = "completed", "in_progress", "pending"
# After so many seconds without a line, what the user writes begins a new way: the one before was cut off and never ended.
LONG = 900
# How the lines begin that Claude Code writes under the user's name for a command to itself, such as /model.
COMMANDS = ("<command-", "<local-command", "<bash-")


def as_dict(value):
    return value if isinstance(value, dict) else {}


def parts_of(entry):
    """The parts of what a line says. Words alone are one part."""
    content = as_dict(entry.get("message")).get("content")
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [part for part in content if isinstance(part, dict)] if isinstance(content, list) else []


def _name(value):
    return clean(value, WORDS) if isinstance(value, str) else ""


def _lines(value):
    return value.splitlines()[:LINES] if isinstance(value, str) else []


def _changed(given):
    """How many lines a change added and took away: 0 and 0 where what it was given does not tell."""
    edits = [as_dict(edit) for edit in (given.get("edits") if isinstance(given.get("edits"), list) else [given])]
    if any(edit.get("replace_all") for edit in edits):
        return 0, 0
    more = less = 0
    for edit in edits:
        old, new = _lines(edit.get("old_string")), _lines(edit.get("new_string"))
        kept = sum(block.size for block in SequenceMatcher(None, old, new).get_matching_blocks()) if old and new else 0
        more, less = more + len(new) - kept, less + len(old) - kept
    return more, less


def _step(tool, given):
    """One step: what it does and with what. Neither a command nor an address is taken."""
    does = KINDS.get(tool, "web" if re.search("browser|chrome", tool, re.I) else "use")
    more, less = _changed(given) if does == "edit" else (0, 0)
    if does in ("read", "edit"):
        path = given.get("file_path") or given.get("notebook_path")
        what = _name(re.split(r"[\\/]", path)[-1]) if isinstance(path, str) else ""
    elif does in ("run", "ask"):
        what = _name(given.get("description"))
    else:
        what = _name(given.get("skill") if tool == "Skill" else tool.rpartition("__")[2].replace("_", " ")) if does == "use" else ""
    return {"does": does, "what": what, "more": more, "less": less}


def _prompt(entry):
    """Whether a line is what somebody wrote to Claude, and no result, note or command to the app."""
    words = [part.get("text") for part in parts_of(entry) if part.get("type") == "text"]
    return entry.get("type") == "user" and not entry.get("isMeta") and any(isinstance(said, str) and not said.lstrip().startswith(COMMANDS) for said in words)


def _grouped(steps):
    """Steps of one kind that follow each other as one, which failed only if all of them did. A command that says what it is for
    stays by itself."""
    groups = []
    for step in steps:
        last = groups[-1] if groups else None
        if last and last["does"] == step["does"] and (step["does"] not in ("run", "ask") or last["what"] == step["what"] == ""):
            groups[-1] = {**step, "count": last["count"] + 1, "what": step["what"] if step["what"] == last["what"] else "",
                          "more": last["more"] + step["more"], "less": last["less"] + step["less"], "spans": last["spans"] + step["spans"],
                          "bad": last["bad"] and step["bad"]}
        else:
            groups.append({**step, "count": 1})
    return [{**group, "took": _took([group])} for group in groups]


def _took(steps):
    """How long steps took. What was done at the same time is counted once."""
    took = until = 0
    for begin, end in sorted(span for step in steps for span in step["spans"]):
        took, until = took + max(0, end - max(begin, until)), max(until, end)
    return took


class Way:
    """What Claude has done since the last answer, line by line."""

    def __init__(self):
        self.steps, self.plan, self.out = [], [], {}
        self.model, self.began, self.last = "", None, None

    def take(self, entry):
        """Take in one line of the transcript."""
        try:
            at = stamp(entry["timestamp"])
        except (KeyError, TypeError, ValueError):
            return
        if entry.get("type") not in ("user", "assistant"):
            return
        prompt = _prompt(entry)
        if prompt and self.last and at - self.last > LONG:
            self.__init__()
        self.last = at
        # The time counts from what the user wrote: what stands before it may be hours older.
        if self.began is None and (prompt or entry["type"] == "assistant"):
            self.began = at
        if entry["type"] == "assistant":
            self.model = self._model(as_dict(entry.get("message")).get("model")) or self.model
        for part in parts_of(entry):
            if part.get("type") == "tool_use" and isinstance(part.get("name"), str):
                self._begin(part["name"], part.get("id"), as_dict(part.get("input")), at)
            elif part.get("type") == "tool_result" and isinstance(part.get("tool_use_id"), str):
                step = self.out.pop(part["tool_use_id"], None)
                if step:
                    self._end(step, at, part.get("is_error") is True, as_dict(entry.get("toolUseResult")).get("type") == "create")

    @staticmethod
    def _end(step, at, bad, created):
        step.update(spans=[(step["at"], at)], bad=bad)
        if bad:
            step.update(more=0, less=0)
        elif created:
            step.update(more=step["lines"])

    def waits(self):
        """Whether it has asked the user something and has no answer yet."""
        return any(step["does"] == "wait" for step in self.out.values())

    @staticmethod
    def _model(name):
        """A model's name as people say it: claude-opus-5-6 is Opus 5.6."""
        said = re.match(r"claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?!\d)", name) if isinstance(name, str) else None
        return said[1].capitalize() + " " + ".".join(filter(None, said.groups()[1:])) if said else ""

    def _begin(self, tool, name, given, at):
        if tool.endswith(LISTS):
            self._listed(given, at)
        elif not tool.endswith(KEEPS):
            step = {**_step(tool, given), "at": at, "spans": [], "bad": False, "lines": len(_lines(given.get("content")))}
            self.steps.append(step)
            if isinstance(name, str):
                self.out[name] = step
            doing = next((stage for stage in self.plan if stage["status"] == DOING), None)
            if doing:
                doing["steps"].append(step)

    def _listed(self, given, at):
        """Follow the list Claude keeps, and how long it was at each of its stages. Thinking and writing count: no step tells of them."""
        items = given.get("items", given.get("todos"))
        if isinstance(items, list):
            before = {stage["said"]: stage for stage in self.plan}
            said = [(_name(item.get("content")), item.get("status")) for item in items if isinstance(item, dict)]
            self.plan = [{"steps": [], "since": None, "took": 0, **before.get(words, {}), "said": words, "status": status if status in (DONE, DOING) else AHEAD}
                         for words, status in said if words]
        else:
            self._moved(given)
        for stage in self.plan:
            if stage["status"] != DOING and stage["since"] is not None:
                stage.update(took=stage["took"] + at - stage["since"], since=None)
            elif stage["status"] == DOING and stage["since"] is None:
                stage["since"] = at

    def _moved(self, given):
        """Go one step further in the list, or to steps named by their places, from 1 on."""
        done = given.get("done") if isinstance(given.get("done"), list) else []
        start = given.get("start")
        if given.get("advance") is True:
            done = [at for at, stage in enumerate(self.plan, 1) if stage["status"] == DOING]
            start = next((at for at, stage in enumerate(self.plan, 1) if stage["status"] == AHEAD), None)
        for at, stage in enumerate(self.plan, 1):
            stage["status"] = DONE if at in done else DOING if at == start else stage["status"]

    def _stages(self, ended):
        if not self.plan:
            groups = _grouped(self.steps)
            kinds = ["past"] * (len(groups) - 1) + ["past" if ended else "here"]
            return max(0, sum(group["count"] for group in groups[:-SHOWN])), [
                {**group, "kind": kind, "said": "", "deeds": []} for group, kind in zip(groups, kinds)][-SHOWN:]
        kinds = [{DONE: "past", DOING: "past" if ended else "here"}.get(stage["status"], "ahead") for stage in self.plan]
        if not ended and "here" not in kinds:
            # Between two steps of its list it is still at the last one, or not yet at the first.
            kinds[max((at for at, kind in enumerate(kinds) if kind == "past"), default=0)] = "here"
        return 0, [{"kind": kind, "said": stage["said"], "does": "", "what": "", "count": len(stage["steps"]), "more": 0, "less": 0, "bad": False,
                    "took": stage["took"] + (self.last - stage["since"] if ended and stage["since"] is not None else 0),
                    "deeds": _grouped(stage["steps"])[-DEEDS:] if kind == "here" else []}
                   for stage, kind in zip(self.plan, kinds)]

    def told(self, ended=None):
        """The way in the shape the page draws, or None when there were no steps. `ended` is when the answer came."""
        if not self.steps:
            return None
        earlier, stages = self._stages(ended is not None)
        plain = ("kind", "said", "does", "what", "count", "more", "less", "bad", "took", "deeds")
        return {"model": self.model, "began": self.began, "ended": ended, "took": None if ended is None else max(0, ended - self.began),
                "calls": len(self.steps), "plan": bool(self.plan), "earlier": earlier, "waits": ended is None and self.waits(),
                "stages": [{key: [{name: deed[name] for name in plain[2:9]} for deed in stage[key]] if key == "deeds" else stage[key] for key in plain} for stage in stages]}
