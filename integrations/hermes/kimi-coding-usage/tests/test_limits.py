"""The limits in made-up answers of Kimi. Any Python from 3.11 on runs this; Hermes is not needed."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import limits  # noqa: E402

WINDOW = {"duration": 300, "timeUnit": "TIME_UNIT_MINUTE"}


def five(**detail):
    return {"window": WINDOW, "detail": {"limit": "100", "resetTime": "2027-01-15T08:00:00.716839300Z", **detail}}


def told(answer):
    return [(name, round(used, 2)) for name, used, _ in limits.windows(answer)]


class Windows(unittest.TestCase):
    def test_an_older_plan_has_five_hours_a_week_and_a_month(self):
        answer = {"limits": [five(used="7", remaining="93")], "usage": {"limit": "100", "used": "10", "remaining": "90", "resetTime": "2027-01-16T08:00:00Z"},
                  "usages": {"limit_5h": {"used_ratio": 0}, "limit_7d": {"used_ratio": 0}, "limit_month_total": {"used_ratio": 0.4, "reset_time": "2027-01-28T00:00:00Z"}}}
        self.assertEqual(told(answer), [("Current 5h", 7), ("Current week", 10), ("Current month", 40)])
        self.assertEqual([str(resets) for _, _, resets in limits.windows(answer)],
                         ["2027-01-15 08:00:00.716839+00:00", "2027-01-16 08:00:00+00:00", "2027-01-28 00:00:00+00:00"])

    def test_a_newer_plan_has_no_week(self):
        answer = {"limits": [five(used="63", remaining="37")], "usages": {"limit_5h": {"used_ratio": 0}, "limit_month_total": {"used_ratio": "0.0306"}}}
        self.assertEqual(told(answer), [("Current 5h", 63), ("Current month", 3.06)])

    def test_a_count_is_taken_over_a_share_that_says_zero(self):
        self.assertEqual(told({"limits": [five(used="88", remaining="12")], "usages": {"limit_5h": {"used_ratio": 0}}}), [("Current 5h", 88)])

    def test_without_a_count_the_share_is_taken(self):
        self.assertEqual(told({"usages": {"limit_5h": {"used_ratio": 0.17}, "limit_7d": {"used_ratio": 0.35}}}), [("Current 5h", 17), ("Current week", 35)])

    def test_kimi_leaves_out_whichever_count_is_zero(self):
        self.assertEqual(told({"limits": [five(remaining="100")]}), [("Current 5h", 0)])
        self.assertEqual(told({"limits": [five(used="100")]}), [("Current 5h", 100)])

    def test_figures_that_make_no_sense_are_left_out(self):
        for detail in ({}, {"used": "many"}, {"used": True}, {"used": "1", "limit": "0"}, {"used": "nan"}, {"used": None}):
            with self.subTest(detail=detail):
                self.assertEqual(told({"limits": [five(**detail)]}), [])
        self.assertEqual(told({"limits": "none", "usage": [], "usages": 3}), [])
        self.assertEqual(told({"limits": [None, {"window": "5h"}, {"window": {**WINDOW, "duration": 60}, "detail": {"limit": 1, "used": 1}}]}), [])

    def test_a_time_that_cannot_be_read_is_unknown(self):
        for time in ("soon", "2027-01-15T08:00:00", 5, None):
            with self.subTest(time=time):
                self.assertIsNone(limits.windows({"limits": [five(used="1", resetTime=time)]})[0][2])

    def test_five_hours_may_come_in_another_unit(self):
        self.assertEqual(told({"limits": [{"window": {"duration": 5, "timeUnit": "HOUR"}, "detail": {"limit": 50, "used": 5}}]}), [("Current 5h", 10)])

    def test_an_answer_that_is_no_object_is_refused(self):
        with self.assertRaises(ValueError):
            limits.windows([])


if __name__ == "__main__":
    unittest.main()
