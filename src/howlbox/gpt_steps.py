"""What GPT did on its way to a reply, and what it is doing now.

Codex keeps every step of a turn in its database as soon as the step has ended. From a step only these are taken: what kind it
was, the name of the file or of the tool, how many lines a change added and took away, when it began and ended, and whether it
failed; of what GPT says to the user on the way the first sentence; and from the conversation's log the model and the names
of tools awaiting a result (questions.py follows the log already). A command, a result, a search, an address and what GPT
thinks are never handed on. Nothing is kept: the steps behind a reply are read when somebody opens that reply, and who is at
work now is held in memory.
"""
import json
import re
import time

import feeds
from feeds import clean, db
from questions import session_path
from way import ToolWay, as_dict, at_work, file_name, lines_of, model_name, name_of

APP = "gpt"
# After how many seconds without a finished step a turn is no longer said to be at work. A step is written down only once it has
# ended, and Codex itself says that the turn is under way. In 40 days nothing ended for over 15 minutes 20 times in turns of the
# user's; 15 of them went on, one after 173 minutes. But a turn in which Codex was closed is never ended there, so there is a limit.
PAUSE = 3 * 3600
# Within how many lines of its log a turn says which model takes it, and the longest line that is read for it.
OPENING, LINE = 40, 1024 * 1024
# The kinds of a step that are looked into. Of all others only the time is taken.
SAYS = "agentMessage"
TOLD = (SAYS, "commandExecution", "fileChange", "mcpToolCall", "dynamicToolCall", "collabAgentToolCall", "webSearch", "imageView")
STEPS = f"""select rollout_ordinal, item_type, started_at_ms / 1000.0, completed_at_ms / 1000.0,
    case when item_type in ({", ".join(f"'{kind}'" for kind in TOLD)}) then item_json end
    from thread_items where thread_id=? and turn_id=? and rollout_ordinal>? order by rollout_ordinal"""


def _command(item):
    """What a command does. Codex says of each part of it whether it reads, searches or does something else."""
    actions = [as_dict(action) for action in item["commandActions"]] if isinstance(item.get("commandActions"), list) else []
    kinds = {str(action.get("type")) for action in actions}
    if kinds == {"read"}:
        names = {file_name(action.get("name")) for action in actions}
        return "read", names.pop() if len(names) == 1 else ""
    return ("look" if kinds and kinds <= {"search", "listFiles"} else "run"), ""


# Only fixed names can reach the page, never a command fragment, option, search or argument.
PROGRAMS = {"python": "Python", "python3": "Python", "node": "Node.js", "git": "Git", "gh": "GitHub CLI",
            "npm": "npm", "pnpm": "pnpm", "pytest": "pytest", "rg": "ripgrep", "ls": "ls", "cat": "cat",
            "sed": "sed", "find": "find", "grep": "grep", "unzip": "unzip", "curl": "curl"}


def _program(item):
    """A known program at the start of an otherwise unnamed command."""
    actions = item.get("commandActions")
    if not isinstance(actions, list) or not actions:
        return ""
    command = as_dict(actions[0]).get("command")
    if not isinstance(command, str):
        return ""
    # Pass simple environment assignments and exports. Stop at the first program, even if we do not know it.
    command = command[:1024].lstrip()
    while prefix := re.match(r"(?:export[ \t]+[A-Za-z_]\w*|(?:export[ \t]+)?[A-Za-z_]\w*=[^\s;|&`$]+)\s+", command):
        command = command[prefix.end():]
    if capture := re.match(r'[A-Za-z_]\w*="?\$\(\s*', command):
        command = command[capture.end():]
        if re.search(r"(?:^|\s)python3?\s+(?:-B\s+)?-\s+<<", command.partition("\n")[0]):
            return "Python"
    words = command.split(None, 2)
    if not words:
        return ""
    program = PROGRAMS.get(words[0], "")
    if program == "Git" and len(words) > 1 and words[1] in ("status", "diff", "log", "show", "fetch", "add", "commit", "push", "switch"):
        return f"Git · {words[1]}"
    if program == "Python" and re.match(r"\s*python3?\s+(?:-B\s+)?-m\s+unittest(?:\s|$)", command):
        return "Python · unittest"
    return program


def _changed(change):
    """How many lines a change added and took away. That of a new file, or of one that was deleted, is all that is in it."""
    kind, lines = as_dict(change.get("kind")).get("type"), lines_of(change.get("diff"))
    if kind in ("add", "delete"):
        return (len(lines), 0) if kind == "add" else (0, len(lines))
    return sum(line.startswith("+") for line in lines), sum(line.startswith("-") for line in lines)


def _does(item):
    """The steps in one item: what each does, with what, and how many lines it added and took away."""
    kind = item.get("type")
    if kind == "commandExecution":
        return [(*_command(item), 0, 0)]
    if kind == "fileChange":
        changes = [change for change in item["changes"] if isinstance(change, dict)] if isinstance(item.get("changes"), list) else []
        return [("edit", file_name(change.get("path")), *_changed(change)) for change in changes]
    if kind in ("webSearch", "imageView", "collabAgentToolCall"):
        return [{"webSearch": ("web", ""), "imageView": ("read", file_name(item.get("path"))), "collabAgentToolCall": ("ask", "")}[kind] + (0, 0)]
    tool = item.get("tool") if isinstance(item.get("tool"), str) else ""
    if re.search("browser|chrome", f"{item.get('server')} {tool}", re.I):
        return [("web", "", 0, 0)]
    return [("use", name_of(re.split(r"\.|__", tool)[-1].replace("_", " ")), 0, 0)]


# The turns under way, each the newest of its conversation: one in which Codex was closed gives way to what came after it.
CURRENT = """select thread_id, turn_id, started_at, rollout_byte_offset from thread_turns as this where status='inProgress' and started_at is not null
    and not exists (select 1 from thread_turns as later where later.thread_id=this.thread_id
      and (later.started_at, later.rollout_ordinal) > (this.started_at, this.rollout_ordinal))"""


# When the last step of a turn had ended.
LAST = "select max(completed_at_ms) / 1000.0 from thread_items where thread_id=? and turn_id=?"


class Turn(ToolWay):
    """What was done in one turn, item by item."""

    def __init__(self, began):
        super().__init__()
        self.began, self.read = began, -1

    def follow(self, history, thread, turn):
        """Take in what was done since the last look."""
        for place, kind, begun, ended, item in history.execute(STEPS, (thread, turn, self.read)):
            self.read = place
            if not isinstance(ended, float):
                continue
            self.last = max(self.last or 0, ended)
            try:
                item = json.loads(item) if item else None
            except (ValueError, RecursionError):
                continue
            if kind == SAYS:
                # Its answer is no word on the way.
                if as_dict(item).get("phase") == "commentary":
                    self.spoke(item.get("text"), ended)
                continue
            for does in _does(item) if isinstance(item, dict) else ():
                step = self.begin(does[0], does[1], begun if isinstance(begun, float) else ended, *does[2:])
                if does[0] == "run":
                    step["label"] = _program(item)
                self.end(step, ended, item.get("status") in ("failed", "declined"))
        return self


def _model(thread, turn, path, offset):
    """The model that took a turn, as the turn says itself at its beginning in the conversation's log. Nothing where it does not."""
    file = session_path(feeds.CODEX / "sessions", path, thread)
    if file is None or not isinstance(offset, int) or offset < 0:
        return ""
    try:
        with file.open("rb") as log:
            log.seek(offset)
            for _ in range(OPENING):
                line = log.readline(LINE)
                if b'"turn_context"' not in line:
                    continue
                entry = json.loads(line)
                given = as_dict(as_dict(entry).get("payload"))
                if as_dict(entry).get("type") == "turn_context" and given.get("turn_id", turn) == turn:
                    return model_name(given.get("model"))
    except (OSError, ValueError, RecursionError):
        pass
    return ""


def behind(key):
    """The steps behind a stored reply of GPT, by its key. None where there were none."""
    named = re.fullmatch(r"g:([\w-]{1,200})", key)
    if not named:
        return None
    with db(feeds.CODEX / "thread_history_1.sqlite") as history, db(feeds.CODEX / "state_5.sqlite") as state:
        row = history.execute("select thread_id, started_at, completed_at, rollout_byte_offset from thread_turns where turn_id=?", (named[1],)).fetchone()
        if not row or row[1] is None:
            return None
        thread, began, ended, offset = row
        way = Turn(began).follow(history, thread, named[1])
        if not way.steps:
            return None
        path = state.execute("select rollout_path from threads where id=?", (thread,)).fetchone()
    way.model = _model(thread, named[1], path and path[0], offset)
    return way.told(ended=way.last if ended is None else ended)


class Working:
    """The conversations in which GPT is at work. Each look reads only what was added since the one before."""

    def __init__(self, clock=time.time):
        self._clock, self._turns = clock, {}

    def look(self, asking=(), tools=None):
        """Who is at work now, the one that did something last first. A turn in `asking` waits for the user's choice, and its question
        stands in the inbox already."""
        now, known, found = self._clock(), {}, []
        with db(feeds.CODEX / "thread_history_1.sqlite") as history, db(feeds.CODEX / "state_5.sqlite") as state:
            current = history.execute(CURRENT).fetchall()
            for thread, turn, began, offset in current:
                # A helper of another conversation has a source of its own, and is no conversation of the user's: see feeds.gpt.
                row = state.execute("""select coalesce(nullif(name,''),substr(title,1,96)), model, rollout_path from threads
                    where id=? and archived=0 and source not like '{%'""", (thread,)).fetchone()
                if not row:
                    continue
                way = self._turns.get((thread, turn))
                pending = (tools or {}).get((thread, turn), ())
                if way is None and not pending and now - (history.execute(LAST, (thread, turn)).fetchone()[0] or 0) > PAUSE:
                    continue  # It was left, and may be long.
                known[thread, turn] = way = (way or Turn(began)).follow(history, thread, turn)
                way.pending = [(at, name_of(re.split(r"\.|__", name)[-1].replace("_", " "))) for at, name in pending if now - at <= PAUSE]
                if way.pending:
                    way.last = max(way.last or 0, way.pending[-1][0])
                if turn in asking or not (way.steps or way.pending) or now - way.last > PAUSE:
                    continue
                way.model = way.model or _model(thread, turn, row[2], offset) or model_name(row[1])
                found.append(at_work(APP, thread, clean(row[0], 96), way))
        self._turns = known
        return sorted(found, key=lambda one: -one["at"])
