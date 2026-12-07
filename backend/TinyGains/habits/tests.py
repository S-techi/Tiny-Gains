from datetime import date, datetime, timedelta, timezone as dt_timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase
from rest_framework.test import APITestCase

from .models import DailyEntry, GrowthArea, Habit, HabitLog, Prompt, PromptPack
from .views import calculate_streak, user_today

User = get_user_model()


def make_user(email):
    return User.objects.create_user(email=email, name=email.split('@')[0], password='Str0ng-pass-123')


class Base(APITestCase):
    """Two people, Amina and Brian. Amina has a growth area and one habit. We act as Amina."""

    def setUp(self):
        self.amina = make_user('amina@example.com')
        self.brian = make_user('brian@example.com')
        self.pack = PromptPack.objects.get(key='observation')
        self.area = GrowthArea.objects.create(
            owner=self.amina, title='Observation',
            identity_statement='I am becoming someone who notices details.', pack=self.pack,
        )
        self.habit = Habit.objects.create(
            owner=self.amina, growth_area=self.area, name='Observe my surroundings',
            two_minute_version='Notice 3 things', cue='After lunch',
        )
        self.client.force_authenticate(user=self.amina)
        self.today = user_today(self.amina)

    def save_today(self, payload):
        return self.client.put('/api/today/', payload, format='json')

    def log(self, status='done', day=None, reason=None):
        payload = {'habitId': self.habit.id, 'date': str(day or self.today), 'status': status}
        if reason:
            payload['reason'] = reason
        return self.client.put('/api/habit-logs/', payload, format='json')


# ---------- The streak rule ----------

class StreakTests(SimpleTestCase):
    TODAY = date(2026, 12, 7)

    def streak(self, *days_ago):
        days = {self.TODAY - timedelta(days=n) for n in days_ago}
        return calculate_streak(days, self.TODAY)

    def test_no_days_means_zero(self):
        self.assertEqual(self.streak(), 0)

    def test_three_days_in_a_row_ending_today(self):
        self.assertEqual(self.streak(0, 1, 2), 3)

    def test_today_not_done_yet_does_not_break_the_streak(self):
        self.assertEqual(self.streak(1, 2, 3), 3)

    def test_one_missed_day_does_not_break_the_streak(self):
        self.assertEqual(self.streak(0, 2, 3), 3)

    def test_one_missed_yesterday_and_nothing_yet_today_keeps_it_alive(self):
        self.assertEqual(self.streak(2, 3), 2)

    def test_two_missed_days_in_a_row_reset_to_zero(self):
        self.assertEqual(self.streak(3, 4, 5), 0)

    def test_two_missed_days_after_showing_up_today_starts_again_at_one(self):
        self.assertEqual(self.streak(0, 3, 4), 1)


# ---------- Privacy: nobody sees anyone else's data ----------

class PrivacyTests(Base):
    def test_anonymous_user_is_turned_away(self):
        self.client.force_authenticate(user=None)
        self.assertIn(self.client.get('/api/habits/').status_code, (401, 403))

    def test_each_person_sees_only_their_own_habits(self):
        self.assertEqual(len(self.client.get('/api/habits/').data), 1)
        self.client.force_authenticate(user=self.brian)
        self.assertEqual(len(self.client.get('/api/habits/').data), 0)

    def test_other_person_cannot_read_change_or_delete_my_habit(self):
        self.client.force_authenticate(user=self.brian)
        url = f'/api/habits/{self.habit.id}/'
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.patch(url, {'name': 'Hacked'}, format='json').status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.habit.refresh_from_db()
        self.assertEqual(self.habit.name, 'Observe my surroundings')

    def test_other_person_cannot_attach_a_habit_to_my_growth_area(self):
        self.client.force_authenticate(user=self.brian)
        response = self.client.post(
            '/api/habits/', {'growthAreaId': self.area.id, 'name': 'Sneaky'}, format='json'
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Habit.objects.filter(name='Sneaky').exists())

    def test_other_person_cannot_tick_my_habit(self):
        self.client.force_authenticate(user=self.brian)
        self.assertEqual(self.log().status_code, 400)
        self.assertEqual(HabitLog.objects.count(), 0)

    def test_custom_questions_are_private(self):
        created = self.client.post(
            '/api/prompts/', {'growthAreaId': self.area.id, 'text': 'What colour stood out?'}, format='json'
        )
        self.assertEqual(created.status_code, 201)
        self.client.force_authenticate(user=self.brian)
        self.assertEqual(len(self.client.get('/api/prompts/').data), 0)

    def test_other_people_see_none_of_my_day(self):
        self.save_today({'entry': {'bestPart': 'A private thought'}})
        self.client.force_authenticate(user=self.brian)
        data = self.client.get('/api/today/').data
        self.assertEqual(data['habits'], [])
        self.assertEqual(data['entry']['bestPart'], '')


# ---------- Growth areas, habits and ticking ----------

class HabitsTests(Base):
    def test_eight_growth_areas_with_three_questions_each(self):
        self.assertEqual(PromptPack.objects.count(), 8)
        for pack in PromptPack.objects.all():
            self.assertEqual(pack.prompts.count(), 3, pack.key)

    def test_create_a_growth_area_from_a_pack(self):
        response = self.client.post(
            '/api/growth-areas/', {'title': 'Reading', 'packKey': 'reading'}, format='json'
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.data['prompts']), 3)

    def test_create_a_habit(self):
        response = self.client.post(
            '/api/habits/',
            {'growthAreaId': self.area.id, 'name': 'Write 3 lines', 'tinyVersion': 'One sentence'},
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Habit.objects.get(id=response.data['id']).owner, self.amina)

    def test_deleting_a_habit_hides_it_and_keeps_its_history(self):
        self.log()
        self.assertEqual(self.client.delete(f'/api/habits/{self.habit.id}/').status_code, 204)
        self.habit.refresh_from_db()
        self.assertTrue(self.habit.archived)
        self.assertEqual(self.habit.logs.count(), 1)
        self.assertEqual(len(self.client.get('/api/habits/').data), 0)
        self.assertEqual(len(self.client.get('/api/habits/?includeArchived=true').data), 1)

    def test_ticking_twice_updates_the_same_log(self):
        self.log('done')
        self.log('partly')
        self.assertEqual(HabitLog.objects.count(), 1)
        self.assertEqual(HabitLog.objects.get().status, 'partly')

    def test_skip_reason_is_kept_only_for_skipped(self):
        self.log('skipped', reason='tired')
        self.assertEqual(HabitLog.objects.get().skip_reason, 'tired')
        self.log('done', reason='tired')
        self.assertEqual(HabitLog.objects.get().skip_reason, '')

    def test_future_and_old_days_are_rejected(self):
        self.assertEqual(self.log(day=self.today + timedelta(days=1)).status_code, 400)
        self.assertEqual(self.log(day=self.today - timedelta(days=7)).status_code, 200)
        self.assertEqual(self.log(day=self.today - timedelta(days=8)).status_code, 400)


# ---------- The Today page ----------

class TodayTests(Base):
    def test_a_fresh_day(self):
        data = self.client.get('/api/today/').data
        self.assertEqual(data['date'], str(self.today))
        self.assertEqual(data['dayNumber'], 1)
        self.assertEqual(data['streak'], 0)
        self.assertEqual(data['tasks'], [])
        self.assertEqual(len(data['habits']), 1)
        self.assertIsNone(data['habits'][0]['status'])
        self.assertEqual(data['area']['name'], 'Observation')
        self.assertEqual(len(data['area']['prompts']), 3)
        self.assertEqual(data['progress']['habitsTotal'], 1)

    def test_saving_twice_updates_the_same_check_in(self):
        self.save_today({'entry': {'bestPart': 'First version'}})
        self.save_today({'entry': {'bestPart': 'Second version'}})
        self.assertEqual(DailyEntry.objects.count(), 1)
        self.assertEqual(DailyEntry.objects.get().best_part, 'Second version')

    def test_a_partial_save_keeps_the_other_fields(self):
        self.save_today({'entry': {'bestPart': 'Keep me', 'rating': 5}})
        self.save_today({'entry': {'worstPart': 'Traffic'}})
        entry = DailyEntry.objects.get()
        self.assertEqual((entry.best_part, entry.rating, entry.worst_part), ('Keep me', 5, 'Traffic'))

    def test_saving_an_answer_to_an_area_question(self):
        prompt = self.pack.prompts.first()
        self.save_today({'answers': [{'promptId': prompt.id, 'answer': 'A red bicycle'}]})
        data = self.client.get('/api/today/').data
        answered = [p for p in data['area']['prompts'] if p['id'] == prompt.id][0]
        self.assertEqual(answered['answer'], 'A red bicycle')

    def test_cannot_answer_someone_elses_custom_question(self):
        secret = Prompt.objects.create(
            owner=self.brian,
            growth_area=GrowthArea.objects.create(owner=self.brian, title='Writing'),
            question_text="Brian's private question",
        )
        response = self.save_today({'answers': [{'promptId': secret.id, 'answer': 'Sneaky'}]})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(DailyEntry.objects.count(), 0)

    def test_a_rating_outside_one_to_five_is_rejected(self):
        self.assertEqual(self.save_today({'entry': {'rating': 9}}).status_code, 400)

    def test_filling_in_a_past_day(self):
        yesterday = self.today - timedelta(days=1)
        response = self.save_today({'date': str(yesterday), 'entry': {'learned': 'Something old'}})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['isToday'])
        eight = self.today - timedelta(days=8)
        self.assertEqual(self.client.get(f'/api/today/?date={eight}').status_code, 400)

    def test_ticking_a_habit_starts_the_streak_and_the_progress_line(self):
        self.log('done')
        data = self.client.get('/api/today/').data
        self.assertEqual(data['streak'], 1)
        self.assertEqual(data['progress']['habitsDone'], 1)

    def test_skipping_alone_does_not_count_as_showing_up(self):
        self.log('skipped')
        self.assertEqual(self.client.get('/api/today/').data['streak'], 0)

    def test_a_reflection_alone_counts_but_an_empty_one_does_not(self):
        self.save_today({'entry': {'mood': ''}})
        self.assertEqual(self.client.get('/api/today/').data['streak'], 0)
        self.save_today({'entry': {'bestPart': 'Words only'}})
        self.assertEqual(self.client.get('/api/today/').data['streak'], 1)

    def test_one_missed_day_keeps_the_streak(self):
        self.log('done')
        self.log('done', day=self.today - timedelta(days=2))
        self.log('done', day=self.today - timedelta(days=3))
        self.assertEqual(self.client.get('/api/today/').data['streak'], 3)

    def test_today_follows_the_persons_own_timezone(self):
        # 22:30 UTC on 7 December is already 8 December in Nairobi (UTC+3)
        fixed = datetime(2026, 12, 7, 22, 30, tzinfo=dt_timezone.utc)
        self.amina.profile.timezone = 'Africa/Nairobi'
        self.amina.profile.save()
        self.brian.profile.timezone = 'UTC'
        self.brian.profile.save()
        with patch('habits.views.timezone.now', return_value=fixed):
            self.assertEqual(str(user_today(self.amina)), '2026-12-08')
            self.assertEqual(str(user_today(self.brian)), '2026-12-07')