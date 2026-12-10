from django.contrib.auth import get_user_model
from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from habits.models import GrowthArea, Habit, HabitLog, PromptPack
from habits.views import user_today
from planning.models import Task, WeeklyPlan
from planning.scoring import monday_of

from .progress import day_percent

User = get_user_model()


class DayPercentTests(SimpleTestCase):
    def test_nothing_planned_means_no_percentage(self):
        self.assertIsNone(day_percent(0, 0))

    def test_planned_but_nothing_done_is_zero(self):
        self.assertEqual(day_percent(0, 3), 0)

    def test_two_of_three(self):
        self.assertEqual(day_percent(2, 3), 67)

    def test_half_a_point_rounds_up(self):
        self.assertEqual(day_percent(1, 8), 13)

    def test_never_more_than_a_hundred(self):
        self.assertEqual(day_percent(5, 4), 100)


class DailyPercentApiTests(APITestCase):
    def setUp(self):
        self.amina = User.objects.create_user(email='amina@example.com', name='Amina', password='Str0ng-pass-123')
        self.client.force_authenticate(user=self.amina)
        self.today = user_today(self.amina)

    def cell(self, day):
        """The garden entry for one day."""
        days = self.client.get('/api/progress/').json()['garden']['days']
        return next(entry for entry in days if entry['date'] == day.isoformat())

    def test_an_empty_day_has_no_percentage(self):
        self.assertIsNone(self.cell(self.today)['percent'])

    def test_future_days_have_no_percentage(self):
        data = self.client.get('/api/progress/').json()
        future = [day for day in data['garden']['days'] if day['future']]
        self.assertTrue(all(day['percent'] is None for day in future))

    def test_tasks_give_a_percentage(self):
        plan = WeeklyPlan.objects.create(owner=self.amina, week_start=monday_of(self.today), confirmed_at=timezone.now())
        Task.objects.create(owner=self.amina, plan=plan, planned_date=self.today, title='A', status=Task.DONE)
        Task.objects.create(owner=self.amina, plan=plan, planned_date=self.today, title='B', status=Task.PLANNED)
        self.assertEqual(self.cell(self.today)['percent'], 50)

    def test_a_partly_done_habit_counts_as_half(self):
        pack = PromptPack.objects.get(key='observation')
        area = GrowthArea.objects.create(owner=self.amina, title='Observation', pack=pack)
        habit = Habit.objects.create(owner=self.amina, growth_area=area, name='Observe')
        HabitLog.objects.create(owner=self.amina, habit=habit, log_date=self.today, status='partly')
        self.assertEqual(self.cell(self.today)['percent'], 50)

    def test_habits_and_tasks_are_counted_together(self):
        pack = PromptPack.objects.get(key='observation')
        area = GrowthArea.objects.create(owner=self.amina, title='Observation', pack=pack)
        habit = Habit.objects.create(owner=self.amina, growth_area=area, name='Observe')
        HabitLog.objects.create(owner=self.amina, habit=habit, log_date=self.today, status='done')
        plan = WeeklyPlan.objects.create(owner=self.amina, week_start=monday_of(self.today), confirmed_at=timezone.now())
        Task.objects.create(owner=self.amina, plan=plan, planned_date=self.today, title='A', status=Task.PLANNED)
        self.assertEqual(self.cell(self.today)['percent'], 50)  # 1 habit done of 1, 0 tasks of 1