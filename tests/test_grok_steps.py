"""What a bot of Grok said on its way to a reply, and that it is at work until its first word, read from a made-up copy of its app's records."""
import json
import os
import unittest
from unittest.mock import patch

import grok_steps
from .test_grok import ACCOUNT, BOT, OTHER, SAVED_AS, SECOND, SECOND_SAVED_AS, GrokPanel, bot, filed

NOW = 1_800_000_000


def asks(name, at, request="r1", **more):
    return {"kind": "message", "id": name, "role": "user", "content": "a secret wish", "isStreaming": False, "timestampMs": at * 1000, "requestId": request, **more}


def says(name, at, words="Done.", request="r1", **more):
    return {"kind": "send-message", "id": name, "message": {"type": "text", "content": words}, "timestampMs": at * 1000, "requestId": request, **more}


class Chats(GrokPanel):
    def chat(self, *entries, sid=BOT, account=SAVED_AS, version=1):
        file, text = filed(f"sand.client.slice.account.{account}.transcript.replicas.{sid}", json.dumps({"schemaVersion": version, "value": {"entries": list(entries)}}))
        (self.root / file).write_text(text, "utf8")
        return self.root / file


class Behind(Chats):
    def told(self, message="a3", sid=BOT):
        work = grok_steps.behind(f"x:{sid}:{message}")
        return work and [(stage["kind"], stage["said"], stage["took"]) for stage in work["stages"]]

    def test_what_it_said_before_in_the_same_turn_makes_the_way(self):
        self.chat(says("a0", 50, "Before.", "r0"), asks("u1", 100), says("a1", 110, "I look at the weather. Then more."), says("a2", 170, "**The picture is drawn.**"), says("a3", 200))
        self.assertEqual(self.told(), [("past", "I look at the weather", 60), ("past", "The picture is drawn", 30)])
        work = grok_steps.behind(f"x:{BOT}:a3")
        self.assertEqual((work["model"], work["calls"], work["earlier"], work["took"], work["ended"], work["waits"]), ("", 0, 0, 100, 200, False))
        self.assertNotIn("secret", json.dumps(work))

    def test_a_reply_that_was_all_it_said_has_no_way(self):
        self.chat(asks("u1", 100), says("a3", 200))
        self.assertIsNone(self.told())

    def test_only_the_last_few_words_are_shown(self):
        self.chat(asks("u1", 100), *(says(f"b{n}", 110 + n, f"Step {n}.") for n in range(8)), says("a3", 200))
        self.assertEqual([said for _, said, _ in self.told()], [f"Step {n}" for n in range(3, 8)])

    def test_cards_without_words_and_damaged_entries_are_passed_over(self):
        self.chat(None, 7, {}, asks("u1", 100), says("a1", 110, "I look."), says("b1", 120, message={"type": "widget", "widget": {}}), says("b2", 130, message=None), says("b3", "x"), says("b4", 140, 7), says("a3", 200))
        self.assertEqual(self.told(), [("past", "I look", 90)])

    def test_only_text_is_taken_for_words_and_a_link_alone_is_none(self):
        self.chat(asks("u1", 100), says("a1", 110, "I look."), says("b1", 120, message={"type": "code", "content": "a secret"}), says("b2", 130, "https://secret.example/x"), says("a3", 200))
        self.assertEqual(self.told(), [("past", "I look", 90)])

    def test_a_reply_is_found_in_the_chat_of_any_team(self):
        old = self.chat(asks("u1", 100), says("a1", 110, "I look."), says("a3", 200))
        new = self.chat(says("z1", 300), account=f"{SAVED_AS}.team.made")
        os.utime(old, (100, 100))
        os.utime(new, (300, 300))
        self.assertEqual(self.told(), [("past", "I look", 90)])

    def test_what_leads_nowhere_has_none(self):
        self.assertIsNone(self.told(), "no chat is kept of this bot")
        self.chat(asks("u1", 100), says("a1", 110, "I look."), says("a3", 200, request=None))
        for key in (f"x:{BOT}:a3", f"x:{BOT}:gone", f"x:{OTHER}:a3", "x:../escape:a3", "x:", f"g:{BOT}:a3"):
            self.assertIsNone(grok_steps.behind(key), key)

    def test_a_chat_of_another_account_is_not_read(self):
        self.chat(asks("u1", 100), says("a1", 110, "I look."), says("a3", 200), account="other%40example%7C2")
        self.assertIsNone(self.told())


class Working(Chats):
    def setUp(self):
        super().setUp()
        self.now = NOW
        self.working = grok_steps.Working(clock=lambda: self.now)
        self.write(bot(), bot(OTHER, name="Other"))

    def test_from_the_users_word_to_its_first_a_bot_is_at_work(self):
        self.chat(says("a0", NOW - 99, "Before.", "r0"), asks("u1", NOW - 5))
        [one] = self.working.look()
        self.assertEqual((one["id"], one["app"], one["thread"], one["title"], one["at"]), (f"live:{BOT}", "grok", BOT, "Helper", NOW - 5))
        self.assertEqual([(stage["kind"], stage["does"]) for stage in one["work"]["stages"]], [("here", "work")])
        self.assertNotIn("secret", json.dumps(one))
        self.chat(says("a0", NOW - 99, "Before.", "r0"), asks("u1", NOW - 5), says("a1", NOW - 1, "I look."))
        self.assertEqual(self.working.look(), [], "whether more is to come nobody can tell")

    def test_one_that_stays_silent_is_not_at_work_for_good(self):
        self.chat(asks("u1", NOW - 5))
        self.assertEqual(len(self.working.look()), 1)
        self.now += 180
        self.assertEqual(self.working.look(), [])

    def test_a_card_is_an_answer_as_well(self):
        for answer in (says("a1", NOW - 1, message={"type": "widget"}), says("a1", NOW - 1, request=None), says("a1", "x"), {"kind": "message", "id": "a1", "role": "assistant", "content": "Done."}, {"kind": "mcp-app", "id": "a1"}):
            self.chat(asks("u1", NOW - 5), answer)
            self.assertEqual(self.working.look(), [], answer)
        for none in ({"kind": "event", "id": "e1"}, {"kind": "user-attachment", "id": "f1"}, None):
            self.chat(asks("u1", NOW - 5), none)
            self.assertEqual(len(self.working.look()), 1, none)

    def test_a_word_to_another_of_two_messages_ends_it_as_well(self):
        self.chat(asks("u1", NOW - 9), asks("u2", NOW - 5, "r2"), says("a1", NOW - 1))
        self.assertEqual(self.working.look(), [], "Grok answers only the last of two, and seldom under another turn")

    def test_the_last_one_first_and_none_whose_replies_are_not_shown(self):
        self.chat(asks("u1", NOW - 9))
        self.chat(asks("u1", NOW - 5), sid=OTHER)
        self.assertEqual([one["thread"] for one in self.working.look()], [OTHER, BOT])
        self.write(bot(isHiddenFromSidebar=True), bot(OTHER, notifyOnUpdatesEnabled=False))
        self.assertEqual(self.working.look(), [])

    def test_a_clock_that_runs_ahead_sets_no_time_in_the_future(self):
        self.chat(asks("u1", NOW + 2))
        self.assertEqual((self.working.look()[0]["at"], self.working.look()[0]["work"]["began"]), (NOW, NOW))
        self.now += 1
        self.assertEqual(self.working.look()[0]["at"], NOW, "nor does it move with every look")
        self.chat(asks("u1", NOW + 9000))
        self.assertEqual(self.working.look(), [])

    def test_a_chat_in_which_nothing_was_written_is_not_read_again(self):
        path = self.chat(asks("u1", NOW - 5))
        self.working.look()
        with patch.object(grok_steps, "entries", side_effect=AssertionError("read")):
            self.assertEqual(len(self.working.look()), 1)
            os.utime(path, (NOW, NOW))
            with self.assertRaises(AssertionError):
                self.working.look()

    def test_a_chat_caught_half_written_leaves_what_was_known(self):
        path = self.chat(asks("u1", NOW - 5))
        self.assertEqual(len(self.working.look()), 1)
        path.write_text(path.read_text("utf8")[:-9], "utf8")
        self.assertEqual(len(self.working.look()), 1)

    def test_a_file_that_cannot_be_read_just_then_takes_nobody_away(self):
        self.chat(asks("u1", NOW - 5))
        path = self.chat(asks("u1", NOW - 9), sid=OTHER)
        self.assertEqual(len(self.working.look()), 2)
        rows = self.write(bot(), bot(OTHER, name="Other"))
        whole = rows.read_text("utf8")
        rows.write_text(whole[:-20], "utf8")
        self.assertEqual(len(self.working.look()), 2, "the list of the bots")
        rows.write_text(whole, "utf8")
        os.utime(path, (NOW, NOW))
        real = grok_steps.entries
        with patch.object(grok_steps, "entries", lambda one: (_ for _ in ()).throw(PermissionError()) if one == path else real(one)):
            self.assertEqual(len(self.working.look()), 2, "the chat of one")
            self.assertEqual([one["thread"] for one in grok_steps.Working(clock=lambda: self.now).look()], [BOT], "which hides no other")

    def test_the_folder_is_gone_through_once_for_all_bots(self):
        self.write(*(bot(f"b{n}") for n in range(30)))
        self.chat(asks("u1", NOW - 5), sid="b7")
        with patch.object(grok_steps.grok, "saved", side_effect=grok_steps.grok.saved) as saved, patch.object(grok_steps.grok, "chats", side_effect=grok_steps.grok.chats) as chats:
            self.assertEqual(len(self.working.look()), 1)
        self.assertEqual((chats.call_count, saved.call_count), (1, 1), "and once for their list")

    def seen(self):
        return [(one["title"], one["at"]) for one in self.working.look()]

    def test_of_another_account_nothing_stands_while_its_files_are_half_written(self):
        """The same bot in both accounts, under two names."""
        for half in ("list", "chat"):
            with self.subTest(half):
                self.working = grok_steps.Working(clock=lambda: self.now)
                self.sign_in(ACCOUNT)
                self.write(bot(name="Mine"))
                self.chat(asks("u1", NOW - 10))
                self.assertEqual(self.seen(), [("Mine", NOW - 10)])
                files = {"list": self.write(bot(name="Theirs"), account=SECOND_SAVED_AS), "chat": self.chat(asks("u1", NOW - 3), account=SECOND_SAVED_AS)}
                whole = files[half].read_text("utf8")
                files[half].write_text(whole[:-9], "utf8")
                self.sign_in(SECOND)
                self.assertEqual(self.seen(), [], "neither the name nor the time of the account before")
                files[half].write_text(whole, "utf8")
                self.assertEqual(self.seen(), [("Theirs", NOW - 3)])
                files[half].write_text(whole[:-9], "utf8")
                self.assertEqual(self.seen(), [("Theirs", NOW - 3)], "within one account what was known stands")

    def test_an_account_that_changes_during_a_look_is_not_mixed_with_the_one_before(self):
        self.write(bot(name="Mine"))
        self.chat(asks("u1", NOW - 10))
        self.write(bot(name="Theirs"), account=SECOND_SAVED_AS)
        self.chat(asks("u1", NOW - 3), account=SECOND_SAVED_AS)
        with patch.object(grok_steps.grok, "signed_in", side_effect=[ACCOUNT, SECOND, SECOND, SECOND]):
            self.assertEqual(self.seen(), [("Mine", NOW - 10)])
            self.assertEqual(self.seen(), [("Theirs", NOW - 3)])

    def test_a_half_written_chat_of_another_team_does_not_take_the_time_of_the_one_before(self):
        old = self.chat(asks("u1", NOW - 10))
        os.utime(old, (100, 100))
        self.assertEqual(self.seen(), [("Helper", NOW - 10)])
        new = self.chat(asks("u1", NOW - 3), account=f"{SAVED_AS}.team.made")
        new.write_text(new.read_text("utf8")[:-9], "utf8")
        self.assertEqual(self.seen(), [])

    def test_signed_out_nobody_is_at_work(self):
        self.chat(asks("u1", NOW - 5))
        self.sign_in(None)
        self.assertEqual(self.working.look(), [])


if __name__ == "__main__":
    unittest.main()
