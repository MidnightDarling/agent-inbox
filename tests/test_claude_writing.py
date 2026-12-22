"""What the user has seen of a conversation of Claude because they wrote in it."""
from pathlib import Path
from unittest.mock import patch

from tests.made_up_claude import CLAUDE, LOOK, MadeUpClaude
from claude_views import AGAIN, SETTLE


class Written(MadeUpClaude):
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

    def through(self, *steps):
        """What went through the queue of a conversation, each step with how many seconds ago it was. A line ends it here."""
        for what, ago in steps:
            if what in ("line", "notice"):
                self.line("here", origin="human" if what == "line" else "task-notification", at=self.now - ago)
            elif what == "reply":
                self.reply("here", self.now - ago)
            else:
                self.queue("here", what, self.now - ago)

    def left_unread(self):
        """How long ago the replies came that are still unread, the latest first."""
        self.look()
        return sorted(round(self.now - note.at) for note in self.store.items(CLAUDE) if note.unread)

    def test_a_line_that_says_when_it_was_sent_counts_from_then_whatever_the_queue_says(self):
        # Claude Code can hold a line back and put it into the queue only when the reply is there.
        for name, sent, before, left in (("held back", 135, (("enqueue", 1), ("dequeue", 1)), [10]),
                                         ("not held back", 1, (("enqueue", 1), ("dequeue", 1)), []),
                                         ("the queue says earlier", 2, (("enqueue", 50), ("enqueue", 5), ("dequeue", 1)), []),
                                         ("the queue does not say", 2, (("dequeue", 1),), []),
                                         ("without the queue", 20, (), [10])):
            with self.subTest(name):
                self.now += 10 * SETTLE
                self.record("here")
                self.through(("reply", 10), *before)
                self.line("here", at=self.now - 1, sentAtMs=int((self.now - sent) * 1000))
                self.assertEqual(self.left_unread(), left)
                self.store.read(CLAUDE)

    def test_a_line_that_says_nothing_sensible_of_when_it_was_sent_counts_as_one_that_says_nothing(self):
        for sent in "soon", True, -5, None, 0:
            with self.subTest(sent):
                self.now += SETTLE
                self.record("here")
                self.through(("reply", 20), ("enqueue", 15), ("reply", 10), ("dequeue", 1))
                self.line("here", at=self.now - 1, sentAtMs=sent)
                self.assertEqual(self.left_unread(), [10])
                self.store.read(CLAUDE)

    def test_what_the_app_writes_by_itself_under_the_users_name_does_not_count(self):
        # After the computer slept, it goes on without anybody being there.
        self.record("here")
        self.reply("here")
        self.now += 5
        self.line("here", turnOrigin="auto_continuation")
        self.look()
        self.assertEqual(self.unread(), ["here"])
        self.line("here", turnOrigin="human")
        self.look()
        self.assertEqual(self.unread(), [])

    def test_what_came_into_the_queue_after_a_line_does_not_make_the_line_later(self):
        # The line was typed before the reply had come. A notice joined it in the queue after that, before either was let out.
        self.record("here")
        self.line("here", at=self.now - 900, uuid="made-up")
        self.through(("enqueue", 30), ("reply", 10), ("enqueue", 5), ("dequeue", 1))
        # What was taken in while Claude was at work changes nothing. It is not one of those let out.
        self.line("here", origin=None, type="attachment", attachment={"type": "queued_command", "origin": {"kind": "peer"}})
        # Nor is an old line that is copied there.
        self.line("here", at=self.now - 900, uuid="made-up")
        self.through(("line", 1), ("dequeue", 0), ("notice", 0))
        self.assertEqual(self.left_unread(), [10])

    def test_lines_let_out_together_each_count_from_when_they_were_put_in(self):
        for first in "line", "notice":
            with self.subTest(first):
                self.now += SETTLE
                self.record("here")
                self.through(("reply", 40), ("enqueue", 30), ("reply", 25), ("enqueue", 20), ("reply", 10),
                             ("dequeue", 1), ("dequeue", 1), (first, 1), ("line", 1))
                self.assertEqual(self.left_unread(), [10])
                self.store.read(CLAUDE)

    def test_a_line_let_out_at_once_with_another_counts(self):
        self.record("here")
        self.through(("reply", 10), ("enqueue", 1), ("enqueue", 1), ("dequeue", 1), ("dequeue", 1), ("notice", 1), ("line", 1))
        self.assertEqual(self.left_unread(), [])

    def test_a_line_with_a_picture_counts(self):
        self.record("here")
        self.reply("here")
        self.now += 5
        self.line("here", message={"content": [{"type": "image"}, {"type": "text", "text": "a line"}]})
        self.assertEqual(self.left_unread(), [])

    def test_a_line_whose_place_in_the_queue_is_not_known_says_nothing(self):
        # It was put there before the part of the transcript that is looked through.
        self.record("here")
        self.through(("reply", 10), ("dequeue", 1), ("line", 1))
        self.assertEqual(self.left_unread(), [10])

    def test_what_left_the_queue_before_does_not_hold_back_a_line(self):
        # A line that was taken in while Claude was at work, or that the user took back.
        for left in "remove", "popAll", "popOne":
            with self.subTest(left):
                self.now += SETTLE
                self.record("here")
                self.through(("enqueue", 50), (left, 45), ("reply", 40), ("enqueue", 30), ("reply", 10), ("dequeue", 1), ("line", 1))
                self.assertEqual(self.left_unread(), [10])
                self.store.read(CLAUDE)

    def test_of_several_the_earliest_is_taken_to_wait_still_when_one_of_them_leaves(self):
        for left in "remove", "popAll", "popOne":
            with self.subTest(left):
                self.now += 2 * SETTLE
                self.record("here")
                self.through(("reply", 60), ("enqueue", 50), ("reply", 45), ("enqueue", 40), (left, 39), ("reply", 10), ("dequeue", 1), ("line", 1))
                self.assertEqual(self.left_unread(), [10, 45])
                self.store.read(CLAUDE)

    def test_a_second_tells_whether_a_line_had_to_wait(self):
        for waited, left in (0.8, []), (1.2, [20]):
            with self.subTest(waited):
                self.now += SETTLE
                self.record("here")
                self.through(("enqueue", 50), ("reply", 20), ("enqueue", 10), ("dequeue", 10 - waited), ("line", 10 - waited))
                self.assertEqual(self.left_unread(), left)
                self.store.read(CLAUDE)

    def test_what_was_left_behind_does_not_hold_back_a_line_that_did_not_have_to_wait(self):
        # In the queue when Claude was quit, or let out and never written down, as many commands are.
        for left in (), (("dequeue", 45),):
            with self.subTest(left):
                self.now += SETTLE
                self.record("here")
                self.through(("enqueue", 50), *left, ("reply", 40), ("enqueue", 30), ("dequeue", 30), ("line", 30))
                self.assertEqual(self.left_unread(), [])
                # Nor one after it that had to.
                self.through(("reply", 25), ("enqueue", 20), ("reply", 10), ("dequeue", 1), ("line", 1))
                self.assertEqual(self.left_unread(), [10])
                self.store.read(CLAUDE)

    def test_a_line_counts_from_when_it_was_written_where_the_queue_says_later(self):
        # The computer's clock was put back in between.
        self.record("here")
        self.through(("reply", 10), ("enqueue", -300), ("dequeue", 1), ("line", 1))
        self.assertEqual(self.left_unread(), [])

    def test_a_line_that_waited_does_not_become_later_when_it_is_written_down_anew(self):
        # When a conversation is taken up again, Claude Code may copy lines to the end, with their time and without the queue.
        self.record("here")
        self.through(("enqueue", 30), ("reply", 10), ("dequeue", 1))
        for _ in range(2):
            self.line("here", at=self.now - 1, uuid="made-up")
            self.assertEqual(self.left_unread(), [10])

    def test_what_others_write_under_the_users_name_does_not_count(self):
        # Versions 2.1.2xx of Claude Code put it on what another conversation sent and on what a scheduled task begins with.
        self.record("here")
        self.reply("here")
        self.now += 5
        for words in '<cross-session-message from="another">a line</cross-session-message>', '\n<scheduled-task name="made up">a line</scheduled-task>':
            self.line("here", message={"content": words})
            self.line("here", message={"content": [{"type": "text", "text": words}]})
            self.line("here", origin=None, type="attachment", attachment={"type": "queued_command", "prompt": words, "origin": {"kind": "human"}})
        self.look()
        self.assertEqual(self.unread(), ["here"])
        # They may well write about one.
        self.line("here", message={"content": "what is a <scheduled-task>?"})
        self.look()
        self.assertEqual(self.unread(), [])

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

    def test_a_line_from_the_future_does_not_undo_the_one_before_it(self):
        self.record("here")
        self.reply("here")
        self.line("here", at=self.now + 2)
        self.line("here", at=self.now + 90000)
        self.now += 5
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
        path = self.projects / "-made-up" / (self.names("here")[1] + ".jsonl")
        path.unlink()
        self.line("here")
        self.look()
        self.assertEqual(self.unread(), [])
        # What was in its queue before, or let out of it, is forgotten.
        for before, after in (((("enqueue", 3),), (("enqueue", 30), ("reply", 10), ("dequeue", 1), ("line", 1))),
                              ((("enqueue", 3), ("dequeue", 1)), (("line", 30), ("reply", 10)))):
            with self.subTest(before):
                self.now += 5
                self.through(*before, ("reply", 1))
                for _ in range(9):
                    self.line("here", origin=None)
                self.assertEqual(self.left_unread(), [1])
                self.now += 60
                path.unlink()
                self.through(("reply", 40), *after)
                self.assertEqual(self.left_unread(), [10])
                self.store.read(CLAUDE)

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

    def test_a_line_of_an_unknown_shape_is_passed_over(self):
        self.record("here")
        self.reply("here")
        self.now += 5
        for message in "a line", {"content": ["a line"]}, {"content": [{"type": "text"}]}:
            self.line("here", message=message)
        self.queue("here", "enqueue")
        self.queue("here", "of another version")
        self.look()
        self.assertEqual(self.unread(), ["here"])
        self.queue("here", "dequeue")
        self.line("here")
        self.look()
        self.assertEqual(self.unread(), [])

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
