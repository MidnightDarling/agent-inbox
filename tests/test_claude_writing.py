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
