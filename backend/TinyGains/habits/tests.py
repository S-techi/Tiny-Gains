from django.test import TestCase
from datetime import timedelta

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .dates import user_today
from .models import GrowthArea, Habit, HabitLog, Prompt, PromptPack

User = get_user_model()


def make_user(email):
    return User.objects.create_user(email=email, name=email.split('@')[0], password='Str0ng-pass-123')


class BaseTestCase(APITestCase):
    def setUp(self):
        self.amina = make_user('amina@example.com')
        self.brian = make_user('brian@example.com')
        self.area = GrowthArea.objects.create(
            owner=self.amina,
            title='Observation',
            identity_statement='I am becoming someone who notices details.',
            pack=PromptPack.objects.get(key='observation'),
        )
        self.habit = Habit.objects.create(
            owner=self.amina,
            growth_area=self.area,
            name='Observe my surroundings',
            two_minute_version='Notice 3 things',
            cue='After lunch',
        )


class SeededQuestionsTests(BaseTestCase):
    def test_eight_growth_areas_exist_with_three_questions_each(self):
        self.assertEqual(PromptPack.objects.count(), 8)
        for pack in PromptPack.objects.all():
            self.assertEqual(pack.prompts.count(), 3, pack.key)

    def test_observation_questions_are_there(self):
        texts = list(PromptPack.objects.get(key='observation').prompts.values_list('question_text', flat=True))
        self.assertIn('What did you observe today?', texts)
        self.assertIn('What do you think you missed?', texts)

    def test_logged_in_user_can_read_the_packs(self):
        self.client.force_authenticate(user=self.brian)
        response = self.client.get('/api/prompt-packs/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 8)


class OwnerIsolationTests(BaseTestCase):
    def test_anonymous_user_is_turned_away(self):
        response = self.client.get('/api/habits/')
        self.assertIn(response.status_code, (401, 403))

    def test_each_user_sees_only_their_own_habits(self):
        self.client.force_authenticate(user=self.amina)
        self.assertEqual(len(self.client.get('/api/habits/').data), 1)

        self.client.force_authenticate(user=self.brian)
        self.assertEqual(len(self.client.get('/api/habits/').data), 0)

    def test_each_user_sees_only_their_own_growth_areas(self):
        self.client.force_authenticate(user=self.brian)
        self.assertEqual(len(self.client.get('/api/growth-areas/').data), 0)

    def test_other_user_cannot_read_change_or_delete_a_habit(self):
        self.client.force_authenticate(user=self.brian)
        url = f'/api/habits/{self.habit.id}/'
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.patch(url, {'name': 'Hacked'}, format='json').status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)

        self.habit.refresh_from_db()
        self.assertEqual(self.habit.name, 'Observe my surroundings')
        self.assertFalse(self.habit.archived)

    def test_other_user_cannot_attach_a_habit_to_my_growth_area(self):
        self.client.force_authenticate(user=self.brian)
        response = self.client.post(
            '/api/habits/',
            {'growthAreaId': self.area.id, 'name': 'Sneaky habit'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Habit.objects.filter(name='Sneaky habit').exists())

    def test_other_user_cannot_log_my_habit(self):
        self.client.force_authenticate(user=self.brian)
        response = self.client.put(
            '/api/habit-logs/',
            {'habitId': self.habit.id, 'date': str(user_today(self.brian)), 'status': 'done'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(HabitLog.objects.count(), 0)

    def test_custom_questions_are_private(self):
        self.client.force_authenticate(user=self.amina)
        created = self.client.post(
            '/api/prompts/',
            {'growthAreaId': self.area.id, 'text': 'What colour stood out today?'},
            format='json',
        )
        self.assertEqual(created.status_code, 201)

        self.client.force_authenticate(user=self.brian)
        self.assertEqual(len(self.client.get('/api/prompts/').data), 0)

        blocked = self.client.post(
            '/api/prompts/',
            {'growthAreaId': self.area.id, 'text': 'Not allowed'},
            format='json',
        )
        self.assertEqual(blocked.status_code, 400)

    def test_logs_are_private(self):
        today = user_today(self.amina)
        HabitLog.objects.create(owner=self.amina, habit=self.habit, log_date=today, status='done')

        self.client.force_authenticate(user=self.brian)
        self.assertEqual(len(self.client.get('/api/habit-logs/').data), 0)


class GrowthAreaAndHabitTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(user=self.amina)

    def test_create_growth_area_from_a_pack(self):
        response = self.client.post(
            '/api/growth-areas/',
            {'title': 'Reading', 'identityStatement': 'I am becoming a reader.', 'packKey': 'reading'},
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.data['prompts']), 3)
        self.assertTrue(all(p['builtIn'] for p in response.data['prompts']))
        self.assertEqual(GrowthArea.objects.get(id=response.data['id']).owner, self.amina)

    def test_create_habit(self):
        response = self.client.post(
            '/api/habits/',
            {
                'growthAreaId': self.area.id,
                'name': 'Write 3 lines',
                'tinyVersion': 'One sentence',
                'cue': 'Before bed',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        habit = Habit.objects.get(id=response.data['id'])
        self.assertEqual(habit.owner, self.amina)
        self.assertEqual(habit.two_minute_version, 'One sentence')

    def test_deleting_a_habit_archives_it_and_keeps_its_logs(self):
        HabitLog.objects.create(owner=self.amina, habit=self.habit, log_date=user_today(self.amina), status='done')

        response = self.client.delete(f'/api/habits/{self.habit.id}/')
        self.assertEqual(response.status_code, 204)

        self.habit.refresh_from_db()
        self.assertTrue(self.habit.archived)
        self.assertEqual(self.habit.logs.count(), 1)

        listed = self.client.get('/api/habits/').data
        self.assertEqual(len(listed), 0)
        with_archived = self.client.get('/api/habits/?includeArchived=true').data
        self.assertEqual(len(with_archived), 1)

    def test_deleting_a_growth_area_archives_its_habits(self):
        self.client.delete(f'/api/growth-areas/{self.area.id}/')
        self.area.refresh_from_db()
        self.habit.refresh_from_db()
        self.assertTrue(self.area.archived)
        self.assertTrue(self.habit.archived)


class HabitLogTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(user=self.amina)
        self.today = user_today(self.amina)

    def put_log(self, **overrides):
        payload = {'habitId': self.habit.id, 'date': str(self.today), 'status': 'done'}
        payload.update(overrides)
        return self.client.put('/api/habit-logs/', payload, format='json')

    def test_saving_twice_updates_the_same_log(self):
        self.assertEqual(self.put_log(status='done').status_code, 200)
        response = self.put_log(status='partly')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(HabitLog.objects.count(), 1)
        self.assertEqual(HabitLog.objects.get().status, 'partly')

    def test_skipped_keeps_the_reason_and_other_statuses_clear_it(self):
        self.put_log(status='skipped', reason='tired')
        self.assertEqual(HabitLog.objects.get().skip_reason, 'tired')

        self.put_log(status='done', reason='tired')
        self.assertEqual(HabitLog.objects.get().skip_reason, '')

    def test_a_bad_status_is_rejected(self):
        self.assertEqual(self.put_log(status='finished').status_code, 400)

    def test_future_day_is_rejected(self):
        tomorrow = self.today + timedelta(days=1)
        self.assertEqual(self.put_log(date=str(tomorrow)).status_code, 400)

    def test_seven_days_back_is_allowed_but_eight_is_not(self):
        seven = self.today - timedelta(days=7)
        eight = self.today - timedelta(days=8)
        self.assertEqual(self.put_log(date=str(seven)).status_code, 200)
        self.assertEqual(self.put_log(date=str(eight)).status_code, 400)

    def test_date_range_filter(self):
        HabitLog.objects.create(owner=self.amina, habit=self.habit, log_date=self.today, status='done')
        HabitLog.objects.create(
            owner=self.amina, habit=self.habit,
            log_date=self.today - timedelta(days=3), status='done',
        )
        response = self.client.get(f'/api/habit-logs/?from={self.today}')
        self.assertEqual(len(response.data), 1)