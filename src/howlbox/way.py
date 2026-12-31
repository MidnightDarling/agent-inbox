"""The way an agent went from what the user wrote to its answer, in the shape the page draws. It is the same for every app.

What is taken from an app's records, and what never is, stands in the module that reads them: `claude_steps.py`, `gpt_steps.py`,
`antigravity_steps.py`, `hermes_steps.py`, `muse_steps.py` and `grok_steps.py`.
"""
import re

from feeds import clean
from links import without_links

# How many steps are handed on when the agent wrote no list of its own, and how many of the step it is at.
SHOWN, DEEDS = 5, 3
# The most characters of a name or a description, and the most lines of a change that are compared.
WORDS, LINES = 120, 2000
DONE, DOING, AHEAD = "completed", "in_progress", "pending"
# A conversation in which nothing was done for QUIET seconds is not said to be at work: its app may have been closed. Thinking
# and writing a long file leave no line either, and in one way of Claude's of seven that takes longer than two minutes.
# While a step is under way it is waited for longer (LONG), because a build can take its time, and a question to the user is held
# for a day: people come back to one after hours.
QUIET, LONG, DAY = 600, 900, 86400


def as_dict(value):
    return value if isinstance(value, dict) else {}


def name_of(value):
    return clean(value, WORDS) if isinstance(value, str) else ""


def file_name(path):
    """The name of a file without the folders it is in."""
    return name_of(re.split(r"[\\/]", path)[-1]) if isinstance(path, str) else ""


def lines_of(value):
    return value.splitlines()[:LINES] if isinstance(value, str) else []


# What an agent thinks, where an app left it among its words: marked off, cut off before its end, or without its beginning.
THOUGHTS = re.compile(r"(?is)<(think|thinking|reasoning)\b[^>]*>.*?(?:</\1\s*>|\Z)|\A.*</(?:think|thinking|reasoning)\s*>")
# Where a sentence ends: not after a number, nor after a single letter, as in "e.g." or "z. B.".
SENTENCE = re.compile(r"(?<=[\u3002\uff01\uff1f])|(?<=[^\d\s][.!?])(?<!\b\w\.)\s")


def first_words(text):
    """The first sentence of what an agent said on the way, without its marks, its thoughts and any web address."""
    said = THOUGHTS.sub("", text) if isinstance(text, str) else ""
    line = next((words for part in said.splitlines() if (words := clean(without_links(part), len(part)).strip(" *_#>-"))), "")
    # The number of an entry is none of its words.
    line = re.sub(r"^\d{1,2}[.)]\s+", "", line)
    return name_of(SENTENCE.split(line, maxsplit=1)[0].rstrip(".:\u3002\uff1a"))


def model_name(name):
    """A model's name as people say it: claude-opus-5-6 is Opus 5.6, gpt-6.3-astra is GPT-6.3 Astra. Any other is left as its app has it."""
    if not isinstance(name, str):
        return ""
    name = re.split(r"[\\/]", name)[-1]
    if name.startswith("claude-"):
        if said := re.match(r"claude-([a-z]+)-(\d+)(?:[-.](\d{1,2}))?(?!\d)", name):
            return said[1].capitalize() + " " + ".".join(filter(None, said.groups()[1:]))
    if said := re.fullmatch(r"gpt-([\d.]+)((?:-[a-z]+)*)", name):
        return " ".join([f"GPT-{said[1]}", *(word.capitalize() for word in said[2].split("-") if word)])
    if said := re.fullmatch(r"gemini-([\d.]+)((?:-[a-z]+)*)", name):
        return " ".join(["Gemini", said[1], *(word.capitalize() for word in said[2].split("-") if word)])
    return name_of(name)


# Only fixed names can reach the page, never a command fragment, option, search or argument.
PROGRAMS = {"python": "Python", "python3": "Python", "node": "Node.js", "git": "Git", "gh": "GitHub CLI",
            "npm": "npm", "pnpm": "pnpm", "pytest": "pytest", "rg": "ripgrep", "ls": "ls", "cat": "cat",
            "sed": "sed", "find": "find", "grep": "grep", "unzip": "unzip", "curl": "curl"}


def program_name(command):
    """A fixed label for a recognized program, with no text from the command or its arguments."""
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


def _took(steps):
    """How long steps took. What was done at the same time is counted once."""
    took = until = 0
    for begin, end in sorted(span for step in steps for span in step["spans"]):
        took, until = took + max(0, end - max(begin, until)), max(until, end)
    return took


def _merged(run):
    """Steps of one kind as one step."""
    whats = {step["what"] for step in run}
    group = {**run[-1], **{name: sum(step[name] for step in run) for name in ("count", "more", "less")}, "what": whats.pop() if len(whats) == 1 else "",
             "spans": [span for step in run for span in step["spans"]], "bad": all(step["bad"] for step in run)}
    return {**group, "took": _took([group])}


def _grouped(steps):
    """Steps of one kind that follow each other as one, which failed only if all of them did. A command that says what it is for
    stays by itself."""
    runs = []
    for step in steps:
        last = runs[-1][-1] if runs else None
        if (last and last["does"] == step["does"] and "exitCode" not in step and "exitCode" not in last
                and last.get("termination") == step.get("termination")
                and (step["does"] not in ("run", "ask") or last["what"] == step["what"] == "")):
            runs[-1].append(step)
        else:
            runs.append([step])
    return [_merged(run) for run in runs]


def _public(step):
    """Only the fields that describe an action. Its internal key and any task identifiers stay here."""
    fields = {key: step[key] for key in ("does", "what", "count", "more", "less", "bad")}
    for key in ("termination", "exitCode"):
        if key in step:
            fields[key] = step[key]
    return fields


def stage_of(kind, said, count, took, steps):
    """A stage that has words of its own. What is done in the one the agent is at is told beneath it."""
    return {"kind": kind, "said": said, "does": "", "what": "", "count": count, "more": 0, "less": 0, "bad": False, "took": took,
            "deeds": _grouped(steps)[-DEEDS:] if kind == "here" else []}


def way_of(stages, began, ended=None):
    """The way that these stages make, where an app tells of no steps: only what the agent said, or that it is at work."""
    return {"model": "", "began": began, "ended": ended, "took": None if ended is None else max(0, ended - began), "calls": 0, "plan": ended is not None,
            "earlier": 0, "waits": False, "stages": stages}


class Way:
    """What an agent has done since its last answer. Each app's own way (`take`) makes this out of its records."""

    def __init__(self):
        self.steps, self.plan, self.out = [], [], {}
        # What it said to the user on the way, each with when that was and the steps that were begun after it.
        self.words = []
        self.model, self.began, self.last = "", None, None

    def begin(self, does, what, at, more=0, less=0, key=None, count=1):
        """A step was begun, or as many as its app only gives the `count` of. `key` names it until it has ended."""
        step = {"does": does, "what": what, "count": count, "more": more, "less": less, "at": at, "spans": [], "bad": False}
        self.steps.append(step)
        if key is not None:
            self.out[key] = step
        doing = next((stage for stage in self.plan if stage["status"] == DOING), None)
        if doing:
            doing["steps"].append(step)
        after = next((one for one in reversed(self.words) if one["at"] <= at), None)
        if after:
            after["steps"].append(step)
        return step

    @staticmethod
    def end(step, at, bad=False):
        """A step has ended. One that failed changed nothing."""
        step.update(spans=[(step["at"], max(step["at"], at))], bad=bad)
        if bad:
            step.update(more=0, less=0)

    def listed(self, said, at):
        """Take in the agent's own list: for each entry its words and how far it is."""
        before = {stage["said"]: stage for stage in self.plan}
        self.plan = [{"steps": [], "since": None, "took": 0, **before.get(words, {}), "said": words, "status": status if status in (DONE, DOING) else AHEAD}
                     for words, status in said if words]
        self.timed(at)

    def spoke(self, text, at):
        """Take in what the agent said to the user on the way."""
        said = first_words(text)
        if said:
            self.words.append({"said": said, "at": at, "steps": []})

    def timed(self, at):
        """Keep how long it was at each stage of its list. Thinking and writing count: no step tells of them."""
        for stage in self.plan:
            if stage["status"] != DOING and stage["since"] is not None:
                stage.update(took=stage["took"] + at - stage["since"], since=None)
            elif stage["status"] == DOING and stage["since"] is None:
                stage["since"] = at

    def waits(self):
        """Whether it has asked the user something and has no answer yet."""
        return any(step["does"] == "wait" for step in self.out.values())

    def patience(self):
        """For how many seconds without a word it is still said to be at work."""
        return DAY if self.waits() else LONG if self.out else QUIET

    def _spoken(self, ended):
        """The stages of an agent that wrote no list of its own: its words, and under them what it did. Those after which nothing was
        done are left out, but for the last while it goes on. An agent that talks as it works would fill the panel: the steps of all
        but the last few are only counted."""
        told = [one for one in self.words if one["steps"] or one is self.words[-1] and not ended]
        count = lambda one: sum(step["count"] for step in one["steps"])
        until = [one["at"] for one in told[1:]] + [self.last]
        stages = [stage_of("past" if ended or one is not told[-1] else "here", one["said"], count(one), max(0, end - one["at"]) if ended or one is not told[-1] else 0, one["steps"])
                  for one, end in zip(told, until)][-SHOWN:]
        return sum(step["count"] for step in self.steps) - sum(stage["count"] for stage in stages), stages

    def _stages(self, ended):
        if not self.plan and any(one["steps"] for one in self.words):
            return self._spoken(ended)
        if not self.plan:
            groups = _grouped(self.steps)
            kinds = ["past"] * (len(groups) - 1) + ["past" if ended else "here"]
            return max(0, sum(group["count"] for group in groups[:-SHOWN])), [
                {**group, "kind": kind, "said": "", "deeds": []} for group, kind in zip(groups, kinds)][-SHOWN:]
        kinds = [{DONE: "past", DOING: "past" if ended else "here"}.get(stage["status"], "ahead") for stage in self.plan]
        if not ended and "here" not in kinds:
            # Between two steps of its list it is still at the last one, or not yet at the first.
            kinds[max((at for at, kind in enumerate(kinds) if kind == "past"), default=0)] = "here"
        return 0, [stage_of(kind, stage["said"], sum(step["count"] for step in stage["steps"]),
                          stage["took"] + (self.last - stage["since"] if ended and stage["since"] is not None else 0), stage["steps"])
                   for stage, kind in zip(self.plan, kinds)]

    def told(self, ended=None):
        """The way in the shape the page draws, or None when there were no steps. `ended` is when the answer came."""
        if not self.steps:
            return None
        earlier, stages = self._stages(ended is not None)
        return {"model": self.model, "began": self.began, "ended": ended, "took": None if ended is None else max(0, ended - self.began),
                "calls": sum(step["count"] for step in self.steps), "plan": bool(self.plan or self.words), "earlier": earlier, "waits": ended is None and self.waits(),
                "stages": [{**_public(stage), "kind": stage["kind"], "said": stage["said"], "took": stage["took"],
                            "deeds": [{**_public(deed), "took": deed["took"]} for deed in stage["deeds"]]} for stage in stages]}


class ToolWay(Way):
    """Individual actions while GPT, Antigravity or a Hermes agent is working. Finished replies keep the shared, grouped view."""

    pending = ()

    def listed(self, said, at):
        # Only actions begun since leaving an active stage belong to the gap before the next one.
        if not self.plan or any(s["status"] == DOING for s in self.plan):
            self._gap = len(self.steps)
        super().listed(said, at)

    def _tool(self, step):
        return {**_public(step), "what": step.get("label", step["what"]), "took": _took([step]), "running": step.get("key") in self.out}

    def told(self, ended=None):
        if ended is not None or not (self.steps or self.pending):
            return super().told(ended)
        tools = [self._tool(step) for step in self.steps]
        # A call from the log is a temporary sign of life. Only the database counts GPT's actions.
        pending = [{"does": "use", "what": name, "count": 1, "running": True} for _, name in self.pending]
        tools.extend(pending)
        current = next((s for s in self.plan if s["status"] == DOING), None)
        if self.plan:
            earlier, stages = self._stages(False)
        elif self.words:
            earlier, stages = self._spoken(False)
            current = self.words[-1]
            pending = [tool for (at, _), tool in zip(self.pending, pending) if at >= current["at"]]
        else:
            earlier, stages = 0, []
        if current:
            recent = [self._tool(step) for step in current["steps"][-DEEDS:]]
            recent.extend(pending)
            here = next(stage for stage in stages if stage["kind"] == "here")
        elif self.plan and self._gap == len(self.steps):
            # A last plan update can precede the answer. Keep the ring on the plan without replaying old actions.
            here = next(stage for stage in stages if stage["kind"] == "here")
            recent = []
        else:
            # Between plan entries there can still be actions. Give them a neutral heading of their own.
            for stage, entry in zip(stages, self.plan):
                stage.update(kind="past" if entry["status"] == DONE else "ahead", deeds=[])
            here = {**stage_of("here", "", 0, 0, []), "does": "work"}
            stages.insert(next((i for i, s in enumerate(stages) if s["kind"] == "ahead"), len(stages)), here)
            recent = tools[self._gap:] if self.plan else tools
        here["deeds"] = recent[-DEEDS:]
        return {**way_of(stages, self.began), "model": self.model, "calls": len(self.steps), "tools": tools,
                "earlier": earlier, "plan": bool(self.plan or self.words), "waits": self.waits()}


def at_work(app, thread, title, way, session=None):
    """One at work as the page is told of it, or None where it has done nothing yet. `session` names it where `thread` is a link of its app's."""
    work = way.told()
    return work and {"id": "live:" + (session or thread), "app": app, "thread": thread, "title": title, "at": way.last, "work": work}
