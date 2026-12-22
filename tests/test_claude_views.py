"""What the user has seen of Claude where the system does not tell the title of its window."""
from pathlib import Path
from unittest.mock import patch

from tests.made_up_claude import CLAUDE, LOOK, MadeUpClaude
from claude_views import GAP, SETTLE


class InFront(MadeUpClaude):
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

    def test_a_conversation_that_is_only_open_has_not_been_read(self):
        # The user looks at another part of Claude's window, or at nothing of it, with the conversation still open.
        self.turn("here")
        self.reply("here", self.now + 1)
        self.spend(600, box=False)
        self.assertEqual(self.unread(), ["here"])
        self.spend(LOOK * 3)
        self.spend(SETTLE, box=False)
        self.assertEqual(self.unread(), [], "read, once the pointer was in its text box")

    def test_a_pointer_that_only_crosses_the_text_box_says_nothing(self):
        self.turn("here")
        self.reply("here", self.now + 1)
        for _ in range(4):
            self.spend(LOOK * 4, box=False)
            self.spend(LOOK)
        self.spend(2 * SETTLE, box=False)
        self.assertEqual(self.unread(), ["here"])

    def test_a_pointer_that_was_left_in_the_text_box_says_nothing_until_the_user_is_back(self):
        self.turn("here")
        self.spend(30)
        self.used = self.now
        self.reply("here", self.now + 60)
        self.spend(600)
        self.assertEqual(self.unread(), ["here"])
        self.used = None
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
