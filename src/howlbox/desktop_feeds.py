"""Local reply events from Hermes agent sessions."""
import logging
from pathlib import Path
import re
import sqlite3

from feeds import db, clean, Gone, Missed, Note, Read
import system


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
                yield Note(3, f"h:{profile}:{sid}:{mid}", f"{profile}/{sid}", clean(title, 96), body, at)
            else:
                yield Note(3, f"h:{sid}:{mid}", sid, clean(title, 96), body, at)


def hermes(since, held=None):
    """The replies of every agent in Hermes: the default one first, then each profile.

    Each record is a part of its own (see `feeds.Missed`), and `held` holds the parts read before: None for one read
    at its last look, or where it has to start again. A record that cannot be read now (taken away, moved, damaged,
    or from an older Hermes without the columns read here) is missed from where it had to start, and the other agents
    go on meanwhile. A record that was read before and is not there is missed the same way, for as long as it is away:
    how long that has been cannot be told from where it has to start, so it is never forgotten for that. When the list of agents
    cannot be read, the agents are not looked at, and so keep what they had. A record held by Hermes for a moment
    fails the whole look instead, as it always did. With no record of Hermes at all, the look fails as before.
    """
    held = held or {}

    def start(*parts):
        return min([since, *(held[part] for part in parts if held.get(part) is not None)])

    there = HERMES_DB.exists()
    if not there and not (HERMES_DB.parent / "profiles").exists():
        raise FileNotFoundError(HERMES_DB)
    parts = []
    if there:
        parts.append((DEFAULT, HERMES_DB, None, start(DEFAULT)))
    elif DEFAULT in held:
        yield Missed(DEFAULT, start(DEFAULT))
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
                yield Missed(name, start(name, LISTING))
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
