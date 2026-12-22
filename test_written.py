"""Synthetic Claude transcripts. No installed clients required."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("APPDATA", tempfile.gettempdir())
import receipts
import written
from feeds import Store


class WrittenAfterwards(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.now = 1000
        for change in (patch.object(written, "CLAUDE", self.root/"projects"),
                       patch.object(receipts, "DESKTOP", self.root/"desktop"),
                       patch("receipts.claude_foreground", return_value=None),
                       patch("written.time.time", side_effect=lambda: self.now)):
            change.start()
            self.addCleanup(change.stop)
        self.store = Store(":memory:")
        self.addCleanup(self.store.c.close)
        self.reader = receipts.Receipts()
        # A terminal session. Its replies are filed under the name of its transcript.
        self.session = self.target = str(uuid4())
        self.path = self.root/"projects"/"-demo"/(self.session+".jsonl")
        self.path.parent.mkdir(parents=True)
        self.record("assistant", 1)

    def reply(self, at, target=None):
        with self.store.c:
            self.store.c.execute("INSERT INTO notes VALUES (2,?,?,'Demo','',?,1)",
                                 (f"c:{target}:{at}", target or self.target, at))

    def record(self, kind, at, **entry):
        when = datetime.fromtimestamp(at, timezone.utc).isoformat()
        with self.path.open("a", encoding="utf8") as file:
            file.write(json.dumps({"type": kind, "timestamp": when, **entry})+"\n")

    def typed(self, at, by="human", **entry):
        self.record("user", at, origin={"kind": by}, message={"content": "a line"}, **entry)

    def in_the_desktop_app(self, **record):
        self.target = "local_"+self.session
        path = self.root/"desktop"/"user"/"account"/(self.target+".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"sessionId": self.target, "title": "Demo", **record}))

    def unread(self):
        self.reader.sync(self.store, 2)
        return sorted(note.at for note in self.store.items(2) if note.unread)

    def test_a_line_in_the_terminal_reads_what_came_before_it(self):
        other = str(uuid4())
        self.reply(10)
        self.reply(30)
        self.reply(5, other)
        self.assertEqual(self.unread(), [5, 10, 30])
        self.typed(20)
        self.assertEqual(self.unread(), [5, 30])

    def test_a_line_in_the_desktop_app_counts_without_a_new_focus_time(self):
        # The app doesn't record a new focus time while the user stays in the conversation.
        self.in_the_desktop_app(cliSessionId=self.session, lastFocusedAt=1000)
        self.reply(10)
        self.reply(30)
        self.assertEqual(self.unread(), [10, 30])
        self.typed(20)
        self.assertEqual(self.unread(), [30])
        self.in_the_desktop_app(cliSessionId=self.session)
        self.typed(40)
        self.assertEqual(self.unread(), [])

    def test_a_damaged_record_does_not_lead_to_other_transcripts(self):
        self.typed(20)
        self.in_the_desktop_app()
        self.reply(10)
        for name in ("*", None, 5):
            self.in_the_desktop_app(cliSessionId=name)
            self.assertEqual(self.unread(), [10])

    def test_only_what_the_user_wrote_counts(self):
        self.reply(10)
        self.typed(20, by="task-notification")
        self.typed(20, isSidechain=True)
        self.typed(20, isMeta=True)
        self.record("user", 20, message={"content": "an older version doesn't say who wrote this"})
        self.record("user", 20, origin="human", message={"content": "damaged"})
        self.assertEqual(self.unread(), [10])

    def test_a_line_that_waited_for_the_reply_does_not_read_it(self):
        self.reply(10)
        self.reply(30)
        self.record("queue-operation", 20, operation="enqueue")
        self.record("queue-operation", 31, operation="dequeue")
        self.typed(31)
        self.assertEqual(self.unread(), [30], "typed at 20, before the reply came")
        self.typed(40)
        self.assertEqual(self.unread(), [])

    def test_a_line_taken_up_before_the_reply_counts_from_when_it_was_typed(self):
        self.reply(10)
        self.reply(21)
        self.reply(30)
        self.record("queue-operation", 20, operation="enqueue")
        self.typed(22)
        self.record("queue-operation", 25, operation="remove")
        self.record("attachment", 20, attachment={"type": "queued_command", "origin": {"kind": "human"}})
        self.assertEqual(self.unread(), [30], "the latest line counts, not the last one in the file")
        self.record("attachment", 40, attachment={"type": "queued_command", "origin": {"kind": "human"}})
        self.assertEqual(self.unread(), [])

    def test_a_half_written_line_counts_once_it_is_whole(self):
        self.reply(10)
        self.typed(20)
        whole = self.path.read_bytes()
        self.path.write_bytes(whole[:-9])
        self.assertEqual(self.unread(), [10])
        self.path.write_bytes(whole)
        self.assertEqual(self.unread(), [])

    def test_a_transcript_is_read_on_and_only_when_it_has_grown(self):
        self.reply(10)
        self.assertEqual(self.unread(), [10])
        with patch.object(Path, "open", side_effect=AssertionError("Nothing new to read")):
            self.assertEqual(self.unread(), [10])
            self.now += written.AGAIN
            self.assertEqual(self.unread(), [10])
        self.typed(20)
        self.assertEqual(self.unread(), [])

    def test_a_transcript_that_was_replaced_by_a_shorter_one_is_read_again(self):
        self.reply(10)
        self.typed(5)
        self.typed(6)
        self.assertEqual(self.unread(), [10])
        self.path.write_bytes(b"")
        self.typed(20)
        self.assertEqual(self.unread(), [])

    def test_a_conversation_is_followed_to_another_folder(self):
        self.reply(10)
        self.typed(5)
        self.assertEqual(self.unread(), [10])
        folder = self.root/"projects"/"-demo-worktree"
        folder.mkdir()
        self.path = self.path.rename(folder/self.path.name)
        self.typed(20)
        self.assertEqual(self.unread(), [10])
        self.now += written.AGAIN
        self.assertEqual(self.unread(), [])

    def test_only_the_end_of_a_long_transcript_is_searched(self):
        self.reply(10)
        self.typed(20)
        for at in range(21, 40):
            self.record("assistant", at)
        with patch.object(written, "TAIL", 500):
            self.assertEqual(self.unread(), [10])
        self.typed(50)
        self.assertEqual(self.unread(), [])

    def test_a_line_from_the_future_does_not_count(self):
        self.reply(10)
        self.reply(30)
        self.typed(20)
        self.typed(self.now+100)
        self.assertEqual(self.unread(), [30])

    def test_nothing_is_kept_from_before_the_clock_was_set_back(self):
        self.typed(900)
        self.reply(950)
        self.assertEqual(self.unread(), [950])
        self.now = 500
        self.reply(510)
        self.assertEqual(self.unread(), [510, 950])


if __name__ == "__main__":
    unittest.main()
