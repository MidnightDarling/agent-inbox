"""Grok Build desktop (Cursor). Read only indexed conversation headers and the matching bubbles.

The selected model belongs to a user turn. A default or automatic selection says nothing about the model that served it.
A subagent's own result supersedes its untimed mirror in the parent. Only the parent's final text can become a reply.
"""
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import json
import logging
import re
import time

import feeds
import system
from app_database import db
from way import DAY, SHOWN, ToolWay, at_work, model_name, stage_of, way_of

APP = feeds.NAMES.index("Grok Build")
RECORD = system.client_data() / "Cursor/User/globalStorage/state.vscdb"
THREAD = "build:"
KEY = re.compile(f"b:({feeds.UUID}):[0-9a-f]{{32}}")
# Cursor's conversation document also holds private state. Select just the fields needed, never the whole value.
CHATS = """select h.composerId, json_extract(d.value,'$.name'), json_extract(d.value,'$.status'),
    json_extract(d.value,'$.modelConfig.modelName'), json_extract(d.value,'$.headerLog.chunkCount'),
    json_extract(d.value,'$.fullConversationHeadersOnly'), json_extract(d.value,'$.subagentInfo.parentComposerId'),
    json_extract(d.value,'$.subagentInfo.toolCallId'), json_extract(d.value,'$.subagentInfo.toolCallIdHistory'),
    json_extract(d.value,'$.unfinishedRunAt')
    from composerHeaders h join cursorDiskKV d on d.key='composerData:'||h.composerId
    where h.isArchived=0 and json_valid(d.value) and not coalesce(json_extract(d.value,'$.isDraft'),0)
    and not coalesce(json_extract(d.value,'$.isArchived'),0) and (h.isSubagent=0 or json_type(d.value,'$.subagentInfo')='object')"""
# Use header order, not key order. A bubble id can contain colons, slashes and newlines. Do not parse it or send it to the page.
ROWS = """select json_extract(b.value,'$.bubbleId'),json_extract(b.value,'$.type'),json_extract(b.value,'$.startedAtMs'),
    json_extract(b.value,'$.completedAtMs'),json_extract(b.value,'$.createdAt'),json_extract(b.value,'$.turnDurationMs'),
    json_extract(b.value,'$.modelInfo.modelName'),json_extract(b.value,'$.toolFormerData.toolCallId'),
    json_extract(b.value,'$.toolFormerData.name'),json_extract(b.value,'$.toolFormerData.status'),
    case when ?3 and json_extract(b.value,'$.type')=2 and json_type(b.value,'$.turnDurationMs') in ('integer','real')
          and json_extract(b.value,'$.toolFormerData') is null then substr(json_extract(b.value,'$.text'),1,2000) end
    from json_each(?1) j join cursorDiskKV b on b.key='bubbleId:'||?2||':'||json_extract(j.value,'$.bubbleId')
    where j.type='object' and json_valid(b.value) order by j.key"""
ACTIONS = {"read_file": "Read", "read_file_v2": "Read", "run_terminal_command_v2": "Terminal", "run_terminal_cmd": "Terminal",
           "web_search": "Search", "web_fetch": "Fetch", "task_v2": "Delegate", "glob_file_search": "Find", "list_dir_v2": "List",
           "edit_file_v2": "Edit", "write_file": "Write", "apply_patch": "Edit"}
TERMINAL = {"completed", "cancelled", "canceled", "error", "failed"}
_warned = set()


def _incomplete(cid):
    if cid not in _warned:
        _warned.add(cid)
        logging.warning("Grok Build: incomplete conversation index. Will retry it separately.")


def _seconds(ms):
    return ms / 1000 if type(ms) in (int, float) and 0 < ms < 1e14 else None


def _array(raw):
    items = json.loads(raw) if isinstance(raw, str) else []
    return items if isinstance(items, list) else []


@dataclass
class Chat:
    cid: str
    title: str
    status: str
    model: str
    chunks: int
    inline: str
    parent: str
    trigger: str
    history: str
    unfinished: int

    def running(self):
        # A local editor saves generating as aborted for crash recovery. Its unfinishedRunAt distinguishes
        # this from a real stop. A finished turn or a stale last action still ends the live row.
        return self.status == "generating" or (self.status == "aborted" and _seconds(self.unfinished) is not None)

    def rows(self, c, replies=False):
        """Check the whole index before handing out even the first bubble. None means retry this conversation."""
        if self.chunks:
            if type(self.chunks) is not int or not 0 < self.chunks <= 999999:
                return _incomplete(self.cid)
            prefix = f"composerConvHeaders:{self.cid}:"
            blocks = c.execute("""select key,value from cursorDiskKV where key>=? and key<?
                and case when json_valid(value) then json_type(value)='array' end order by key""",
                (prefix, f"{prefix}{self.chunks:06}")).fetchall()
            if len(blocks) != self.chunks or any(k != f"{prefix}{i:06}" for i, (k, _) in enumerate(blocks)):
                return _incomplete(self.cid)
        else:
            blocks = [(None, self.inline or "[]")]
        return (Bubble(*r) for _, block in blocks for r in c.execute(ROWS, (block, self.cid, replies))
                if isinstance(r[0], str) and r[0])


@dataclass
class Bubble:
    bid: str
    role: int
    start: int
    end: int
    created: str
    duration: int
    model: str
    ref: str
    tool: str
    status: str
    text: str

    def at(self):
        if started := _seconds(self.start):
            return started
        try:
            return feeds.stamp(self.created)
        except (ValueError, TypeError, OverflowError, OSError):
            return None

    def key(self, cid):
        return f"b:{cid}:" + hashlib.blake2s(self.bid.encode(), digest_size=16).hexdigest()

    def final(self):
        return self.role == 2 and not self.ref and type(self.duration) in (int, float) and self.duration >= 0

    def finished(self, prompt):
        """The editor can leave the last text bubble open but put the whole turn's duration on it."""
        if ended := _seconds(self.end):
            return ended
        start = self.at()
        if prompt is None:
            return start
        return max(start or prompt, prompt + self.duration / 1000)


def _chats(c, since=0, cid=None, retry=()):
    query = CHATS + (" and h.composerId=?" if cid else
                     " and (h.recency>=? or h.isSubagent=1 or h.composerId in (select value from json_each(?)))")
    args = (cid,) if cid else (int(since * 1000), json.dumps(list(retry)))
    for row in c.execute(query, args):
        if isinstance(row[0], str) and re.fullmatch(feeds.UUID, row[0]):
            yield Chat(*row)


def _title(chat):
    return feeds.clean(chat.title, 96) if isinstance(chat.title, str) and chat.title.strip() else "Grok Build"


def scan(since, held=None):
    with db(RECORD) as c:
        c.execute("begin")
        retry = held or {}
        for chat in _chats(c, since - DAY, retry=retry):
            if chat.parent:
                continue
            start = min(since, retry.get(chat.cid, since))
            rows = chat.rows(c, replies=True)
            if rows is None:
                if held is not None:
                    yield feeds.Missed(chat.cid, start)
                continue
            prompt = None
            for row in rows:
                if row.role == 1:
                    prompt = row.at()
                elif row.final():
                    at = row.finished(prompt)
                    prompt = None
                    if at and at >= start and isinstance(row.text, str) and (body := feeds.clean(row.text)):
                        yield feeds.Note(APP, row.key(chat.cid), THREAD + chat.cid, _title(chat), body, at)
            if chat.cid in retry:
                yield feeds.Gone(chat.cid)


def _mark():
    return tuple((s.st_mtime_ns, s.st_size) for path in (RECORD, RECORD.with_name(RECORD.name + "-wal"))
                 if path.is_file() and (s := path.stat()))


class Reader:
    def __init__(self):
        self.mark = self.since = None

    def scan(self, since, held):
        mark = _mark()
        if self.mark != mark or since < self.since:
            yield from scan(since, held)
            self.mark, self.since = mark, since

    scan.parts = True


def viewed(groups):
    with db(RECORD) as c:
        for target, notes in groups.items():
            if not target.startswith(THREAD):
                continue
            row = c.execute("select json_extract(value,'$.lastReadAtMs') from cursorDiskKV where key=?",
                            ("composerData:" + target[len(THREAD):],)).fetchone()
            seen = _seconds(row[0]) if row else None
            if seen and seen <= time.time():
                yield from (key for key, at in notes if at <= seen)


def _children(chats):
    by_parent = defaultdict(list)
    for child in chats:
        if child.parent:
            by_parent[child.parent].append(child)
    return by_parent


def _turns(rows):
    turn = []
    for row in rows:
        if row.role == 1:
            turn = [row]
        elif row.final():
            if turn:
                yield turn, row
            turn = []
        else:
            turn.append(row)
    if turn:
        yield turn, None


def _calls(c, chat, rows, children, visited):
    # Match the child to the call that launched it, never just to a title or a time. Resumed tasks can have several launches.
    calls = {r.ref: r for r in rows if isinstance(r.ref, str) and r.ref}
    for child in children[chat.cid]:
        if child.cid in visited:
            continue
        triggers = [t for t in [*_array(child.history), child.trigger] if isinstance(t, str)]
        visited.add(child.cid)
        for turn, _ in _turns(child.rows(c) or ()):
            # A resumed child may keep the original launch id. Its mirrors identify the later turn.
            launched = any(t in calls and calls[t].at() and turn[0].at()
                           and calls[t].at() <= turn[0].at() <= (_seconds(calls[t].end) or float("inf")) for t in triggers)
            if not launched and not any(item.ref in calls for item in turn):
                continue
            for ref, step in _calls(c, child, turn, children, visited).items():
                if ref not in calls or not calls[ref].start:
                    calls[ref] = step
    return calls


def _badge(model):
    """Only the parent prompt's explicit choice. A session default or a routed answer is not a selection."""
    if not isinstance(model, str):
        return None
    name = model.strip().lower()
    named = re.fullmatch(r"(?:(?:anthropic|openai|google|xai|moonshotai|zai|z-ai|deepseek|cursor)/)?"
                         r"(claude|gpt|codex|o[134]|gemini|grok|glm|kimi|deepseek|muse|composer)(?:[-._ :][\w.+: -]+)?", name)
    if not named:
        return None
    family = named[1]
    return "gpt" if family in ("codex", "o1", "o3", "o4") else family


class Steps(ToolWay):
    def told(self, ended=None):
        if self.steps:
            work = super().told(ended)
        else:
            # A prompt can be running before the first tool. Never invent a call for it.
            here = {**stage_of("here", "", 0, 0, []), "does": "work"}
            work = {**way_of([here] if ended is None else [], self.began, ended), "model": self.model}
        return {**work, "badge": self.badge} if self.badge else work

    def summary(self, ended):
        # Build supplies labels even for consecutive tools of one kind. Keep those labels on finished replies too.
        if not self.steps:
            return self.told(ended) if self.model else None
        tools = [{**self._tool(step), "running": False} for step in self.steps]
        stages = [{**tool, "said": "", "kind": "past", "deeds": []} for tool in tools[-SHOWN:]]
        return {**self.told(ended), "tools": tools if len(tools) > SHOWN else [], "stages": stages,
                "earlier": max(0, len(tools) - SHOWN)}


def _steps(c, chat, rows, children, current):
    way = Steps()
    way.began = rows[0].at()
    prompt = rows[0].model if rows[0].role == 1 else None
    way.badge = _badge(prompt)
    selected = prompt or (chat.model if current else None)
    way.model = {"auto": "Auto", "auto-smart": "Auto", "default": "Default"}.get(selected, model_name(selected)) if isinstance(selected, str) else ""
    calls = _calls(c, chat, rows, children, {chat.cid})
    for row in sorted(calls.values(), key=lambda r: r.at() or 0):
        at = row.at()
        if not at or not isinstance(row.tool, str):
            continue
        if row.status == "cancelled" and not row.start and not row.end:
            continue  # Mirror without an execution. Never report it as an actual cancellation.
        label = row.tool.rsplit("__", 1)[-1].removesuffix("_v2").replace("_", " ")
        if not re.fullmatch(r"[\w. :\-]{1,120}", label):
            label = "MCP" if row.tool.startswith("mcp") else ""
        verb = ACTIONS.get(row.tool)
        action = way.begin("action" if verb else "use", verb or label, at, key=row.ref)
        action["key"] = row.ref
        end = _seconds(row.end)
        if end or row.status in TERMINAL:
            way.out.pop(row.ref)
            way.end(action, end or at, row.status in ("failed", "error"))
            if row.status in ("cancelled", "canceled"):
                action["termination"] = "canceled"
        way.last = max(way.last or at, end or at)
        way.began = way.began or at
    return way


def behind(key):
    match = KEY.fullmatch(key)
    if not match:
        return None
    with db(RECORD) as c:
        c.execute("begin")
        chat = next(_chats(c, cid=match[1]), None)
        if not chat or chat.parent:
            return None
        for rows, row in _turns(chat.rows(c) or ()):
            if row and row.key(chat.cid) == key:
                way = _steps(c, chat, rows, _children(_chats(c)), False)
                if way.began:
                    return way.summary(max(way.last or 0, row.finished(way.began)))
    return None


class Working:
    def __init__(self, clock=time.time):
        self.clock, self.mark, self.live = clock, None, []

    def look(self):
        now, mark = self.clock(), _mark()
        if mark != self.mark:
            live = []
            with db(RECORD) as c:
                c.execute("begin")
                chats = list(_chats(c, now - DAY))
                children = _children(chats)
                for chat in chats:
                    if chat.parent or not chat.running():
                        continue
                    for rows, answer in _turns(chat.rows(c) or ()):
                        if answer:
                            continue
                        way = _steps(c, chat, rows, children, True)
                        if way.steps or (rows[0].role == 1 and way.began):
                            way.last = way.last or way.began
                            live.append((at_work("build", THREAD + chat.cid, _title(chat), way), way.patience()))
            self.mark, self.live = mark, live
        return [item for item, patience in self.live if -60 <= now - item["at"] <= patience]
