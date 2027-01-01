"""Surface Codex questions in the regular GPT inbox, using read-only local files."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import re
import sqlite3
import time

from feeds import CODEX, QUESTION as PREFIX, UUID, Note, clean, db, stamp
from system import codex_foreground as foreground, visible_questions

ASYNC = "request_user_input_async"
SYNC = "request_user_input"
REPLY = "send_user_message_question_reply"
# A log in which nothing was written for this many seconds was left: Codex never ends a turn in which it was closed.
LEFT = 7 * 86400
# How the lines begin that Codex itself puts under the user's name, such as what it says of the folder.
OF_CODEX = ("<", "# AGENTS.md", "Warning: The maximum number of unified exec processes you can keep open is",
            "Warning: Your account was flagged for potentially high-risk cyber activity")
# A line written while GPT worked is put into the log when GPT next takes one in, which can be right after a question
# that the user had not seen yet. So a line reads only what was asked at least this many seconds before it.
SEEN = 5


def session_path(root, path, thread):
    """Only follow local session files belonging to the indexed thread."""
    if not isinstance(path, str) or not re.fullmatch(UUID, thread):
        return None
    if os.name == "nt":
        path = path.removeprefix("\\\\?\\")
        if path.startswith(("\\", "/")) or not re.match(r"^[a-zA-Z]:\\", path):
            return None
    file = Path(path)
    if not file.name.endswith("-" + thread + ".jsonl"):
        return None
    if not file.is_relative_to(root) or not file.resolve().is_relative_to(root.resolve()):
        return None
    return file


class Turn:
    def __init__(self, thread, turn, offset):
        self.thread = thread
        self.id = turn
        self.offset = offset
        self.started = False
        self.ended = False
        self.pending = {}
        self.tools = {}
        # The calls of the questions after which the user wrote something in the conversation, whatever it was.
        self.seen = set()

    def consume(self, event):
        p = event["payload"]
        kind = p.get("type")
        if event.get("type") == "event_msg":
            if kind == "task_started":
                self.started = p.get("turn_id") == self.id
                if not self.started:
                    self.ended = True
            if kind in ("task_complete", "turn_aborted") and p.get("turn_id", self.id) == self.id:
                self.ended = True
            if self.ended:
                self.pending.clear()
                self.tools.clear()
            return
        if not self.started or event.get("type") != "response_item":
            return
        call = p.get("call_id")
        if isinstance(call, str) and call:
            if kind in ("custom_tool_call_output", "function_call_output"):
                self.tools.pop(call, None)
            elif kind in ("custom_tool_call", "function_call"):
                name = p.get("name")
                if (isinstance(name, str) and name not in (ASYNC, SYNC) and re.fullmatch(r"[\w.-]{1,180}", name)
                        and p.get("status") not in ("failed", "cancelled")):
                    self.tools[call] = stamp(event["timestamp"]), name
        if kind == "function_call" and p.get("name") in (ASYNC, SYNC):
            if not isinstance(call, str) or not call or p.get("status") in ("failed", "cancelled"):
                return
            args = json.loads(p["arguments"])
            questions = args.get("questions")
            if not isinstance(questions, list):
                return
            titles = {}
            for index, item in enumerate(questions):
                if isinstance(item, dict):
                    text = item.get("title") or item.get("question")
                    if isinstance(text, str) and text.strip():
                        titles[index] = text.strip()
            if titles:
                self.pending[call] = (p["name"], stamp(event["timestamp"]), titles)
        elif kind == "function_call_output" and call in self.pending:
            # An asynchronous tool returns "accepted" when the UI opens.
            # It is not an answer. A synchronous tool returns after the decision.
            if self.pending[call][0] == SYNC:
                del self.pending[call]
            else:
                result = json.loads(p["output"])
                if isinstance(result, dict) and (result.get("accepted") is False or
                                                result.get("cancelled") or result.get("error")):
                    del self.pending[call]
        elif kind == "message" and p.get("role") == "user" and self.pending:
            for part in p.get("content", []):
                if part.get("type") != "input_text":
                    continue
                text = part["text"].strip()
                if not (text.startswith(f"<{REPLY}>") and text.endswith(f"</{REPLY}>")):
                    if text and not text.startswith(OF_CODEX):
                        # Whoever writes there has seen what was asked. Which question the words are about, or whether
                        # they answer any, they do not say, so each one still waits for its choice.
                        at = stamp(event["timestamp"])
                        self.seen.update(ref for ref, (name, asked, _) in self.pending.items() if name == ASYNC and at - asked >= SEEN)
                    continue
                for item in json.loads(text[len(REPLY)+2:-len(REPLY)-3]):
                    ident = json.loads(item["questionItemId"])
                    if not isinstance(ident, list) or len(ident) != 3 or ident[0] != ASYNC:
                        continue
                    _, ref, index = ident
                    if ref in self.pending and self.pending[ref][0] == ASYNC:
                        remaining = self.pending[ref][2]
                        remaining.pop(index, None)
                        if not remaining:
                            del self.pending[ref]

    def read(self, path):
        if self.ended:
            return
        with path.open("rb") as stream:
            stream.seek(self.offset)
            # Discard unrelated tool output without loading large attachments.
            while not self.ended:
                line = stream.readline(1024 * 1024)
                if not line:
                    break
                if not line.endswith(b"\n"):
                    head = line[:4096].partition(b'"output"')[0]
                    while len(line) == 1024 * 1024 and not line.endswith(b"\n"):
                        line = stream.readline(1024 * 1024)
                    if not line.endswith(b"\n"):
                        break  # retry a partially written event next poll
                    self.offset = stream.tell()
                    # Codex puts the call id before the output. Finish only that call without loading the attachment.
                    if self.tools:
                        self._large_result(head)
                    continue
                self.offset = stream.tell()
                if not any(tag in line for tag in (b'"event_msg"', b'"function_call"', b'"custom_tool_call"', b'"custom_tool_call_output"',
                                                   b'"function_call_output"', b'"input_text"')):
                    continue
                try:
                    self.consume(json.loads(line))
                except (ValueError, TypeError, AttributeError, KeyError, IndexError, OverflowError):
                    continue

    def _large_result(self, head):
        try:
            event = json.loads(head + b'"output":null}}')
            part = event["payload"]
            if event["type"] == "response_item" and part["type"] in ("custom_tool_call_output", "function_call_output"):
                self.tools.pop(part["call_id"], None)
        except (ValueError, TypeError, KeyError):
            return  # Not a result with a complete header.

    def key(self, call):
        return f"{PREFIX}{self.id}:{call}"

    def notes(self, title):
        for call, (_, at, questions) in self.pending.items():
            # One notification per dialog, even if it contains several choices.
            yield Note(0, self.key(call), self.thread, clean(title, 96), clean(" · ".join(questions.values())), at)


class Questions:
    def __init__(self):
        self.turns = {}
        self.viewer = Viewer()

    def waiting(self):
        """The turns in which GPT does nothing until the user has chosen. Asked the other way, it goes on meanwhile."""
        return {turn for (_, turn), known in self.turns.items() if not known.ended and any(name == SYNC for name, *_ in known.pending.values())}

    def tools(self):
        """Calls whose output has not arrived. Never pass their input, output or identifier to the panel."""
        return {key: list(turn.tools.values()) for key, turn in self.turns.items() if turn.tools}

    def unanswered(self):
        """The keys of the questions that the user has not answered yet by a choice, read or not, as of the last look."""
        return {note.key for turn in self.turns.values() for note in turn.notes("")}

    def poll(self, store, auto_read=True):
        try:
            return self._poll(store, auto_read)
        except (sqlite3.Error, OSError, ValueError, TypeError):
            # Older clients may lack rollout offsets. Do not affect final replies.
            return False

    def _poll(self, store, auto_read):
        with db(CODEX/"thread_history_1.sqlite") as history:
            current = history.execute("""SELECT thread_id,turn_id,rollout_byte_offset
                FROM thread_turns WHERE status='inProgress'""").fetchall()
            unread = dict(store.c.execute(
                "SELECT k,target FROM notes WHERE app=0 AND k LIKE 'q:%' AND unread=1"))
            ended = set()
            active = {(t, u) for t, u, _ in current}
            for key, thread in unread.items():
                turn = key.split(":", 2)[1]
                if (thread, turn) not in active:
                    row = history.execute("SELECT status FROM thread_turns WHERE thread_id=? AND turn_id=?",
                                          (thread, turn)).fetchone()
                    if row and row[0] in ("completed", "interrupted", "failed", "cancelled"):
                        ended.add(key)
        self.turns = {k: v for k, v in self.turns.items() if k in active}
        notes = {}
        seen = set()
        checked = set()
        if current:
            with db(CODEX/"state_5.sqlite") as state:
                for tid, turn, offset in current:
                    if not isinstance(offset, int) or offset < 0:
                        continue
                    row = state.execute("""SELECT coalesce(nullif(name,''),substr(title,1,96)),rollout_path
                        FROM threads WHERE id=? AND archived=0 AND source NOT LIKE '{%'""", (tid,)).fetchone()
                    if not row:
                        # Archived, for one. Nobody waits there any more.
                        self.turns.pop((tid, turn), None)
                        continue
                    try:
                        path = session_path(CODEX/"sessions", row[1], tid)
                        if not path or path.stat().st_mtime < time.time()-LEFT:
                            # Drop the stale in-memory cursor so a running panel and a fresh start agree. Keep the
                            # stored question.
                            self.turns.pop((tid, turn), None)
                            continue
                        cursor = self.turns.setdefault((tid, turn), Turn(tid, turn, offset))
                        cursor.read(path)
                    except FileNotFoundError:
                        self.turns.pop((tid, turn), None)
                        continue
                    except (OSError, ValueError, RuntimeError):
                        continue
                    if cursor.started or cursor.ended:
                        checked.add((tid, turn))
                        notes.update((n.key, n) for n in cursor.notes(row[0]))
                        seen.update(map(cursor.key, cursor.seen) if auto_read else ())
        for key, thread in unread.items():
            if key not in notes and (thread, key.split(":", 2)[1]) in checked:
                ended.add(key)
        ended.update(seen.intersection(unread))
        if auto_read:
            ended.update(self.viewer.check(notes, unread))
        changed = False
        with store.c:
            for n in notes.values():
                inserted = store.c.execute("INSERT OR IGNORE INTO notes VALUES (?,?,?,?,?,?,?)",
                                           (0, n.key, n.target, n.title, n.body, n.at, int(n.key not in seen)))
                changed |= inserted.rowcount > 0
            for key in ended:
                changed |= store.c.execute(
                    "UPDATE notes SET unread=0 WHERE app=0 AND k=? AND unread=1", (key,)).rowcount > 0
            # Dropped while its turn goes on, a read question would be found in the log again, and be new.
            store.drop(key for key, thread in store.past(0, time.time())
                       if key.startswith(PREFIX) and (thread, key.split(":", 2)[1]) not in active)
        return changed


class Viewer:
    def __init__(self):
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.future = None
        self.last = 0

    def check(self, notes, unread):
        # Never block other apps while Windows accessibility initializes.
        seen = set()
        if self.future is not None:
            if not self.future.done():
                return seen
            seen = self.future.result().intersection(notes, unread)
            self.future = None
        if not notes or time.monotonic() - self.last < 4:
            return seen
        counts = Counter(n.body for n in notes.values())
        candidates = {k: n.body for k, n in notes.items()
                      if k in unread and k not in seen and counts[n.body] == 1 and 4 <= len(n.body) < 220}
        window = foreground() if candidates else None
        if window:
            self.last = time.monotonic()
            self.future = self.worker.submit(visible_questions, window, candidates)
        return seen
