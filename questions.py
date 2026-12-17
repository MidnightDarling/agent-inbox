"""Surface Codex questions in the regular GPT inbox, using read-only local files."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import base64
import json
import os
import re
import sqlite3
import subprocess
import time

from feeds import CODEX, UUID, Note, clean, db, stamp

ASYNC = "request_user_input_async"
SYNC = "request_user_input"
REPLY = "send_user_message_question_reply"
PREFIX = "q:"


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
            return
        if not self.started or event.get("type") != "response_item":
            return
        call = p.get("call_id")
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
                    while len(line) == 1024 * 1024 and not line.endswith(b"\n"):
                        line = stream.readline(1024 * 1024)
                    if not line.endswith(b"\n"):
                        break  # retry a partially written event next poll
                    self.offset = stream.tell()
                    continue
                self.offset = stream.tell()
                if not any(tag in line for tag in (b'"event_msg"', b'"function_call"',
                                                   b'"function_call_output"', b'<send_user_message_question_reply>')):
                    continue
                try:
                    self.consume(json.loads(line))
                except (ValueError, TypeError, AttributeError, KeyError, IndexError, OverflowError):
                    continue

    def notes(self, title):
        for call, (_, at, questions) in self.pending.items():
            # One notification per dialog, even if it contains several choices.
            key = f"{PREFIX}{self.id}:{call}"
            yield Note(0, key, self.thread, clean(title, 96), clean(" · ".join(questions.values())), at)


class Questions:
    def __init__(self):
        self.turns = {}
        self.viewer = Viewer()

    def poll(self, store, auto_read=True):
        try:
            return self._poll(store, auto_read)
        except (sqlite3.Error, OSError, ValueError, TypeError):
            # Older clients may lack rollout offsets. Do not affect final replies.
            return False

    def _poll(self, store, auto_read):
        with db(CODEX/"thread_history_1.sqlite") as history:
            current = history.execute("""SELECT thread_id,turn_id,rollout_byte_offset
                FROM thread_turns WHERE status='inProgress' AND started_at>=?""",
                (int(time.time())-7*86400,)).fetchall()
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
        checked = set()
        if current:
            with db(CODEX/"state_5.sqlite") as state:
                for tid, turn, offset in current:
                    if not isinstance(offset, int) or offset < 0:
                        continue
                    row = state.execute("""SELECT coalesce(nullif(name,''),substr(title,1,96)),rollout_path
                        FROM threads WHERE id=? AND archived=0 AND source NOT LIKE '{%'""", (tid,)).fetchone()
                    if not row:
                        continue
                    try:
                        path = session_path(CODEX/"sessions", row[1], tid)
                        if not path:
                            continue
                        cursor = self.turns.setdefault((tid, turn), Turn(tid, turn, offset))
                        cursor.read(path)
                    except (OSError, ValueError, RuntimeError):
                        continue
                    if cursor.started or cursor.ended:
                        checked.add((tid, turn))
                        notes.update((n.key, n) for n in cursor.notes(row[0]))
        for key, thread in unread.items():
            if key not in notes and (thread, key.split(":", 2)[1]) in checked:
                ended.add(key)
        if auto_read:
            ended.update(self.viewer.check(notes, unread))
        changed = False
        with store.c:
            for n in notes.values():
                inserted = store.c.execute("INSERT OR IGNORE INTO notes VALUES (?,?,?,?,?,?,1)",
                                           (0, n.key, n.target, n.title, n.body, n.at))
                changed |= inserted.rowcount > 0
            for key in ended:
                changed |= store.c.execute(
                    "UPDATE notes SET unread=0 WHERE app=0 AND k=? AND unread=1", (key,)).rowcount > 0
        return changed


def foreground():
    if os.name != "nt":
        return None
    import psutil
    import win32gui
    import win32process
    try:
        window = win32gui.GetForegroundWindow()
        if window:
            pid = win32process.GetWindowThreadProcessId(window)[1]
            exe = psutil.Process(pid).exe().lower()
            if "\\windowsapps\\openai.codex_" in exe and exe.endswith("\\app\\chatgpt.exe"):
                return window
    except (OSError, psutil.Error, win32gui.error):
        pass
    return None


def visible_questions(window, candidates):
    """Check exact visible labels in the foreground client, without clicking."""
    shell = Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    helper = Path(__file__).with_name("question_view.ps1")
    payload = base64.b64encode(json.dumps(list(candidates.values())).encode())
    try:
        result = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-File",
                                 str(helper), "-Window", str(window)],
                                input=payload+b"\n", stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=3, creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode == 0 and foreground() == window:
            matches = set(result.stdout.split())
            return {key for i, key in enumerate(candidates) if str(i).encode() in matches}
    except (OSError, subprocess.TimeoutExpired):
        pass
    return set()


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
