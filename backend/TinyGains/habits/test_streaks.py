from datetime import date, timedelta

from django.test import SimpleTestCase

from .streaks import calculate_streak

TODAY = date(2026, 12, 7)


def days_ago(*numbers):
    return {TODAY - timedelta(days=n) for n in numbers}


class StreakTests(SimpleTestCase):
    def test_no_days_means_zero(self):
        self.assertEqual(calculate_streak(set(), TODAY), 0)

    def test_only_today(self):
        self.assertEqual(calculate_streak(days_ago(0), TODAY), 1)

    def test_three_days_in_a_row_ending_today(self):
        self.assertEqual(calculate_streak(days_ago(0, 1, 2), TODAY), 3)

    def test_today_not_done_yet_does_not_break_the_streak(self):
        self.assertEqual(calculate_streak(days_ago(1, 2, 3), TODAY), 3)

    def test_one_missed_day_does_not_break_the_streak(self):
        # today, (yesterday missed), then 2, 3 days ago
        self.assertEqual(calculate_streak(days_ago(0, 2, 3), TODAY), 3)

    def test_one_missed_yesterday_and_nothing_yet_today_keeps_it_alive(self):
        self.assertEqual(calculate_streak(days_ago(2, 3), TODAY), 2)

    def test_two_missed_days_in_a_row_reset_to_zero(self):
        self.assertEqual(calculate_streak(days_ago(3, 4, 5), TODAY), 0)

    def test_two_missed_days_after_showing_up_today_starts_again_at_one(self):
        self.assertEqual(calculate_streak(days_ago(0, 3, 4), TODAY), 1)

    def test_a_long_run_survives_one_gap(self):
        self.assertEqual(calculate_streak(days_ago(0, 1, 2, 4, 5, 6), TODAY), 6)

    def test_a_long_run_stops_at_a_double_gap(self):
        self.assertEqual(calculate_streak(days_ago(0, 1, 2, 5, 6, 7), TODAY), 3)

    def test_future_dates_are_ignored(self):
        future = {TODAY + timedelta(days=2)}
        self.assertEqual(calculate_streak(future | days_ago(0), TODAY), 1)