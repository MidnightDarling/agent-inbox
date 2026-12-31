"""What Hermes's agents did on their way to a reply, and what they are doing now.

Hermes keeps every message of a conversation in the record of its agent, a step before it is carried out and its result after it.
From these only this is taken: what kind of step it was, the name of the file, the tool or the skill, the entries of the list the
agent writes itself for the work, the first sentence of what it says on the way, how many lines a change added and took away, when it began and ended, whether it failed, whether
it waits for the user, and which model took it. A command, a result, a search, an address and what the agent thinks are never
handed on. Nothing is kept: the steps behind a reply are read when somebody opens that reply, and who is at work now is held in
memory.
"""
import json
import logging
import re
import sqlite3
import time

import desktop_feeds
from claude_way import changed
from desktop_feeds import DEFAULT, HERMES_ID, HERMES_PROFILE, hermes_profiles, hermes_record, passing
from feeds import clean, db
from way import DAY, ToolWay, as_dict, at_work, file_name, model_name, name_of, program_name

APP = "hermes"
# What each tool does, in the words the page has for it. The others are told by their names.
KINDS = {"read_file": "read", "vision_analyze": "read", "patch": "edit", "write_file": "edit", "terminal": "run", "execute_code": "run", "search_files": "look",
         "session_search": "look", "web_search": "web", "web_extract": "web", "delegate_task": "ask", "clarify": "wait"}
# The step with which an agent writes its own list, and others that only look after what is under way already. They are no work, and are not counted.
LIST = "todo"
# The tool through which an agent calls others, one or several at once.
THROUGH = "tool_call"
KEEPS = ("process", "process_manage", "close_terminal", "read_terminal")
# An answer, also one that broke off: it ends a way. A message with steps in it does not.
ENDING = "role='assistant' and tool_calls is null and finish_reason is not null"
# A summary of what was compacted, in a row of its own. It can have role=user and a timestamp at or after the last action. Hermes
# also merges one into a real message and marks that row too: an answer or a step is still what it was.
SUMMARY = "(_compressed_summary is 1 and finish_reason is null and tool_calls is null)"
# Keep the original actions.
KEPT = f"(active=1 or compacted=1) and not {SUMMARY}"
# A protected answer may be reinserted after the next turn has already started.
ORIGINAL = """not exists (select 1 from messages old where old.session_id=messages.session_id
    and old.id<messages.id and old.compacted=1 and old.role=messages.role
    and old.timestamp=messages.timestamp and old.tool_calls is messages.tool_calls
    and old.finish_reason is not null)"""
# A compacted prompt and its calls can be copied together after a later answer. Check for the original only when
# the clock goes back across that answer. Count the copied rows in Talk._held, but never replay them as new work.
COPIED = """case when timestamp < (select timestamp from messages where id=?1) then exists(
    select 1 from messages old where old.session_id=messages.session_id and old.id<?1 and old.compacted=1
      and old.role=messages.role and old.timestamp=messages.timestamp
      and old.tool_calls is messages.tool_calls and old.tool_call_id is messages.tool_call_id) end"""
MESSAGES = f"""select role, timestamp, tool_calls, tool_call_id,
    case when role='tool' and json_valid(content) and json_type(content)='object' then
      coalesce(cast(json_extract(content,'$.exit_code') as integer),0)!=0 or json_type(content,'$.success')='false'
      or json_type(content,'$.error') in ('text','object') and json_extract(content,'$.error') not in ('','{{}}') end, display_kind='steer',
    case when role='assistant' and tool_calls is not null then substr(content,1,2000) end,
    case when role='tool' and json_valid(content) and json_type(content,'$.results')='array'
              and json_extract(content,'$.total_count')=json_array_length(content,'$.results')
         then (select json_group_array(r.key) from json_each(messages.content,'$.results') r
               where r.type='object' and json_extract(r.value,'$.index')=r.key and json_type(r.value,'$.error')='object') end,
    {COPIED}
    from messages where session_id=? and id>? and id<=? and {KEPT} order by id"""
# The conversations whose replies are shown: see desktop_feeds.hermes_replies.
SHOWN = "source in ('local','gui') and hidden=0 and archived=0 and parent_session_id is null"


def _given(function):
    given = function.get("arguments")
    try:
        return given if isinstance(given, dict) else as_dict(json.loads(given or "{}"))
    except (ValueError, TypeError, RecursionError):
        return {}


def _within(function):
    """The calls that are in one call: itself, or those it was only the way to."""
    calls = _given(function).get("calls") if function.get("name") == THROUGH else None
    # Keep original positions, even for an entry we cannot show. A batch can report errors by position.
    return list(map(as_dict, calls)) if isinstance(calls, list) else [function]


class Steps(ToolWay):
    """What was done since an agent's last answer, message by message."""

    def __init__(self):
        super().__init__()
        self._seen, self._list = set(), {}
        # The steps that one call set going together: they end with it.
        self._together = {}

    def take(self, role, at, calls, answers, bad, added, words, failed_slots, copied):
        """Take in one message."""
        if copied or not isinstance(at, (int, float)):
            return
        # A summary inserted ahead of the restored prompt can have a later timestamp than the entire turn.
        if self.began is None and role == "assistant" and not calls:
            return
        # What the user writes begins a new way, also where the one before was cut off and never ended. Not what they `added` while
        # the agent works, nor what Hermes copied from earlier when it compacted the conversation.
        if role == "user" and not added and self.last and at >= self.last:
            self.__init__()
        self.last = at if self.last is None else max(self.last, at)
        self.began = at if self.began is None else self.began
        if role == "tool":
            keys = self._together.pop(answers, ())
            failures = set(json.loads(failed_slots)) if failed_slots and keys else set()
            for key in keys:
                step = self.out.pop(key, None)
                if step:
                    self.end(step, at, bool(bad) or step["wrapped"] and key[1] in failures)
        # When Hermes compacts a conversation it copies messages from before this way as well.
        elif role == "assistant" and calls and at >= self.began:
            try:
                given = json.loads(calls)
            except (ValueError, TypeError, RecursionError):
                return
            batch = []
            for call in map(as_dict, given if isinstance(given, list) else ()):
                ref = call.get("id")
                if not isinstance(ref, str) or ref in self._seen:
                    continue
                self._seen.add(ref)
                function = as_dict(call.get("function"))
                within = _within(function)
                keys = [(ref, nth) for nth in range(len(within))]
                self._together[ref] = keys
                batch.extend((key, inner, function.get("name") == THROUGH) for key, inner in zip(keys, within))
            if batch:
                self.spoke(words, at)
            # An agent may announce a stage alongside its first actions, in either order.
            for _, function, _ in batch:
                if function.get("name") == LIST:
                    self._listed(_given(function), at)
            for key, function, wrapped in batch:
                self._begin(key, function, at, wrapped)

    def _begin(self, key, function, at, wrapped):
        """Keep a call open until the matching tool result arrives."""
        tool = function.get("name")
        if not isinstance(tool, str) or tool == LIST or tool in KEEPS:
            return
        given = _given(function)
        does = KINDS.get(tool, "web" if re.search("browser|chrome", tool, re.I) else "use")
        what = file_name(given.get("path")) if does in ("read", "edit") else ""
        if does == "use":
            what = name_of(given.get("name") if tool == "skill_view" else re.split("__", tool)[-1].replace("_", " "))
        more, less = changed([(given.get("old_string"), given.get("new_string"))]) if tool == "patch" else (0, 0)
        step = self.begin(does, what, at, more, less, key)
        step.update(key=key, wrapped=wrapped, batch=len(self._together[key[0]]) > 1)
        if tool == "terminal":
            step["label"] = program_name(given.get("command"))
        elif tool == "execute_code":
            step["label"] = "execute_code"

    def _tool(self, step):
        return {**super()._tool(step), "batch": step["batch"]}

    def _listed(self, given, at):
        """Follow the agent's list. It writes all of it anew, or, to `merge`, only the entries that changed, by their ids."""
        items = given.get("todos")
        if not isinstance(items, list):
            return
        before = self._list if given.get("merge") is True else {}
        self._list = {**before, **{str(item.get("id")): {**before.get(str(item.get("id")), {}), **item} for item in map(as_dict, items)}}
        self.listed([(name_of(item.get("content")), item.get("status")) for item in self._list.values() if item.get("status") != "cancelled"], at)


def _answered(c, session, before):
    """The last answer in a conversation before a message, or 0. One that was taken back ended nothing: the steps before it may still stand."""
    return c.execute(f"select coalesce(max(id),0) from messages where session_id=? and id<? and {ENDING} and {KEPT} and {ORIGINAL}", (session, before)).fetchone()[0]


def _rests(c, session):
    """Whether nothing was done in a conversation since its last answer, also where that answer was taken back."""
    last = c.execute(f"""select {ENDING} from messages where session_id=? and not {SUMMARY}
        and case when {ENDING} then {ORIGINAL} else active=1 or compacted=1 end
        order by id desc limit 1""", (session,)).fetchone()
    return not last or last[0]


def _model(c, session, steps):
    """The model that took these steps, by what Hermes counts for each model, or nothing where it was more than one.

    What Hermes asks of a model for itself, such as a title, is counted under the name of that task.
    """
    try:
        names = c.execute("""select distinct model from session_model_usage where session_id=? and coalesce(task,'')=''
            and first_seen<=? and last_seen>=?""", (session, steps.last, steps.began)).fetchall()
    except sqlite3.Error:
        return ""
    return model_name(names[0][0]) if len(names) == 1 else ""


def behind(key):
    """The steps behind a stored reply of one of Hermes's agents, by its key. None where there were none."""
    named = re.fullmatch(f"h:(?:({HERMES_PROFILE}):)?({HERMES_ID}):(\\d{{1,18}})", key)
    place = hermes_record(f"{named[1]}/{named[2]}" if named[1] else named[2]) if named else None
    if place is None:
        return None
    path, session = place
    with db(path) as c:
        answer = c.execute(f"select timestamp from messages where id=? and session_id=? and {ENDING}", (int(named[3]), session)).fetchone()
        if not answer:
            return None
        steps = Steps()
        begin = _answered(c, session, int(named[3]))
        for message in c.execute(MESSAGES, (begin, session, begin, int(named[3]))):
            steps.take(*message)
        steps.model = _model(c, session, steps) if steps.steps else ""
    return steps.told(ended=answer[0])


class Talk:
    """A conversation, read on from where the last look ended."""

    def __init__(self, session):
        self.session, self.title, self.steps = session, "", Steps()
        self._begin, self._last, self._count = None, 0, 0

    def _held(self, c):
        """How many of the messages that were read are still there. What the user took back is not, and Hermes marks it so afterwards."""
        return c.execute(f"select count(*) from messages where session_id=? and id>? and id<=? and {KEPT}", (self.session, self._begin, self._last)).fetchone()[0]

    def follow(self, c, newest):
        """Take in what was said since the last look, up to the message `newest`."""
        begin = _answered(c, self.session, newest + 1)
        if begin != self._begin or self._held(c) != self._count:
            self.steps, self._begin, self._last, self._count = Steps(), begin, begin, 0
        for message in c.execute(MESSAGES, (begin, self.session, self._last, newest)):
            self.steps.take(*message)
            self._count += 1
        self._last = newest


class Record:
    """The record of one agent, and the conversations in it that are at work."""

    def __init__(self, path):
        self.path, self._mark, self._last, self.at_work = path, None, None, {}

    def _written(self):
        """What changes with every word written into the record: Hermes writes beside it first, and folds that in later."""
        marks = []
        for path in (self.path, self.path.with_name(self.path.name + "-wal")):
            try:
                state = path.stat()
                marks.append((state.st_mtime_ns, state.st_size))
            except OSError:
                marks.append(None)
        return marks

    def look(self, now):
        """Look again, if anything was written since the last look."""
        mark = self._written()
        if mark == self._mark:
            return
        with db(self.path) as c:
            newest = c.execute("select coalesce(max(id),0) from messages").fetchone()[0]
            if self._last is None:
                # A question may have waited since before the panel was opened.
                touched = c.execute("select distinct session_id from messages where timestamp>=?", (now - DAY,))
            else:
                touched = c.execute("select distinct session_id from messages where id>?", (self._last,))
            found = {}
            for session in {*self.at_work, *(session for session, in touched)}:
                row = c.execute(f"select title, model from sessions where id=? and {SHOWN}", (session,)).fetchone()
                if row and isinstance(session, str) and re.fullmatch(HERMES_ID, session):
                    talk = self.at_work.get(session) or Talk(session)
                    talk.follow(c, newest)
                    talk.title, talk.steps.model = clean(row[0], 96), model_name(row[1])
                    if talk.steps.steps and not _rests(c, session):
                        found[session] = talk
        self._mark, self._last, self.at_work = mark, newest, found


# The records that could not be read for this, already written down, so that each is said once.
_told = set()


def _broken(profile, error):
    """Say once that what an agent does cannot be read. Its replies may be read all the same: an older Hermes keeps less beside them."""
    if (profile, type(error).__name__) not in _told:
        _told.add((profile, type(error).__name__))
        logging.warning("Hermes, what %s does cannot be read: %s", f"agent {profile}" if profile else "the default agent", type(error).__name__)


class Working:
    """The conversations in which Hermes's agents are at work. A record in which nothing was written since the last look is not opened."""

    def __init__(self, clock=time.time):
        self._clock, self._records = clock, {}

    def look(self):
        """Who is at work now, the one that did something last first."""
        now, known, found = self._clock(), {}, []
        paths = {**({DEFAULT: desktop_feeds.HERMES_DB} if desktop_feeds.HERMES_DB.exists() else {}),
                 **{name: folder / "state.db" for name, folder in hermes_profiles().items()}}
        for profile, path in paths.items():
            known[profile] = record = self._records.get(profile) or Record(path)
            try:
                record.look(now)
            except sqlite3.Error as error:
                # One that Hermes holds for a moment is looked at again next time; what was known of it stands until then.
                if not passing(error):
                    _broken(profile, error)
                    record.at_work = {}
            for session, talk in record.at_work.items():
                if now - talk.steps.last <= talk.steps.patience():
                    found.append(at_work(APP, f"{profile}/{session}" if profile else session, talk.title, talk.steps))
        self._records = known
        return sorted(found, key=lambda one: -one["at"])
