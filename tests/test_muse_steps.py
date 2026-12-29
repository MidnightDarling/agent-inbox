"""Which model gave a reply of Muse, and what it does in its browser, read from a made-up copy of its app's file."""
import json
import unittest
from unittest.mock import patch

import muse_steps
from .test_muse import Kept, said, wrote

NOTED = {"finalModel": "Muse Wonder", "serverStartedAtMs": 100_000, "serverCompletedAtMs": 404_000}


def browses(name, at, steps, until, status="Running", **more):
    """The card of a task in Muse's browser, begun at `at` and last changed at `until`."""
    task = {"status": status, "step_count": steps, "updated_at_ms": until * 1000, "title": "a secret title",
            "current_site": {"url": "https://secret.example", "page_title": "a secret page"}, **more}
    return said(name, at, "", ended=None, presentationCarrier=True, widgets=[{"kind": "browser_task", "displayText": "a secret", "data": {"browserTask": task}}])


def answers(name, at, ended=1):
    return said(name, at, ended=None, analytics={"finalModel": "Muse Wonder", "serverStartedAtMs": at * 1000, "serverCompletedAtMs": (at + ended) * 1000})


class Behind(Kept):
    def test_the_model_that_gave_a_reply_and_the_time_it_took_are_told(self):
        self.write(said("a1", 100, analytics=NOTED, ended=None), said("a2", 500, analytics={"finalModel": "Muse Wonder"}, ended=None), said("a3", 600),
                   said("a4", 700, analytics={**NOTED, "serverStartedAtMs": 500_000}, ended=None), said("a5", 800, analytics={"finalModel": 7}, ended=None))
        self.assertEqual(muse_steps.behind("m:a1"), {"model": "Muse Wonder", "calls": 0, "took": 304, "stages": []})
        self.assertEqual([muse_steps.behind(f"m:{name}") and muse_steps.behind(f"m:{name}")["took"] for name in ("a2", "a4")], [None, None])
        self.assertEqual([muse_steps.behind(key) for key in ("m:a3", "m:a5", "m:gone")], [None] * 3)

    def test_what_it_did_in_its_browser_is_counted_and_the_time_runs_from_there(self):
        self.write(wrote("u1", 100), answers("a1", 110), browses("b1", 120, 40, 400, "Completed"), answers("a2", 420))
        work = muse_steps.behind("m:a2")
        self.assertEqual([(stage["kind"], stage["does"], stage["count"], stage["took"]) for stage in work["stages"]], [("past", "web", 40, 280)])
        self.assertEqual((work["model"], work["calls"], work["took"]), ("Muse Wonder", 40, 301))
        self.assertEqual(muse_steps.behind("m:a1")["stages"], [], "it had answered before")

    def test_nothing_but_the_number_of_steps_and_the_times_is_told(self):
        self.write(browses("b1", 120, 4, 400, "Completed"), answers("a2", 420))
        self.assertNotIn("secret", json.dumps(muse_steps.behind("m:a2")))

    def test_a_task_counts_for_the_reply_that_came_after_its_last_step(self):
        self.write(browses("b1", 120, 3, 150), answers("a1", 130), answers("a2", 160), answers("a3", 170))
        self.assertEqual([muse_steps.behind(f"m:{name}")["calls"] for name in ("a1", "a2", "a3")], [0, 3, 0])

    def test_one_that_was_left_behind_counts_for_nothing_the_user_asked_later(self):
        for status, wrote_at in (("Running", 300), ("Completed", 300), ("Superseded", 155)):
            self.write(browses("b1", 120, 3, 150, status), wrote("u1", wrote_at), browses("b2", 310, 5, 360), wrote("u2", 330), answers("a1", 400))
            self.assertEqual(muse_steps.behind("m:a1")["calls"], 5, status)

    def test_what_the_user_adds_just_before_the_answer_takes_no_step_from_it(self):
        for status in ("Completed", "Running"):
            self.write(browses("b1", 120, 40, 400, status), wrote("u1", 405), answers("a1", 420))
            self.assertEqual(muse_steps.behind("m:a1")["calls"], 40, status)

    def test_a_card_that_is_touched_long_afterwards_still_belongs_to_the_reply_it_led_to(self):
        self.write(browses("b1", 120, 40, 4300, "Completed", latest_screenshot={"updated_at_ms": 400_000, "url": "a secret"}), answers("a1", 420), wrote("u1", 500), answers("a2", 510))
        work = muse_steps.behind("m:a1")
        self.assertEqual((work["calls"], work["took"], work["stages"][0]["took"]), (40, 301, 280))
        self.assertEqual(muse_steps.behind("m:a2")["calls"], 0)
        self.assertNotIn("secret", json.dumps(work))
        self.write(browses("b1", 120, 40, 4300, "Completed", latest_screenshot={"updated_at_ms": 400_000}), answers("a1", 130), answers("a2", 420))
        self.assertEqual([muse_steps.behind(f"m:{name}")["calls"] for name in ("a1", "a2")], [0, 40], "a word in between was said before its last step")
        self.write(browses("b1", 120, 40, 4300, "Completed"), answers("a1", 420))
        self.assertEqual(muse_steps.behind("m:a1")["calls"], 40, "also without the time of its last picture")

    def test_without_the_time_of_its_last_picture_a_task_that_is_over_stays_with_the_reply_that_followed_it(self):
        def calls(*messages):
            self.write(*messages)
            return [muse_steps.behind("m:" + one["id"])["calls"] for one in messages if one["id"].startswith("a")]
        for status in ("Running", "Completed"):
            self.assertEqual(calls(browses("b1", 120, 40, 400, status), answers("a1", 130), answers("a2", 420)), [0, 40], status)
            self.assertEqual(calls(browses("b1", 120, 40, 400, status), answers("a1", 130), wrote("u1", 405), answers("a2", 420)), [0, 40], status)
        touched = browses("b1", 120, 40, 4300, "Completed")
        self.assertEqual(calls(touched, answers("a1", 130), answers("a2", 420)), [0, 40], "touched later than any reply: the last before the user wrote")
        self.assertEqual(calls(touched, answers("a1", 130), answers("a2", 420), wrote("u1", 500), answers("a3", 510)), [0, 40, 0])
        self.assertEqual(calls(touched, answers("a1", 420), wrote("u1", 4900), answers("a2", 4910)), [40, 0], "nor one that was asked for long after")
        self.assertEqual(calls(touched, wrote("u1", 405), answers("a1", 420)), [40])
        for before in ((), (wrote("u1", 500), answers("a2", 510))):
            self.assertEqual(calls(touched, answers("a1", 420), *before, wrote("u2", 4350), answers("a3", 4360))[::len(before) or 1], [40, 0], "nor one to what the user wrote as it was touched")
        self.assertEqual(calls(touched, answers("a1", 130), answers("a2", 4310)), [0, 40], "a task that did take that long")

    def test_a_message_with_words_and_a_card_is_a_reply_like_any_other(self):
        card = browses("b1", 120, 40, 400, "Completed")
        self.write({**card, "content": "Done.", "analytics": {"finalModel": "Muse Wonder", "serverCompletedAtMs": 410_000}}, answers("a2", 420))
        self.assertEqual([(muse_steps.behind(key)["model"], muse_steps.behind(key)["calls"]) for key in ("m:b1", "m:a2")], [("Muse Wonder", 40), ("Muse Wonder", 0)])

    def test_an_answer_that_was_begun_before_the_task_took_all_that_time(self):
        self.write(browses("b1", 380, 4, 400, "Completed"), said("a1", 101, ended=None, analytics={"serverStartedAtMs": 101_000, "serverCompletedAtMs": 421_000}))
        self.assertEqual(muse_steps.behind("m:a1")["took"], 320)


class Working(Kept):
    def setUp(self):
        super().setUp()
        self.now = 1000
        self.working = muse_steps.Working(clock=lambda: self.now)

    def test_while_its_browser_is_at_work_so_is_muse(self):
        self.named(name="Luna")
        self.write(wrote("u1", 900), answers("a1", 910), browses("b1", 920, 7, 990))
        [one] = self.working.look()
        self.assertEqual((one["id"], one["app"], one["thread"], one["title"], one["at"]), ("live:main", "muse", "main", "Luna", 990))
        self.assertEqual((one["work"]["model"], one["work"]["calls"], one["work"]["began"], one["work"]["ended"]), ("Muse Wonder", 7, 920, None))
        self.assertEqual([(stage["kind"], stage["does"], stage["count"]) for stage in one["work"]["stages"]], [("here", "web", 7)])
        self.assertNotIn("secret", json.dumps(one))

    def test_every_step_moves_it_on(self):
        for steps in (2, 3):
            self.write(browses("b1", 920, steps, 990 + steps))
            self.assertEqual(self.working.look()[0]["work"]["calls"], steps)

    def test_it_is_over_once_the_task_or_the_answer_is(self):
        for last in (browses("b1", 920, 7, 990, "Completed"), browses("b1", 920, 7, 990, "Superseded"), browses("b1", 920, 7, 990, None), answers("a1", 995)):
            self.write(browses("b1", 920, 7, 990), last)
            self.assertEqual(self.working.look(), [], last)

    def test_what_the_user_adds_meanwhile_does_not_end_it(self):
        for more in (wrote("u1", 995), {**wrote("u1", 995), "role": "system"}):
            self.write(answers("a1", 910), browses("b1", 920, 7, 990), more)
            [one] = self.working.look()
            self.assertEqual((one["work"]["calls"], one["work"]["model"]), (7, "Muse Wonder"))

    def test_one_that_stood_still_when_the_user_wrote_is_over(self):
        self.write(browses("b1", 820, 7, 890), wrote("u1", 995))
        self.assertEqual(self.working.look(), [])

    def test_a_time_that_cannot_be_keeps_nobody_at_work(self):
        self.write(browses("b1", 920, 7, 9e10))
        self.assertEqual(self.working.look(), [])

    def test_where_the_system_is_not_known_to_keep_the_file_nobody_is_at_work(self):
        with patch.object(muse_steps.muse, "CACHE", None):
            self.assertEqual(self.working.look(), [])

    def test_a_word_in_between_does_not_end_it(self):
        self.write(browses("b1", 920, 7, 990), answers("a1", 930))
        self.assertEqual(len(self.working.look()), 1)

    def test_one_that_was_left_behind_is_not_at_work_for_good(self):
        self.write(browses("b1", 920, 7, 990))
        self.assertEqual(len(self.working.look()), 1)
        self.now += 601
        self.assertEqual(self.working.look(), [])

    def test_a_clock_that_runs_ahead_sets_no_time_in_the_future(self):
        self.write(browses("b1", 1001, 7, 1002))
        [one] = self.working.look()
        self.assertEqual((one["at"], one["work"]["began"]), (1000, 1000))

    def test_a_chat_without_its_browser_tells_of_no_work(self):
        self.write(wrote("u1", 990))
        self.assertEqual(self.working.look(), [])

    def test_a_file_caught_half_written_leaves_what_was_known(self):
        path = self.write(browses("b1", 920, 7, 990))
        self.assertEqual(len(self.working.look()), 1)
        path.write_text('{"messageIds": [', "utf8")
        self.assertEqual(len(self.working.look()), 1)
        path.unlink()
        self.assertEqual(self.working.look(), [], "without the file nobody is")

    def test_damaged_cards_are_passed_over(self):
        good = browses("b1", 920, 7, 990)
        for task in (None, [], {}, {"status": "Running"}, {"status": "Running", "step_count": True, "updated_at_ms": 1}, {"status": "Running", "step_count": 0, "updated_at_ms": 990_000},
                     {"status": "Running", "step_count": 4, "updated_at_ms": "x"}, {"status": "Running", "step_count": 4, "updated_at_ms": 1e30}):
            self.write(good, {**good, "id": "b2", "widgets": [None, {"kind": 5}, {"kind": "browser_task", "data": {"browserTask": task}}]})
            self.assertEqual(self.working.look()[0]["work"]["calls"], 7, task)
        for widgets in (None, 5, [], [[]], [{"kind": "browser_task", "data": 5}]):
            self.write({**good, "widgets": widgets})
            self.assertEqual(self.working.look(), [], widgets)


if __name__ == "__main__":
    unittest.main()
