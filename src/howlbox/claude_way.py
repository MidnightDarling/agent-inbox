"""The way Claude went from what the user wrote to its answer, made out of the lines of a transcript.

What is taken from a line, and what never is, stands in `claude_steps.py`, which reads the transcripts.
"""
from difflib import SequenceMatcher
import re

from feeds import stamp
import way
from way import AHEAD, DOING, DONE, LONG, as_dict, file_name, lines_of, model_name, name_of

# What each tool does, in the words the page has for it. Tools of others are told by their names.
KINDS = {"Read": "read", "Edit": "edit", "MultiEdit": "edit", "Write": "edit", "NotebookEdit": "edit", "Bash": "run", "PowerShell": "run",
         "Grep": "look", "Glob": "look", "LS": "look", "ToolSearch": "look", "WebSearch": "web", "WebFetch": "web", "Agent": "ask", "Task": "ask",
         "AskUserQuestion": "wait", "ExitPlanMode": "wait"}
# Steps with which Claude writes its own list, and others that only keep one. They are no work, and are not counted. The list
# kept with the Task tools is not followed: it goes on over many ways, and its lines are named by numbers given long before.
LISTS = ("ccd_turn__update_plan", "TodoWrite")
KEEPS = ("ccd_turn__wrap_up", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet")
# How the lines begin that Claude Code writes under the user's name for a command to itself, such as /model.
COMMANDS = ("<command-", "<local-command", "<bash-")


def parts_of(entry):
    """The parts of what a line says. Words alone are one part."""
    content = as_dict(entry.get("message")).get("content")
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [part for part in content if isinstance(part, dict)] if isinstance(content, list) else []


def changed(edits):
    """How many lines a change added and took away, by the old and the new text of each of its places."""
    more = less = 0
    for old, new in edits:
        old, new = lines_of(old), lines_of(new)
        kept = sum(block.size for block in SequenceMatcher(None, old, new).get_matching_blocks()) if old and new else 0
        more, less = more + len(new) - kept, less + len(old) - kept
    return more, less


def _changed(given):
    """The same for what a tool of Claude's was given: 0 and 0 where that does not tell."""
    edits = [as_dict(edit) for edit in (given.get("edits") if isinstance(given.get("edits"), list) else [given])]
    if any(edit.get("replace_all") for edit in edits):
        return 0, 0
    return changed([(edit.get("old_string"), edit.get("new_string")) for edit in edits])


def _step(tool, given):
    """What a step does and with what. Neither a command nor an address is taken."""
    does = KINDS.get(tool, "web" if re.search("browser|chrome", tool, re.I) else "use")
    if does in ("read", "edit"):
        return does, file_name(given.get("file_path") or given.get("notebook_path"))
    if does in ("run", "ask"):
        return does, name_of(given.get("description"))
    return does, name_of(given.get("skill") if tool == "Skill" else tool.rpartition("__")[2].replace("_", " ")) if does == "use" else ""


def _prompt(entry):
    """Whether a line is what somebody wrote to Claude, and no result, note or command to the app."""
    words = [part.get("text") for part in parts_of(entry) if part.get("type") == "text"]
    return entry.get("type") == "user" and not entry.get("isMeta") and any(isinstance(said, str) and not said.lstrip().startswith(COMMANDS) for said in words)


class Way(way.Way):
    """What Claude has done since the last answer, line by line."""

    def take(self, entry):
        """Take in one line of the transcript."""
        try:
            at = stamp(entry["timestamp"])
        except (KeyError, TypeError, ValueError):
            return
        if entry.get("type") not in ("user", "assistant"):
            return
        prompt = _prompt(entry)
        # After so long without a line, what the user writes begins a new way: the one before was cut off and never ended.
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
                    bad = part.get("is_error") is True
                    self.end(step, at, bad)
                    if not bad and as_dict(entry.get("toolUseResult")).get("type") == "create":
                        step.update(more=step["lines"])

    @staticmethod
    def _model(name):
        """Claude Code writes `<synthetic>` where no model spoke."""
        return model_name(name) if isinstance(name, str) and name.startswith("claude-") else ""

    def _begin(self, tool, name, given, at):
        if tool.endswith(LISTS):
            self._listed(given, at)
        elif not tool.endswith(KEEPS):
            does, what = _step(tool, given)
            more, less = _changed(given) if does == "edit" else (0, 0)
            step = self.begin(does, what, at, more, less, name if isinstance(name, str) else None)
            step.update(lines=len(lines_of(given.get("content"))))

    def _listed(self, given, at):
        """Follow the list Claude keeps, and how long it was at each of its stages."""
        items = given.get("items", given.get("todos"))
        if isinstance(items, list):
            self.listed([(name_of(item.get("content")), item.get("status")) for item in items if isinstance(item, dict)], at)
        else:
            self._moved(given)
            self.timed(at)

    def _moved(self, given):
        """Go one step further in the list, or to steps named by their places, from 1 on."""
        done = given.get("done") if isinstance(given.get("done"), list) else []
        start = given.get("start")
        if given.get("advance") is True:
            done = [at for at, stage in enumerate(self.plan, 1) if stage["status"] == DOING]
            start = next((at for at, stage in enumerate(self.plan, 1) if stage["status"] == AHEAD), None)
        for at, stage in enumerate(self.plan, 1):
            stage["status"] = DONE if at in done else DOING if at == start else stage["status"]
