"""When the pointer in Claude's text box tells that a conversation was read, and when it does not."""
from unittest.mock import patch

from tests.made_up_claude import CLAUDE, LOOK, MadeUpClaude
from claude_views import GLANCE, SETTLE


class TextBox(MadeUpClaude):
    def test_a_conversation_that_is_only_open_has_not_been_read(self):
        # The user looks at another part of Claude's window, or at nothing of it, with the conversation still open.
        self.turn("here")
        self.reply("here", self.now + 1)
        self.spend(600, box=False)
        self.assertEqual(self.unread(), ["here"])
        self.spend(LOOK * 3)
        self.spend(SETTLE, box=False)
        self.assertEqual(self.unread(), [], "read, once the pointer was in its text box")

    def test_a_pointer_that_is_put_into_the_text_box_and_rests_there_counts(self):
        self.turn("here")
        self.reply("here", self.now + 1)
        self.spend(30, box=False)
        # The user moves the pointer into the box and reads on without touching anything.
        self.used = self.now + 1
        later = self.now + 2
        self.reply("here", later)
        self.spend(SETTLE + 10)
        self.assertEqual([note.at for note in self.store.items(CLAUDE) if note.unread], [later], "it has not been seen for that")
        with patch("claude_views.Turn", side_effect=AssertionError("worked out again, and nobody did anything")):
            self.spend(600)

    def test_claude_that_comes_up_by_itself_over_a_pointer_left_lying_says_nothing(self):
        # Its text box is where the pointer lies then, and nobody has done anything.
        self.turn("here")
        self.reply("here", self.now + 1)
        self.spend(60, front=False)
        self.used = self.now - 10
        self.spend(600)
        self.assertEqual(self.unread(), ["here"])
        self.used = None
        self.spend(SETTLE + 10)
        self.assertEqual(self.unread(), [], "read, once the user is there")

    def test_what_was_done_before_anybody_looked_does_not_tell_where_the_pointer_was_put(self):
        # Nothing was unread, so nobody asked. By the first look the pointer lies in the box, and is not known to have been put there.
        self.turn("here", self.now - 100)
        self.reply("here", self.now - 5)
        self.used = self.now - 1
        self.spend(600)
        self.assertEqual(self.unread(), ["here"])

    def test_a_pointer_that_only_crosses_the_text_box_says_nothing(self):
        self.turn("here")
        self.reply("here", self.now + 1)
        for _ in range(4):
            self.spend(LOOK * 4, box=False)
            self.spend(LOOK)
        self.spend(LOOK, box=False)
        self.box = True
        for _ in range(2):  # Nor where two looks right after each other see it there.
            self.now += GLANCE / 3
            self.look()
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
