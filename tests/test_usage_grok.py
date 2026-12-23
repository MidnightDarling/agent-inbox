"""How much of the week is used, as Grok Bot wrote it down, from a synthetic copy of its records."""
import json
import os
import sys
import unittest

import grok
from tests.test_grok import LONG, LONG_SAVED_AS, SAVED_AS, SECOND, SECOND_SAVED_AS, GrokPanel, filed
from usage import Window
import usage_grok

NOW = 1_800_000_000
DAY = 86400
WEEK = 7 * DAY


def present(used=42.5, age=60, left=2 * DAY, **more):
    """What Grok Bot keeps of a look at the week `age` seconds ago. The week ends in `left` seconds, or with None nobody told when."""
    usage = {"percentUsed": used, "nextResetMs": None if left is None else (NOW + left) * 1000, "isSandTrial": False,
             "hasNonZeroIncludedLimit": True, "isTeamSeat": False, "onDemand": None, "grokPlanLabel": "Made-up Plan",
             "unifiedPlanName": "Made-up", **more}
    return {"kind": "present", "selectedTeamId": None, "expiresAtMs": (NOW - age + DAY) * 1000,
            "reading": {"usage": usage, "readAtMs": (NOW - age) * 1000}}


class Week(GrokPanel):
    def keep(self, value, account=SAVED_AS, team="", at=None):
        """Write the record as Grok Bot names it, for a team where one is given, and as if it had been written `at` that time."""
        file, text = filed(f"sand.client.slice.account.{account}.{team}weekly-usage.cache", json.dumps({"schemaVersion": 3, "value": value}))
        path = self.root / file
        path.write_text(text, "utf8")
        if at is not None:
            os.utime(path, (at, at))
        return path

    def used(self):
        return [window.used for window in usage_grok.grok_bot(NOW)]


class WhatIsTold(Week):
    def test_the_week_comes_with_its_reset_and_the_moment_grok_bot_looked(self):
        self.keep(present())
        self.assertEqual(usage_grok.grok_bot(NOW), (Window("seven_day", 42, NOW - 60, NOW + 2 * DAY, WEEK),))

    def test_the_figure_is_the_one_grok_bot_shows(self):
        # By the rule inside Grok Bot 1.15.0: a percent that is only begun does not count, but the first one does.
        shown = {0: 0, 0.2: 1, 1.9: 1, 49.5775: 49, 99.994: 99, 100: 100, 104.2: 100}
        for used, whole in shown.items():
            with self.subTest(used=used):
                self.keep(present(used))
                self.assertEqual(self.used(), [whole])

    def test_a_week_without_a_reset_time_is_told_without_one(self):
        self.keep(present(left=None))
        self.assertEqual(usage_grok.grok_bot(NOW), (Window("seven_day", 42, NOW - 60, None, WEEK),))

    def test_a_seat_in_a_team_has_its_week_though_its_owner_is_still_on_trial(self):
        self.keep(present(isSandTrial=True, isTeamSeat=True))
        self.assertEqual(self.used(), [42])

    def test_a_reset_that_lies_further_away_than_a_week_is_not_believed(self):
        self.keep(present(left=30 * DAY))
        self.assertEqual([window.resets_at for window in usage_grok.grok_bot(NOW)], [None])


class WhatIsNoLongerTrue(Week):
    def test_a_week_that_is_over_is_not_told_of(self):
        for over in (present(age=DAY, left=-1), present(age=WEEK + 1, left=None)):
            self.keep(over)
            self.assertEqual(self.used(), [])

    def test_nor_is_one_that_was_looked_at_in_the_future(self):
        self.keep(present(age=-2 * DAY))
        self.assertEqual(self.used(), [])


class WhoseWeek(Week):
    def test_only_the_account_that_is_signed_in_is_read(self):
        self.keep(present(10))
        self.keep(present(20), account=SECOND_SAVED_AS)
        self.assertEqual(self.used(), [10])
        self.sign_in(SECOND)
        self.assertEqual(self.used(), [20])
        self.sign_in(None)
        self.assertEqual(self.used(), [])

    def test_of_several_teams_the_one_grok_bot_looked_at_last_counts(self):
        # The names of the files sort in another order than their times.
        self.keep(present(10), team="team.7.", at=3000)
        self.keep(present(20), team="team.8.", at=2000)
        self.keep(present(30), at=1000)
        self.assertEqual(self.used(), [10])
        self.keep({"kind": "absent", "selectedTeamId": 5, "expiresAtMs": 0}, team="team.5.", at=4000)
        self.assertEqual(self.used(), [], "the team that is open now has no week to tell of, and another's is not shown for it")

    def test_a_record_whose_name_is_too_long_for_a_file_is_read_as_well(self):
        # So it is for everybody who signs in with Google. Computed with the rule inside Grok Bot 1.15.0.
        self.sign_in(LONG)
        self.assertEqual(self.keep(present(30), account=LONG_SAVED_AS).name, "qiqt6wfnj5b2hdrjxp244lg22k6suxerw65du33zc6w622x5urwq.kblob")
        self.assertEqual(self.used(), [30])

    def test_a_record_whose_name_only_begins_like_it_is_another_one(self):
        self.keep(present(10), at=1000)
        longer = grok._record(f"sand.client.slice.account.{SAVED_AS}.weekly-usage.cache-of-old")
        longer.write_text(json.dumps({"schemaVersion": 2, "value": present(99)}), "utf8")
        self.assertEqual(self.used(), [10])

    def test_the_record_has_the_file_name_grok_bot_gives_it(self):
        # Computed with the rule inside Grok Bot 1.0.3.
        self.assertEqual(self.keep(present()).name,
                         "onqw4zbomnwgszlooqxhg3djmnss4yldmnxxk3tufzzw63lfeuzek33omust"
                         "eqtyeu2dazlymfwxa3dfeu3ugmjoo5swk23mpewxk43bm5ss4y3bmnugk.blob")


class NoWeekToTellOf(Week):
    def test_without_grok_bot_or_before_it_looked_there_is_simply_no_usage(self):
        self.assertEqual(self.used(), [], "signed in, and nothing written down yet")
        grok._record(grok.SLOT).unlink()
        self.assertEqual(self.used(), [], "Grok Bot was never on this computer")

    @unittest.skipIf(sys.platform == "win32", "takes a right to make links that not every user has")
    def test_a_record_grok_bot_takes_away_at_that_moment_is_none(self):
        self.keep(present()).unlink()
        os.symlink(self.root / "gone", self.keep_name())
        self.assertEqual(self.used(), [])

    def keep_name(self):
        return grok._record(f"sand.client.slice.account.{SAVED_AS}.weekly-usage.cache")

    def test_a_trial_and_a_plan_without_grok_bot_have_no_weekly_limit(self):
        for other in ({"isSandTrial": True}, {"hasNonZeroIncludedLimit": False}):
            self.keep(present(**other))
            self.assertEqual(self.used(), [], other)


class AnotherShape(Week):
    def test_a_record_that_is_not_understood_is_a_read_error(self):
        good = present()
        wrong = [None, [], "present", {}, {"kind": "present"}, {"kind": "present", "reading": None}, {**good, "kind": "elsewhere"},
                 {**good, "reading": {**good["reading"], "readAtMs": None}}, {**good, "reading": {"readAtMs": 1, "usage": []}},
                 *(present(used) for used in (None, "42", True, -1))]
        for value in wrong:
            self.keep(value)
            with self.assertRaises(ValueError, msg=str(value)[:80]):
                usage_grok.grok_bot(NOW)

    def test_so_is_one_that_is_cut_short(self):
        path = self.keep(present())
        path.write_text(path.read_text("utf8")[:40], "utf8")
        with self.assertRaises(ValueError):
            usage_grok.grok_bot(NOW)


if __name__ == "__main__":
    unittest.main()
