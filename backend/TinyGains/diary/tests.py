from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from habits.models import DailyEntry, GrowthArea, Habit, HabitLog, PromptPack
from habits.views import user_today
from planning.models import Task, WeeklyPlan
from planning.scoring import monday_of

from .progress import garden_level, longest_streak, milestones_for, trend_of

User = get_user_model()


def make_user(email):
    return User.objects.create_user(email=email, name=email.split('@')[0], password='Str0ng-pass-123')


def make_week(user, weeks_ago, planned, done, carry_count=0):
    """A confirmed week in the past with `planned` tasks, of which `done` were finished."""
    monday = monday_of(user_today(user)) - timedelta(weeks=weeks_ago)
    plan = WeeklyPlan.objects.create(owner=user, week_start=monday, confirmed_at=timezone.now())
    for number in range(planned):
        Task.objects.create(
            owner=user, plan=plan, planned_date=monday + timedelta(days=number % 7),
            title=f'Task {number}', status=Task.DONE if number < done else Task.NOT_DONE,
            carry_count=carry_count,
        )
    return plan


# ---------- The small calculations ----------

class LongestStreakTests(SimpleTestCase):
    today = date(2026, 12, 9)

    def days(self, *back):
        return {self.today - timedelta(days=number) for number in back}

    def test_no_days_means_no_streak(self):
        self.assertEqual(longest_streak(set(), self.today), 0)

    def test_days_in_a_row(self):
        self.assertEqual(longest_streak(self.days(0, 1, 2), self.today), 3)

    def test_one_missed_day_does_not_break_the_run(self):
        self.assertEqual(longest_streak(self.days(0, 1, 3, 4), self.today), 4)

    def test_two_missed_days_start_a_new_run(self):
        self.assertEqual(longest_streak(self.days(0, 1, 4, 5, 6), self.today), 3)

    def test_the_best_run_wins_even_if_it_was_long_ago(self):
        self.assertEqual(longest_streak(self.days(0, 20, 21, 22, 23), self.today), 4)


class GardenLevelTests(SimpleTestCase):
    def test_nothing_done_and_not_showed_up(self):
        self.assertEqual(garden_level(0, 0, False), 0)
        self.assertEqual(garden_level(0, 3, False), 0)

    def test_writing_a_reflection_still_counts(self):
        self.assertEqual(garden_level(0, 0, True), 1)
        self.assertEqual(garden_level(0, 3, True), 1)

    def test_darker_when_more_is_done(self):
        self.assertEqual(garden_level(1, 4, True), 1)
        self.assertEqual(garden_level(2, 4, True), 2)
        self.assertEqual(garden_level(3, 4, True), 3)
        self.assertEqual(garden_level(4, 4, True), 4)

    def test_a_partly_done_habit_counts_as_half(self):
        self.assertEqual(garden_level(0.5, 2, True), 1)


class TrendTests(SimpleTestCase):
    def weeks(self, *scores, ended=True):
        return [{'score': score, 'ended': ended} for score in scores]

    def test_too_little_data(self):
        self.assertIsNone(trend_of(self.weeks(50, 60)))

    def test_the_week_still_going_is_left_out(self):
        entries = self.weeks(50, 60) + [{'score': 90, 'ended': False}]
        self.assertIsNone(trend_of(entries))

    def test_rising(self):
        trend = trend_of(self.weeks(40, 50, 70, 80))
        self.assertEqual((trend['verdict'], trend['from'], trend['to']), ('rising', 45, 75))

    def test_falling(self):
        trend = trend_of(self.weeks(80, 70, 50, 40))
        self.assertEqual((trend['verdict'], trend['from'], trend['to']), ('falling', 75, 45))

    def test_steady_when_the_change_is_small(self):
        self.assertEqual(trend_of(self.weeks(60, 62, 61, 63))['verdict'], 'steady')

    def test_three_weeks_are_enough(self):
        trend = trend_of(self.weeks(50, 60, 70))
        self.assertEqual((trend['verdict'], trend['weeks']), ('rising', 3))

    def test_only_the_last_four_weeks_count(self):
        trend = trend_of(self.weeks(10, 90, 90, 90, 90))
        self.assertEqual(trend['verdict'], 'steady')


class MilestoneTests(SimpleTestCase):
    def test_nothing_reached_yet(self):
        self.assertEqual(milestones_for(3)['reached'], [])
        self.assertEqual(milestones_for(3)['next'], 7)

    def test_some_reached(self):
        result = milestones_for(25)
        self.assertEqual((result['reached'], result['next']), ([7, 21], 66))

    def test_all_reached(self):
        result = milestones_for(120)
        self.assertEqual((result['reached'], result['next']), ([7, 21, 66, 100], None))


# ---------- The Progress address ----------

class ProgressApiTests(APITestCase):
    def setUp(self):
        self.amina = make_user('amina@example.com')
        self.brian = make_user('brian@example.com')
        self.client.force_authenticate(user=self.amina)
        self.today = user_today(self.amina)

    def progress(self):
        response = self.client.get('/api/progress/')
        self.assertEqual(response.status_code, 200)
        return response.json()

    def today_cell(self, data):
        return data['garden']['days'][(data['garden']['weeks'] - 1) * 7 + self.today.weekday()]

    def test_you_must_be_logged_in(self):
        self.client.force_authenticate(user=None)
        self.assertIn(self.client.get('/api/progress/').status_code, (401, 403))

    def test_a_new_person_gets_empty_but_valid_progress(self):
        data = self.progress()
        self.assertEqual(data['streak'], {'current': 0, 'longest': 0})
        self.assertEqual(data['daysShownUp'], 0)
        self.assertEqual(data['weeklyScores'], [])
        self.assertIsNone(data['trend'])
        self.assertEqual(data['needsChange'], [])
        self.assertEqual(len(data['garden']['days']), 17 * 7)
        self.assertEqual(data['milestones']['reached'], [])

    def test_the_garden_ends_on_this_weeks_sunday(self):
        days = self.progress()['garden']['days']
        self.assertEqual(days[-1]['date'], (monday_of(self.today) + timedelta(days=6)).isoformat())
        self.assertEqual(days[0]['date'], (monday_of(self.today) - timedelta(weeks=16)).isoformat())
        future = [day for day in days if day['future']]
        self.assertTrue(all(day['date'] > self.today.isoformat() for day in future))

    def test_a_done_habit_darkens_today_and_counts_for_the_week(self):
        pack = PromptPack.objects.get(key='observation')
        area = GrowthArea.objects.create(owner=self.amina, title='Observation', pack=pack)
        habit = Habit.objects.create(owner=self.amina, growth_area=area, name='Observe')
        HabitLog.objects.create(owner=self.amina, habit=habit, log_date=self.today, status='done')

        data = self.progress()
        cell = self.today_cell(data)
        self.assertEqual((cell['level'], cell['habitsDone'], cell['habitsTotal']), (4, 1, 1))
        self.assertEqual(data['streak']['current'], 1)
        self.assertEqual(data['week']['habitsDone'], 1)
        self.assertEqual(data['daysShownUp'], 1)

    def test_a_finished_task_shows_in_the_garden_and_the_week(self):
        monday = monday_of(self.today)
        plan = WeeklyPlan.objects.create(owner=self.amina, week_start=monday, confirmed_at=timezone.now())
        Task.objects.create(owner=self.amina, plan=plan, planned_date=self.today, title='A', status=Task.DONE)
        Task.objects.create(owner=self.amina, plan=plan, planned_date=self.today, title='B', status=Task.PLANNED)

        data = self.progress()
        cell = self.today_cell(data)
        self.assertEqual((cell['tasksDone'], cell['tasksTotal'], cell['level']), (1, 2, 2))
        self.assertEqual((data['week']['tasksPlanned'], data['week']['tasksDone']), (2, 1))
        self.assertEqual(data['week']['scoreSoFar'], 50)

    def test_a_reflection_alone_counts_as_showing_up(self):
        DailyEntry.objects.create(owner=self.amina, entry_date=self.today, best_part='A good walk')
        data = self.progress()
        self.assertEqual(self.today_cell(data)['level'], 1)
        self.assertEqual(data['streak']['current'], 1)

    def test_rising_scores_give_a_rising_trend_and_no_suggestions(self):
        for weeks_ago, done in zip((4, 3, 2, 1), (4, 5, 7, 8)):
            make_week(self.amina, weeks_ago, planned=10, done=done)
        data = self.progress()
        self.assertEqual([week['score'] for week in data['weeklyScores']], [40, 50, 70, 80])
        self.assertEqual(data['trend']['verdict'], 'rising')
        self.assertEqual(data['needsChange'], [])

    def test_falling_scores_give_suggestions_from_the_persons_own_data(self):
        for weeks_ago, done in zip((4, 3, 2, 1), (8, 7, 5, 4)):
            make_week(self.amina, weeks_ago, planned=10, done=done, carry_count=3)
        data = self.progress()
        self.assertEqual(data['trend']['verdict'], 'falling')
        keys = [item['key'] for item in data['needsChange']]
        self.assertIn('hardDay', keys)
        self.assertIn('carried', keys)

    def test_planning_a_lot_is_noticed(self):
        for weeks_ago, done in zip((4, 3, 2, 1), (18, 16, 12, 10)):
            make_week(self.amina, weeks_ago, planned=20, done=done)
        data = self.progress()
        self.assertEqual(data['trend']['verdict'], 'falling')
        too_many = [item for item in data['needsChange'] if item['key'] == 'tooMany'][0]
        self.assertEqual((too_many['perWeek'], too_many['suggest']), (20, 15))

    def test_low_ratings_are_noticed_when_the_trend_is_falling(self):
        for weeks_ago, done in zip((4, 3, 2, 1), (8, 7, 5, 4)):
            make_week(self.amina, weeks_ago, planned=10, done=done)
        for back in range(4):
            DailyEntry.objects.create(owner=self.amina, entry_date=self.today - timedelta(days=back), rating=2)
        keys = [item['key'] for item in self.progress()['needsChange']]
        self.assertIn('ratings', keys)

    def test_you_never_see_someone_elses_progress(self):
        pack = PromptPack.objects.get(key='observation')
        area = GrowthArea.objects.create(owner=self.brian, title='Observation', pack=pack)
        habit = Habit.objects.create(owner=self.brian, growth_area=area, name='Observe')
        HabitLog.objects.create(owner=self.brian, habit=habit, log_date=self.today, status='done')
        for weeks_ago, done in zip((4, 3, 2, 1), (4, 5, 7, 8)):
            make_week(self.brian, weeks_ago, planned=10, done=done)

        data = self.progress()  # we are Amina
        self.assertEqual(data['streak']['current'], 0)
        self.assertEqual(data['weeklyScores'], [])
        self.assertIsNone(data['trend'])
        self.assertEqual(self.today_cell(data)['level'], 0)