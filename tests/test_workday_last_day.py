import unittest

from apm_notifier.adapters import workday_last_day


class WorkdayLastDayTests(unittest.TestCase):
    def test_last_day_is_the_day_before_the_end_date(self):
        # State Street showed "End Date: December 28, 2026 (8 hours left)" on the afternoon of December 27.
        self.assertEqual(workday_last_day("2026-12-28"), "2026-12-27")
        self.assertEqual(workday_last_day("2027-01-01T00:00:00"), "2026-12-31")

    def test_missing_or_odd_dates_are_left_alone(self):
        self.assertEqual(workday_last_day(""), "")
        self.assertEqual(workday_last_day("soon"), "soon")


if __name__ == "__main__":
    unittest.main()
