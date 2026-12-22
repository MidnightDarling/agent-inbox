"""What the user has seen of Claude where the system does not tell the title of its window. Made-up records and a made-up clock."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("APPDATA", tempfile.gettempdir())
import claude_views
from claude_views import AGAIN, GAP, SETTLE
import receipts
from feeds import Store

CLAUDE = 2
# Seconds between two looks, as the panel takes them.
LOOK = 2.5


class Seen(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.desktop, self.projects = Path(tmp.name) / "desktop", Path(tmp.name) / "projects"
        (self.desktop / "user" / "account").mkdir(parents=True)
        (self.projects / "-made-up").mkdir(parents=True)
        self.now, self.front, self.stamps = 1_000_000.0, True, 0
        # When somebody last used the computer, or None for somebody who does so all the time.
        self.used = None
        self.ids, self.records = {}, {}
        for place in (patch.multiple(claude_views, DESKTOP=self.desktop, CLAUDE=self.projects),
                      patch.object(receipts, "DESKTOP", self.desktop),
                      # On macOS the system says that Claude is in front, and not with which conversation.
                      patch("receipts.claude_foreground", side_effect=lambda: (7, None) if self.front else None),
                      patch("receipts.last_used", side_effect=lambda: self.now if self.used is None else self.used)):
            place.start()
            self.addCleanup(place.stop)
        self.store = Store(":memory:")
        self.addCleanup(self.store.c.close)
        self.reader = receipts.Receipts(clock=lambda: self.now)

    # The made-up world

    def names(self, name):
        """A conversation's name in the desktop app and the name of its transcript."""
        return self.ids.setdefault(name, ("local_" + str(uuid4()), str(uuid4())))

    def record(self, name, **changes):
        """Write a conversation's record as the desktop app would, with these changes to what it held."""
        target, session = self.names(name)
        held = self.records.setdefault(name, dict(sessionId=target, cliSessionId=session, title=name,
                                                  createdAt=int((self.now - 9000) * 1000)))
        held.update({key: int(value * 1000) if key in ("lastFocusedAt", "createdAt") else value for key, value in changes.items()})
        path = self.desktop / "user" / "account" / (target + ".json")
        path.write_text(json.dumps(held))
        self.stamps += 1
        os.utime(path, ns=(self.stamps * 10**9, self.stamps * 10**9))
        return path

    def turn(self, name, at=None):
        """The user turns to a conversation, and the app writes it down."""
        return self.record(name, lastFocusedAt=self.now if at is None else at)

    def write(self, name, at=None, folder="-made-up", **entry):
        """One line of a conversation's transcript."""
        when = datetime.fromtimestamp(self.now if at is None else at, timezone.utc).isoformat()
        (self.projects / folder).mkdir(exist_ok=True)
        with (self.projects / folder / (self.names(name)[1] + ".jsonl")).open("a") as file:
            file.write(json.dumps({"timestamp": when, **entry}) + "\n")

    def line(self, name, origin="human", at=None, **more):
        """One line of the user's side in a conversation's transcript, by whoever `origin` says."""
        self.write(name, at, **{"type": "user", "message": {"content": "a line"}, **({"origin": {"kind": origin}} if origin else {}), **more})

    def queue(self, name, what, at=None):
        """What Claude Code writes down when a line is put in its queue (`enqueue`) or let out of it (`dequeue`, `remove`)."""
        self.write(name, at, type="queue-operation", operation=what)

    def reply(self, name, at=None, target=None):
        at = self.now if at is None else at
        with self.store.c:
            self.store.c.execute("INSERT INTO notes VALUES (?,?,?,?,'',?,1)",
                                 (CLAUDE, f"c:{name}:{at}", target or self.names(name)[0], name, at))

    def look(self):
        self.reader.sync(self.store, CLAUDE)

    def spend(self, seconds, front=True):
        """Let time pass, with Claude in front of the user or not, and a look every few seconds."""
        self.front = front
        end = self.now + seconds
        while self.now < end:
            self.now = min(end, self.now + LOOK)
            self.look()

    def unread(self):
        return sorted(note.title for note in self.store.items(CLAUDE) if note.unread)

    # In front of the user

    def test_a_reply_that_comes_while_the_user_stays_in_its_conversation_is_read(self):
        self.turn("here")
        self.spend(100)
        self.reply("here")
        self.spend(SETTLE - 5)
        self.assertEqual(self.unread(), ["here"], "it is not said to be read before that is certain")
        self.spend(10)
        self.assertEqual(self.unread(), [])

    def test_a_reply_is_read_when_the_user_comes_back_to_claude_with_its_conversation_still_open(self):
        self.turn("here")
        self.reply("here", self.now + 10)
        self.spend(600, front=False)
        self.assertEqual(self.unread(), ["here"], "nobody has looked at Claude yet")
        self.spend(SETTLE + 5)
        self.assertEqual(self.unread(), [])

    def test_a_reply_that_was_read_before_the_user_turned_elsewhere_is_read(self):
        self.turn("here")
        self.turn("there", self.now - 500)
        self.reply("here", self.now + 1)
        self.spend(20)
        self.turn("there")
        self.spend(SETTLE)
        self.assertEqual(self.unread(), [])

    def test_a_reply_in_a_conversation_that_is_not_in_front_stays_unread(self):
        self.turn("there")
        self.turn("here", self.now + 1)
        self.reply("there", self.now + 5)
        self.spend(600)
        self.assertEqual(self.unread(), ["there"])

    def test_a_turn_that_is_written_down_late_still_counts_from_when_it_was(self):
        self.turn("left", self.now - 100)
        self.turn("here", self.now - 200)
        turned = self.now
        self.reply("left", self.now + 5)
        # The longest that was measured is 31 seconds.
        self.spend(31)
        self.turn("here", turned)
        self.spend(600)
        self.assertEqual(self.unread(), ["left"], "the user had turned away before the reply came")

    def test_a_conversation_turned_to_twice_was_in_front_the_first_time_too(self):
        # The app keeps only the last turn to each conversation. Forgetting the one before would leave the moments
        # after it to whatever was open long ago.
        self.turn("long ago", self.now - 500)
        self.turn("here")
        self.reply("long ago", self.now + 1)
        self.spend(10)
        self.turn("there")
        self.spend(5)
        self.turn("here")
        self.spend(2 * SETTLE)
        self.assertEqual(self.unread(), ["long ago"])

    def test_a_long_stay_is_remembered_when_the_user_hops_away_and_back(self):
        self.turn("long ago", self.now - 5000)
        self.turn("here", self.now - 1000)
        self.reply("long ago", self.now + 1)
        self.spend(3 * SETTLE)
        self.record("by itself", createdAt=self.now)
        self.line("by itself", origin="task-notification")
        self.spend(6 * SETTLE)
        self.turn("there")
        self.spend(5)
        self.turn("here")  # Written over the turn that began the long stay.
        self.spend(2 * SETTLE)
        self.assertEqual(self.unread(), ["long ago"])

    def test_nothing_is_read_while_claude_is_not_in_front(self):
        self.turn("here")
        self.reply("here", self.now + 1)
        self.spend(3600, front=False)
        self.assertEqual(self.unread(), ["here"])

    def test_only_what_had_been_said_while_it_was_in_front_is_read(self):
        self.turn("here")
        self.reply("here", self.now + 1)
        self.spend(10)
        self.front = False
        self.reply("here", self.now + 5)
        self.spend(SETTLE + 5, front=False)
        self.assertEqual([note.at for note in self.store.items(CLAUDE) if note.unread], [1_000_015.0])

    def test_a_conversation_the_user_begins_is_in_front_from_then_on(self):
        self.turn("before")
        self.now += 50
        self.record("new", createdAt=self.now)
        self.line("new")
        self.reply("before", self.now + 1)
        self.reply("new", self.now + 2)
        self.spend(SETTLE + 10)
        self.assertEqual(self.unread(), ["before"])

    def test_a_reply_that_comes_while_the_user_writes_the_first_line_of_a_new_conversation_stays_unread(self):
        # They left the one before for an empty page, and no record says when.
        self.turn("here", self.now - 300)
        self.reply("here", self.now + 12)
        self.spend(40)
        self.record("new", createdAt=self.now)
        self.line("new")
        self.spend(2 * SETTLE)
        self.assertEqual(self.unread(), ["here"])

    def test_a_conversation_begun_elsewhere_or_copied_leaves_open_what_is_in_front(self):
        # From the phone, out of another conversation, or with a first line that is older than the conversation itself.
        for name, came, at in (("phone", dict(firstMessageFromElsewhere=True), 1), ("spawned", dict(spawnedFrom={"sessionId": "another"}), 1),
                               ("copy", dict(forkedFromSessionId="another"), 1), ("old line", {}, -7000)):
            with self.subTest(name):
                self.turn("here")
                self.spend(SETTLE + 10)
                self.record(name, createdAt=self.now, **came)
                self.line(name, at=self.now + at)
                self.reply("here", self.now + 2)
                self.reply(name, self.now + 3)
                self.spend(2 * SETTLE)
                self.assertEqual(self.unread(), sorted(["here", name]))
                self.store.read(CLAUDE)

    def test_a_conversation_the_app_begins_by_itself_does_not_come_in_front(self):
        self.turn("here")
        self.now += 50
        self.record("by itself", createdAt=self.now)
        self.line("by itself", origin="task-notification")
        self.reply("here", self.now + 1)
        self.reply("by itself", self.now + 2)
        self.spend(SETTLE + 10)
        self.assertEqual(self.unread(), ["by itself"])

    def test_nothing_is_guessed_when_it_is_not_known_who_began_the_newest_conversation(self):
        for name, begin in (("unsigned", lambda: self.line("unsigned", origin=None)), ("unwritten", lambda: None)):
            with self.subTest(name):
                self.turn("here")
                self.now += 50
                self.record(name, createdAt=self.now)
                begin()
                self.reply("here", self.now + 1)
                self.reply(name, self.now + 2)
                self.spend(SETTLE + 10)
                self.assertEqual(self.unread(), sorted(["here", name]))
                self.store.read(CLAUDE)

    def test_where_the_title_in_front_is_told_nothing_is_worked_out(self):
        # On Windows the title says which conversation it is: here another one than the user turned to last.
        self.turn("there", self.now - 500)
        self.turn("here")
        self.reply("here", self.now + 1)
        with patch("receipts.claude_foreground", return_value=(7, "there")):
            self.spend(2 * SETTLE)
        self.assertEqual(self.unread(), ["here"])

    def test_what_was_in_front_before_the_computer_slept_is_given_up(self):
        # A turn made just before may not have been written down yet, or have been written over by a later one.
        self.turn("here")
        self.reply("here", self.now + 1)
        self.spend(10)
        self.now += GAP + 1
        self.spend(2 * SETTLE, front=False)
        self.assertEqual(self.unread(), ["here"])

    def test_what_was_in_front_before_the_clock_was_put_back_is_given_up(self):
        # Its times are still to come, and would call a reply read that comes until then.
        self.turn("here", self.now - 500)
        self.reply("here", self.now + 1)
        self.spend(10)
        self.now -= 30
        self.reply("here", self.now + 5)
        self.spend(2 * SETTLE, front=False)
        self.assertEqual(len(self.unread()), 2)

    def test_a_reply_that_comes_after_the_user_has_left_the_computer_stays_unread_until_they_are_back(self):
        self.turn("here")
        self.reply("there")
        self.spend(10)
        self.used = self.now
        self.reply("here", self.now + 30)
        self.spend(600)
        self.assertEqual(self.unread(), ["here", "there"], "Claude was in front of an empty chair")
        self.used = None
        self.spend(SETTLE + 5)
        self.assertEqual(self.unread(), ["there"])

    def test_a_conversation_that_shows_for_a_blink_on_the_way_to_another_was_not_seen(self):
        # A press in the panel brings Claude forward, still with the conversation it had open. The other one follows.
        # Before it Claude was behind another app, or nobody looked because nothing was unread.
        for name, before in (("behind", lambda: self.spend(30, front=False)), ("not asked", lambda: setattr(self, "now", self.now + 100))):
            with self.subTest(name):
                self.used = None
                self.turn("there")
                self.now += 1
                self.turn("here")
                self.reply("elsewhere")
                self.spend(10)
                before()
                self.reply("here")
                self.used = self.now
                self.now += .5
                self.front = True
                self.look()
                self.used = self.now + .5
                self.turn("there", self.now + 1)
                self.spend(LOOK)
                self.used = None
                self.spend(2 * SETTLE)
                self.assertEqual(self.unread(), ["elsewhere", "here"])
                self.store.read(CLAUDE)

    def test_a_record_that_is_half_written_is_read_at_the_next_look(self):
        self.turn("here")
        self.reply("here", self.now + 1)
        path = self.turn("there", self.now - 1)
        whole = path.read_text()
        path.write_text(whole[:20])
        self.spend(5)
        path.write_text(whole)
        self.spend(SETTLE + 5)
        self.assertEqual(self.unread(), [])

    def test_a_record_that_has_not_changed_is_not_read_again(self):
        self.turn("here", self.now - 5)
        self.reply("here", self.now + 1)
        self.look()
        with patch.object(Path, "read_bytes", side_effect=AssertionError("read again")):
            self.spend(20)

    # What the user wrote

    def test_what_was_said_before_the_user_wrote_is_read_at_once_wherever_they_wrote_it(self):
        self.record("here")
        self.reply("here")
        self.now += 5
        self.look()
        self.assertEqual(self.unread(), ["here"])
        self.line("here")
        self.reply("here", self.now + 3)
        self.front = False
        self.look()
        self.assertEqual([note.at for note in self.store.items(CLAUDE) if note.unread], [1_000_008.0])

    def test_a_line_written_while_claude_is_at_work_counts_too(self):
        self.record("here")
        self.reply("here")
        self.now += 5
        self.line("here", origin=None, type="attachment", attachment={"type": "queued_command", "origin": {"kind": "human"}})
        self.look()
        self.assertEqual(self.unread(), [])

    def test_a_line_that_waited_for_the_reply_does_not_say_that_the_reply_was_read(self):
        # Typed while Claude was at work, and written down only once the reply had come, with the time of that.
        self.record("here")
        self.queue("here", "enqueue", self.now - 20)
        self.reply("here")
        self.now += 5
        self.queue("here", "dequeue")
        self.line("here")
        self.look()
        self.assertEqual(self.unread(), ["here"])

    def test_each_of_several_lines_that_waited_counts_from_when_it_was_typed(self):
        self.record("here")
        self.queue("here", "enqueue", self.now - 20)
        self.queue("here", "enqueue", self.now - 10)
        self.reply("here")
        self.queue("here", "dequeue", self.now + 1)
        self.line("here", at=self.now + 1)
        self.reply("here", self.now + 30)
        self.queue("here", "dequeue", self.now + 31)
        self.line("here", at=self.now + 31)
        self.now += 40
        self.look()
        self.assertEqual(len(self.unread()), 2)

    def test_a_line_that_did_not_have_to_wait_counts_from_when_it_was_written(self):
        # It passes through the queue too, or not at all, as in the terminal.
        # What went through it before is over: a notice, another agent's message, or a line that was let in while Claude
        # was at work.
        for name, let_in, before in (("notice", "dequeue", dict(origin="task-notification")), ("message", "dequeue", dict(origin="peer", isMeta=True)),
                                     ("at work", "remove", None)):
            for how in ("enqueue", "dequeue"), ():
                with self.subTest(name, through=how):
                    self.now += SETTLE
                    self.record(name)
                    self.queue(name, "enqueue", self.now - 10)
                    self.queue(name, let_in, self.now - 9)
                    if before:
                        self.line(name, at=self.now - 9, **before)
                    self.reply(name)
                    self.now += 5
                    for what in how:
                        self.queue(name, what)
                    self.line(name)
                    self.look()
                    self.assertEqual(self.unread(), [])

    def test_the_latest_of_the_users_lines_counts_and_not_the_last_in_the_transcript(self):
        # Claude Code can write lines down anew, after later ones.
        self.record("here")
        self.reply("here")
        self.now += 5
        self.line("here")
        self.line("here", at=self.now - 100)
        self.look()
        self.assertEqual(self.unread(), [])

    def test_a_line_from_the_future_says_nothing(self):
        # Written while the computer's clock was ahead: it would call every reply read until that time comes.
        self.record("here")
        self.line("here", at=self.now + 3600)
        self.reply("here", self.now + 10)
        self.now += 20
        self.look()
        self.assertEqual(self.unread(), ["here"])
        self.line("here")
        self.look()
        self.assertEqual(self.unread(), [])

    def test_a_line_taken_in_before_the_clock_was_put_back_says_nothing_from_then_on(self):
        # Neither while its time is still to come nor once the clock has reached it.
        self.record("here")
        self.line("here")
        self.reply("elsewhere")
        self.reply("here", self.now - 5)
        self.look()
        self.assertEqual(self.unread(), ["elsewhere"])
        self.now -= 120
        self.reply("here", self.now + 1)
        self.spend(10, front=False)
        self.assertEqual(self.unread(), ["elsewhere", "here"])
        self.spend(200, front=False)
        self.assertEqual(self.unread(), ["elsewhere", "here"])

    def test_a_conversation_that_moved_to_another_folder_is_followed_there(self):
        self.record("here")
        self.line("here", at=self.now - 60)
        self.reply("here")
        self.look()
        self.now += 5
        self.write("here", folder="-made-up-worktree", type="user", origin={"kind": "human"})
        self.spend(AGAIN + LOOK, front=False)
        self.assertEqual(self.unread(), [])

    def test_a_transcript_that_was_cut_short_is_read_anew(self):
        self.record("here")
        for _ in range(9):
            self.line("here", origin=None)
        self.reply("here")
        self.look()
        self.now += 5
        (self.projects / "-made-up" / (self.names("here")[1] + ".jsonl")).unlink()
        self.line("here")
        self.look()
        self.assertEqual(self.unread(), [])

    def test_what_others_write_in_the_users_place_does_not_count(self):
        self.record("here")
        self.reply("here")
        self.now += 5
        self.line("here", origin="task-notification")
        self.line("here", origin="peer", isMeta=True)
        self.line("here", isMeta=True)
        self.line("here", origin=None)
        self.line("here", isSidechain=True)
        self.line("here", origin=None, message={"content": 'it says "human" and "origin"'})
        self.line("here", origin=None, type="attachment", attachment={"type": "queued_command", "origin": {"kind": "peer"}})
        self.line("here", origin=None, type="attachment", attachment="human")
        self.line("here", origin=None, type="attachment", attachment={"type": "file", "origin": {"kind": "human"}})
        with (self.projects / "-made-up" / (self.names("here")[1] + ".jsonl")).open("a") as file:
            file.write('"human", but no line of a transcript\n["human"]\n{"type": "user", "origin": {"kind": "human"}}\n')
            file.write('{"type": "user", "origin": {"kind": "human"}, "timestamp": "2099-')  # still being written
        self.look()
        self.assertEqual(self.unread(), ["here"])

    def test_an_answer_in_the_terminal_counts_for_a_conversation_the_desktop_app_does_not_list(self):
        session = self.names("terminal")[1]
        self.reply("terminal", target=session)
        self.now += 5
        self.look()
        self.assertEqual(self.unread(), ["terminal"])
        self.line("terminal")
        self.look()
        self.assertEqual(self.unread(), [])

    def test_a_line_that_is_still_being_written_counts_once_it_is_whole(self):
        self.record("here")
        self.reply("here")
        self.now += 5
        self.line("here")
        path = self.projects / "-made-up" / (self.names("here")[1] + ".jsonl")
        whole = path.read_text()
        path.write_text(whole[:40])
        self.look()
        self.assertEqual(self.unread(), ["here"])
        path.write_text(whole)
        self.look()
        self.assertEqual(self.unread(), [])

    def test_only_what_was_added_to_a_transcript_is_read_again(self):
        self.record("here")
        self.reply("here", self.now + 9)
        self.line("here")
        self.look()
        with patch.object(Path, "open", side_effect=AssertionError("read again")):
            self.look()


if __name__ == "__main__":
    unittest.main()
