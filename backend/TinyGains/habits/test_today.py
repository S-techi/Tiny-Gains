from datetime import datetime, timedelta, timezone as dt_timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .dates import user_today
from .models import DailyEntry, GrowthArea, Habit, HabitLog, Prompt, PromptPack

User = get_user_model()


def make_user(email):
    return User.objects.create_user(email=email, name=email.split('@')[0], password='Str0ng-pass-123')


class TodayBase(APITestCase):
    def setUp(self):
        self.amina = make_user('amina@example.com')
        self.brian = make_user('brian@example.com')
        self.pack = PromptPack.objects.get(key='observation')
        self.area = GrowthArea.objects.create(
            owner=self.amina,
            title='Observation',
            identity_statement='I am becoming someone who notices details.',
            pack=self.pack,
        )
        self.habit = Habit.objects.create(
            owner=self.amina,
            growth_area=self.area,
            name='Observe my surroundings',
            two_minute_version='Notice 3 things',
            cue='After lunch',
        )
        self.client.force_authenticate(user=self.amina)
        self.today = user_today(self.amina)

    def save(self, payload):
        return self.client.put('/api/today/', payload, format='json')


class ReadTodayTests(TodayBase):
    def test_shape_for_a_fresh_day(self):
        data = self.client.get('/api/today/').data
        self.assertEqual(data['date'], str(self.today))
        self.assertTrue(data['isToday'])
        self.assertEqual(data['dayNumber'], 1)
        self.assertEqual(data['streak'], 0)
        self.assertEqual(data['tasks'], [])
        self.assertEqual(len(data['habits']), 1)
        self.assertIsNone(data['habits'][0]['status'])
        self.assertEqual(data['habits'][0]['tinyVersion'], 'Notice 3 things')
        self.assertEqual(data['area']['name'], 'Observation')
        self.assertEqual(len(data['area']['prompts']), 3)
        self.assertEqual(data['area']['prompts'][0]['text'], 'What did you observe today?')
        self.assertEqual(data['progress'], {'habitsDone': 0, 'habitsTotal': 1, 'tasksDone': 0, 'tasksTotal': 0})
        self.assertIsNone(data['entry']['rating'])

    def test_a_person_with_no_area_gets_an_empty_but_valid_day(self):
        self.client.force_authenticate(user=self.brian)
        data = self.client.get('/api/today/').data
        self.assertEqual(data['habits'], [])
        self.assertIsNone(data['area'])

    def test_anonymous_user_is_turned_away(self):
        self.client.force_authenticate(user=None)
        self.assertIn(self.client.get('/api/today/').status_code, (401, 403))

    def test_other_people_see_none_of_my_data(self):
        self.save({'entry': {'bestPart': 'A private thought'}})
        self.client.force_authenticate(user=self.brian)
        data = self.client.get('/api/today/').data
        self.assertEqual(data['habits'], [])
        self.assertEqual(data['entry']['bestPart'], '')


class SaveTodayTests(TodayBase):
    def test_saving_the_reflection(self):
        response = self.save({'entry': {'rating': 4, 'mood': 'calm', 'bestPart': 'A quiet walk'}})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['entry']['rating'], 4)
        self.assertEqual(response.data['entry']['bestPart'], 'A quiet walk')

    def test_saving_twice_updates_the_same_check_in(self):
        self.save({'entry': {'bestPart': 'First version'}})
        self.save({'entry': {'bestPart': 'Second version'}})
        self.assertEqual(DailyEntry.objects.filter(owner=self.amina).count(), 1)
        self.assertEqual(DailyEntry.objects.get().best_part, 'Second version')

    def test_a_partial_save_keeps_the_other_fields(self):
        self.save({'entry': {'bestPart': 'Keep me', 'rating': 5}})
        self.save({'entry': {'worstPart': 'Traffic'}})
        entry = DailyEntry.objects.get()
        self.assertEqual(entry.best_part, 'Keep me')
        self.assertEqual(entry.rating, 5)
        self.assertEqual(entry.worst_part, 'Traffic')

    def test_saving_answers_to_area_questions(self):
        prompt = self.pack.prompts.first()
        self.save({'answers': [{'promptId': prompt.id, 'answer': 'A red bicycle'}]})
        data = self.client.get('/api/today/').data
        answered = [p for p in data['area']['prompts'] if p['id'] == prompt.id][0]
        self.assertEqual(answered['answer'], 'A red bicycle')

    def test_saving_an_answer_twice_updates_it(self):
        prompt = self.pack.prompts.first()
        self.save({'answers': [{'promptId': prompt.id, 'answer': 'One'}]})
        self.save({'answers': [{'promptId': prompt.id, 'answer': 'Two'}]})
        entry = DailyEntry.objects.get()
        self.assertEqual(entry.answers.count(), 1)
        self.assertEqual(entry.answers.get().answer_text, 'Two')

    def test_cannot_answer_someone_elses_custom_question(self):
        secret = Prompt.objects.create(
            owner=self.brian,
            growth_area=GrowthArea.objects.create(owner=self.brian, title='Writing'),
            question_text="Brian's private question",
        )
        response = self.save({'answers': [{'promptId': secret.id, 'answer': 'Sneaky'}]})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(DailyEntry.objects.count(), 0)

    def test_a_rating_outside_one_to_five_is_rejected(self):
        self.assertEqual(self.save({'entry': {'rating': 9}}).status_code, 400)

    def test_a_blank_save_creates_nothing(self):
        self.assertEqual(self.save({}).status_code, 200)
        self.assertEqual(DailyEntry.objects.count(), 0)


class PastDayTests(TodayBase):
    def test_seven_days_back_works_and_eight_does_not(self):
        seven = self.today - timedelta(days=7)
        eight = self.today - timedelta(days=8)
        self.assertEqual(self.client.get(f'/api/today/?date={seven}').status_code, 200)
        self.assertEqual(self.client.get(f'/api/today/?date={eight}').status_code, 400)

    def test_tomorrow_is_not_allowed(self):
        tomorrow = self.today + timedelta(days=1)
        self.assertEqual(self.client.get(f'/api/today/?date={tomorrow}').status_code, 400)

    def test_a_nonsense_date_is_rejected(self):
        self.assertEqual(self.client.get('/api/today/?date=banana').status_code, 400)

    def test_filling_in_a_past_day(self):
        yesterday = self.today - timedelta(days=1)
        response = self.save({'date': str(yesterday), 'entry': {'learned': 'Something old'}})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['isToday'])
        self.assertEqual(DailyEntry.objects.get().entry_date, yesterday)


class StreakAndProgressTests(TodayBase):
    def mark(self, day, status='done'):
        HabitLog.objects.create(owner=self.amina, habit=self.habit, log_date=day, status=status)

    def test_marking_a_habit_done_starts_the_streak_and_the_progress_line(self):
        self.client.put(
            '/api/habit-logs/',
            {'habitId': self.habit.id, 'date': str(self.today), 'status': 'done'},
            format='json',
        )
        data = self.client.get('/api/today/').data
        self.assertEqual(data['streak'], 1)
        self.assertEqual(data['progress']['habitsDone'], 1)
        self.assertEqual(data['habits'][0]['status'], 'done')

    def test_a_skipped_habit_alone_does_not_count_as_showing_up(self):
        self.mark(self.today, 'skipped')
        self.assertEqual(self.client.get('/api/today/').data['streak'], 0)

    def test_a_reflection_alone_counts_as_showing_up(self):
        self.save({'entry': {'bestPart': 'Showed up with words only'}})
        self.assertEqual(self.client.get('/api/today/').data['streak'], 1)

    def test_an_empty_reflection_does_not_count(self):
        self.save({'entry': {'mood': ''}})
        self.assertEqual(self.client.get('/api/today/').data['streak'], 0)

    def test_one_missed_day_keeps_the_streak(self):
        self.mark(self.today)
        self.mark(self.today - timedelta(days=2))
        self.mark(self.today - timedelta(days=3))
        self.assertEqual(self.client.get('/api/today/').data['streak'], 3)

    def test_two_missed_days_reset_the_streak(self):
        self.mark(self.today - timedelta(days=3))
        self.mark(self.today - timedelta(days=4))
        self.assertEqual(self.client.get('/api/today/').data['streak'], 0)

    def test_day_number_counts_the_days_you_showed_up_before_today(self):
        self.mark(self.today - timedelta(days=1))
        self.mark(self.today - timedelta(days=2))
        self.assertEqual(self.client.get('/api/today/').data['dayNumber'], 3)


class TimezoneTests(TodayBase):
    def test_today_follows_the_persons_own_timezone(self):
        # 22:30 UTC on 7 December is already 8 December in Nairobi (UTC+3)
        fixed = datetime(2026, 12, 7, 22, 30, tzinfo=dt_timezone.utc)
        self.amina.profile.timezone = 'Africa/Nairobi'
        self.amina.profile.save()
        self.brian.profile.timezone = 'UTC'
        self.brian.profile.save()

        with patch('habits.dates.timezone.now', return_value=fixed):
            self.assertEqual(str(user_today(self.amina)), '2026-12-08')
            self.assertEqual(str(user_today(self.brian)), '2026-12-07')
            self.assertEqual(self.client.get('/api/today/').data['date'], '2026-12-08')