"""Local reply events from ZCode desktop, Hermes and Kimi desktop's agent sessions."""
from collections import Counter
import json
import logging
from pathlib import Path
import re
import sqlite3

from feeds import db, clean, Gone, Missed, Note, Read, UUID
import system

Z_DB = Path.home() / ".zcode/cli/db/db.sqlite"
KIMI = system.client_data() / "kimi-desktop"
DAIMON = KIMI / "daimon-share/daimon"
K_DB = DAIMON / "agents/main/sessions/hosted-logical/conversations.sqlite"
K_ROOT = DAIMON / "runtime/kimi-code/home/sessions"


HERMES_DB = system.hermes_data() / "state.db"
HERMES_ID = r"[A-Za-z0-9_][A-Za-z0-9_-]{0,159}"
# The name of one of Hermes's agents, a profile: the folder it keeps beside the default one. Nothing else is
# taken for a profile, so a name can never lead out of that folder.
HERMES_PROFILE = r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"


# SQLite's codes for a record another program holds for a moment: busy and locked.
PASSING = (5, 6)
# The parts Hermes is read in: the default agent's record, the folder that lists the other agents, and then
# each other agent's record under its own name, which can never be one of these two.
DEFAULT, LISTING = "", "*"
# How long a record that was there and is no longer is waited for before it is taken to be gone for good.
WAITED = 7 * 86400
# The parts that could not be read, already written down, so each is said once and not at every look.
_told = set()


def passing(error):
    """Whether a record failed only because another program held it for a moment."""
    code = getattr(error, "sqlite_errorcode", None)
    return code is not None and code & 0xFF in PASSING


def hermes_broken(part, error):
    """Say once that a part of Hermes cannot be read now, so that it is not passed over without a word."""
    if (part, type(error).__name__) not in _told:
        _told.add((part, type(error).__name__))
        name = {DEFAULT: "the default agent's record", LISTING: "the list of agents"}.get(part, f"the record of agent {part}")
        logging.warning("Hermes, %s cannot be read now and is read again later: %s", name, type(error).__name__)


def hermes_profiles(strict=False):
    """The folder of each of Hermes's own agents, by name. The default agent keeps its record in the top folder.

    With no folder of agents there are none. A folder that is there and cannot be listed gives none either,
    or, with `strict`, fails: then it is not the same as having none.
    """
    folder = HERMES_DB.parent / "profiles"
    try:
        found = sorted(folder.iterdir())
    except FileNotFoundError:
        return {}
    except OSError:
        if strict:
            raise
        return {}
    return {path.name: path for path in found if re.fullmatch(HERMES_PROFILE, path.name) and (path / "state.db").is_file()}


def hermes_profile(target):
    """The agent a Hermes conversation belongs to, or None for the default agent and for anything not well-formed.

    The default agent's conversations are named by their session alone, as they always were; another agent's
    conversation is `profile/session`.
    """
    profile, _, sid = target.rpartition("/")
    if profile and re.fullmatch(HERMES_PROFILE, profile) and re.fullmatch(HERMES_ID, sid):
        return profile
    return None


def hermes_record(target, profiles=None):
    """Where a Hermes conversation is kept, and its session there, or None when the target names nothing.

    `profiles` is the list of agents when it was already looked at.
    """
    profile = hermes_profile(target)
    if profile:
        folder = (hermes_profiles() if profiles is None else profiles).get(profile)
        return (folder / "state.db", target.rpartition("/")[2]) if folder else None
    return (HERMES_DB, target) if re.fullmatch(HERMES_ID, target) else None


def hermes_replies(path, since, profile=None):
    with db(path) as c:
        rows = c.execute("""
            SELECT m.id,m.session_id,s.title,m.content,m.timestamp
            FROM messages m JOIN sessions s ON s.id=m.session_id
            WHERE m.timestamp>=? AND m.role='assistant' AND m.active=1
            AND m.finish_reason IN ('stop','end_turn') AND m.tool_calls IS NULL
            AND s.source IN ('local','gui') AND s.hidden=0 AND s.archived=0
            AND s.parent_session_id IS NULL ORDER BY m.timestamp DESC,m.id DESC
        """, (since,))
        for mid, sid, title, text, at in rows:
            if not isinstance(sid, str) or not re.fullmatch(HERMES_ID, sid):
                continue
            body = clean(text) if isinstance(text, str) else ""
            if not body:
                continue
            if profile:
                yield Note(5, f"h:{profile}:{sid}:{mid}", f"{profile}/{sid}", clean(title, 96), body, at)
            else:
                yield Note(5, f"h:{sid}:{mid}", sid, clean(title, 96), body, at)


def hermes(since, held=None):
    """The replies of every agent in Hermes: the default one first, then each profile.

    Each record is a part of its own (see `feeds.Missed`), and `held` holds the parts read before: None for one read
    at its last look, or where it has to start again. A record that cannot be read now (taken away, moved, damaged,
    or from an older Hermes without the columns read here) is missed from where it had to start, and the other agents
    go on meanwhile; a record that was there and is not waits a week before it is forgotten. When the list of agents
    cannot be read, the agents are not looked at, and so keep what they had. A record held by Hermes for a moment
    fails the whole look instead, as it always did. With no record of Hermes at all, the look fails as before.
    """
    held = held or {}

    def start(*parts):
        return min([since, *(held[part] for part in parts if held.get(part) is not None)])

    def away(part, begin):
        # A record that was read before and is not there: missed, unless it has been away for a week.
        return Gone(part) if begin < since - WAITED else Missed(part, begin)

    there = HERMES_DB.exists()
    if not there and not (HERMES_DB.parent / "profiles").exists():
        raise FileNotFoundError(HERMES_DB)
    parts = []
    if there:
        parts.append((DEFAULT, HERMES_DB, None, start(DEFAULT)))
    elif DEFAULT in held:
        yield away(DEFAULT, start(DEFAULT))
    try:
        profiles = hermes_profiles(strict=True)
    except OSError as error:
        hermes_broken(LISTING, error)
        yield Missed(LISTING, start(LISTING))
        profiles = None
    if profiles is not None:
        if LISTING in held:
            yield Gone(LISTING)
        # An agent listed again after the list could not be read starts where the list stopped.
        parts += [(name, folder / "state.db", name, start(name, LISTING)) for name, folder in profiles.items()]
        for name in held:
            if name not in (DEFAULT, LISTING) and name not in profiles:
                yield away(name, start(name, LISTING))
    for part, path, profile, begin in parts:
        try:
            # Read whole before handing on: a record that fails halfway gives nothing rather than half.
            found = list(hermes_replies(path, begin, profile))
        except sqlite3.Error as error:
            if passing(error):
                raise
            hermes_broken(part, error)
            yield Missed(part, begin)
            continue
        yield from found
        yield Read(part)


# The store hands this reader where each part it missed has to start again.
hermes.parts = True


def zcode(since):
    cutoff = int(since * 1000)
    with db(Z_DB) as c:
        sessions = c.execute("""
            SELECT id,title FROM session WHERE parent_id IS NULL
            AND time_deleted IS NULL AND time_archived IS NULL
            AND task_type='interactive' AND time_updated>=?""", (cutoff,))
        for sid, title in sessions:
            if not re.fullmatch("sess_" + UUID, sid):
                continue
            messages = c.execute("""
                SELECT id,data FROM message WHERE session_id=? AND time_updated>=?
                ORDER BY sequence DESC""", (sid, cutoff))
            for mid, message in messages:
                d = json.loads(message)
                if d.get("role") != "assistant" or d.get("finish") != "stop" or d.get("error"):
                    continue
                when = d.get("time", {}).get("completed")
                if not when or when < cutoff:
                    continue
                parts = c.execute("""
                    SELECT data FROM part WHERE message_id=? AND session_id=?
                    ORDER BY sequence""", (mid, sid))
                texts = []
                for raw, in parts:
                    part = json.loads(raw)
                    if part.get("type") == "text" and not part.get("synthetic") and not part.get("ignored"):
                        texts.append(part.get("text", ""))
                body = clean(" ".join(texts))
                if body:
                    yield Note(3, "z:"+sid+":"+mid, sid, clean(title, 96), body, when/1000)


def kimi_events(records, v2):
    """Only use the final text step of a successful main-agent turn."""
    step, chunks, ready = None, [], None
    for line in records:
        if not line.endswith(b"\n"):
            break
        if b"context.append_loop_event" not in line and b"turn.ended" not in line:
            continue
        try:
            row = json.loads(line)
        except (ValueError, UnicodeDecodeError):
            continue
        if not isinstance(row, dict) or row.get("agentId", "main") != "main":
            continue
        if row.get("type") == "turn.ended":
            if v2 and ready and row.get("reason") == "completed" and str(row.get("turnId")) == ready[0]:
                yield ready
            ready = None
            continue
        ev = row.get("event") or {}
        if not isinstance(ev, dict) or row.get("type") != "context.append_loop_event":
            continue
        current = str(ev.get("turnId")), ev.get("step")
        if ev.get("type") == "step.begin":
            step, chunks, ready = current, [], None
        elif ev.get("type") == "content.part":
            part = ev.get("part") or {}
            if part.get("type") == "text" and isinstance(part.get("text"), str):
                if step != current:
                    step, chunks = current, []
                chunks.append(part["text"])
        elif ev.get("type") == "step.end":
            if step == current and ev.get("finishReason") == "end_turn" and chunks:
                body = clean("".join(chunks))
                if body and row.get("time"):
                    ready = (current[0], row["time"] / 1000, body)
                    if not v2:
                        yield ready
            step, chunks = None, []


class Kimi:
    def __init__(self):
        self.cache = {}

    def scan(self, since):
        root = K_ROOT.resolve()
        with db(K_DB) as c:
            rows = c.execute("""
                SELECT conversation_id,title,kernel_records_path,kernel_type FROM conversations
                WHERE origin='client' AND kernel_type IN ('kimi-code','kimi-code-v2')
                AND updated_at_ms>=? ORDER BY updated_at_ms DESC""", (int(since*1000),)).fetchall()
        for cid, title, raw, kernel in rows:
            if not raw or not re.fullmatch(UUID, cid or ""):
                continue
            path = Path(raw)
            if not path.is_absolute() or path.name != "wire.jsonl" or path.parent.name != "main":
                continue
            # Windows can store the same directory in long or 8.3 form.
            if path.drive.casefold() != root.drive.casefold():
                continue
            if not path.resolve().is_relative_to(root):
                continue
            try:
                stat = path.stat()
                marker = (stat.st_mtime_ns, stat.st_size)
                if self.cache.get(path) == marker:
                    continue
                with path.open("rb") as f:
                    # Re-read a bounded tail so partial writes can complete on the next poll.
                    f.seek(max(0, stat.st_size-2*1024*1024))
                    events = list(kimi_events(f, kernel == "kimi-code-v2"))
            except FileNotFoundError:
                continue
            for turn, at, body in events:
                if at >= since:
                    yield Note(4, "k:"+cid+":"+turn+":"+str(at), cid,
                               clean(title, 96), body, at)
            self.cache[path] = marker


def sidebar_title(note):
    """Never select an ambiguous, renamed or missing conversation by guesswork."""
    if note.app == 3:
        path = Z_DB
        query = """SELECT id,title FROM session WHERE parent_id IS NULL
                   AND time_deleted IS NULL AND task_type='interactive'"""
    elif note.app == 4:
        path = K_DB
        query = "SELECT conversation_id,title FROM conversations WHERE origin='client'"
    else:
        return None
    with db(path) as c:
        titles = {key: (title or "").strip() for key, title in c.execute(query)}
    title = titles.get(note.target)
    if title and len(title) <= 160 and Counter(titles.values())[title] == 1:
        return title
