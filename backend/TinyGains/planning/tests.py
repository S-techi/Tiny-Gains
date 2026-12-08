from datetime import datetime, timedelta, timezone as dt_timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from habits.views import user_today

from .models import Task, WeeklyPlan
from .views import monday_of

User = get_user_model()


def make_user(email):
    return User.objects.create_user(email=email, name=email.split('@')[0], password='Str0ng-pass-123')


class Base(APITestCase):
    """We act as Amina. last_monday is a week that is already over, so it can be closed."""

    def setUp(self):
        self.amina = make_user('amina@example.com')
        self.brian = make_user('brian@example.com')
        self.client.force_authenticate(user=self.amina)
        self.this_monday = monday_of(user_today(self.amina))
        self.last_monday = self.this_monday - timedelta(days=7)

    def add(self, week, title='A task', day_number=0):
        day = week + timedelta(days=day_number)
        return self.client.post(
            f'/api/weeks/{week}/tasks/', {'title': title, 'plannedDate': str(day)}, format='json'
        )

    def week(self, week):
        return self.client.get(f'/api/weeks/{week}/').data

    def task(self, week, title):
        return [t for t in self.week(week)['tasks'] if t['title'] == title][0]

    def confirm(self, week):
        return self.client.post(f'/api/weeks/{week}/confirm/')

    def tick(self, week, title, status='done'):
        task_id = self.task(week, title)['id']
        return self.client.patch(f'/api/tasks/{task_id}/', {'status': status}, format='json')

    def close(self, week, decisions=None):
        body = {} if decisions is None else {'decisions': decisions}
        return self.client.post(f'/api/weeks/{week}/close/', body, format='json')


class PrivacyTests(Base):
    def test_anonymous_user_is_turned_away(self):
        self.client.force_authenticate(user=None)
        self.assertIn(self.client.get(f'/api/weeks/{self.this_monday}/').status_code, (401, 403))

    def test_other_people_see_none_of_my_plan(self):
        self.add(self.this_monday, 'My private task')
        self.client.force_authenticate(user=self.brian)
        self.assertEqual(self.week(self.this_monday)['tasks'], [])

    def test_other_people_cannot_change_or_delete_my_task(self):
        self.add(self.this_monday, 'My private task')
        task_id = self.task(self.this_monday, 'My private task')['id']
        self.client.force_authenticate(user=self.brian)
        url = f'/api/tasks/{task_id}/'
        self.assertEqual(self.client.patch(url, {'title': 'Hacked'}, format='json').status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(Task.objects.get(id=task_id).title, 'My private task')


class AddingTasksTests(Base):
    def test_adding_a_task_creates_the_week(self):
        response = self.add(self.this_monday, 'Read a chapter', 2)
        self.assertEqual(response.status_code, 201)
        task = response.data['tasks'][0]
        self.assertEqual(task['title'], 'Read a chapter')
        self.assertEqual(task['plannedDate'], str(self.this_monday + timedelta(days=2)))
        self.assertEqual(task['status'], 'planned')
        self.assertFalse(task['addedLater'])

    def test_a_day_outside_the_week_is_rejected(self):
        response = self.add(self.this_monday, 'Too far', 8)
        self.assertEqual(response.status_code, 400)

    def test_an_empty_title_is_rejected(self):
        self.assertEqual(self.add(self.this_monday, '   ').status_code, 400)

    def test_a_week_must_start_on_a_monday(self):
        tuesday = self.this_monday + timedelta(days=1)
        self.assertEqual(self.client.get(f'/api/weeks/{tuesday}/').status_code, 400)

    def test_moving_a_task_to_another_day_of_the_same_week(self):
        self.add(self.this_monday, 'Move me', 0)
        task_id = self.task(self.this_monday, 'Move me')['id']
        new_day = str(self.this_monday + timedelta(days=3))
        response = self.client.patch(f'/api/tasks/{task_id}/', {'plannedDate': new_day}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.task(self.this_monday, 'Move me')['plannedDate'], new_day)
        outside = str(self.this_monday + timedelta(days=9))
        self.assertEqual(
            self.client.patch(f'/api/tasks/{task_id}/', {'plannedDate': outside}, format='json').status_code,
            400,
        )


class ScoreAndConfirmTests(Base):
    def test_cannot_confirm_an_empty_plan(self):
        self.assertEqual(self.confirm(self.this_monday).status_code, 400)

    def test_no_score_until_the_plan_is_confirmed(self):
        self.add(self.last_monday, 'One')
        self.assertIsNone(self.week(self.last_monday)['score'])

    def test_score_is_done_divided_by_planned(self):
        for number, title in enumerate(['A', 'B', 'C', 'D']):
            self.add(self.last_monday, title, number)
        self.confirm(self.last_monday)
        for title in ['A', 'B', 'C']:
            self.tick(self.last_monday, title)
        data = self.week(self.last_monday)
        self.assertEqual((data['tasksPlanned'], data['tasksDone'], data['score']), (4, 3, 75))

    def test_tasks_added_later_do_not_change_the_score(self):
        self.add(self.last_monday, 'A', 0)
        self.add(self.last_monday, 'B', 1)
        self.confirm(self.last_monday)
        self.tick(self.last_monday, 'A')
        self.assertEqual(self.week(self.last_monday)['score'], 50)

        extra = self.add(self.last_monday, 'Extra', 2)
        self.assertTrue(self.task(self.last_monday, 'Extra')['addedLater'])
        self.tick(self.last_monday, 'Extra')
        data = self.week(self.last_monday)
        self.assertEqual(extra.status_code, 201)
        self.assertEqual((data['tasksPlanned'], data['score']), (2, 50))

    def test_confirmed_tasks_cannot_be_deleted_but_extras_and_drafts_can(self):
        self.add(self.this_monday, 'Draft', 0)
        draft_id = self.task(self.this_monday, 'Draft')['id']
        self.assertEqual(self.client.delete(f'/api/tasks/{draft_id}/').status_code, 200)  # before confirming

        self.add(self.this_monday, 'Planned', 0)
        self.confirm(self.this_monday)
        planned_id = self.task(self.this_monday, 'Planned')['id']
        self.assertEqual(self.client.delete(f'/api/tasks/{planned_id}/').status_code, 400)

        self.add(self.this_monday, 'Extra', 1)
        extra_id = self.task(self.this_monday, 'Extra')['id']
        self.assertEqual(self.client.delete(f'/api/tasks/{extra_id}/').status_code, 200)


class CloseWeekTests(Base):
    def plan_last_week(self):
        """One finished task and one unfinished task, confirmed."""
        self.add(self.last_monday, 'Finished', 0)
        self.add(self.last_monday, 'Unfinished', 2)
        self.confirm(self.last_monday)
        self.tick(self.last_monday, 'Finished')

    def test_unfinished_tasks_carry_over_and_the_score_is_saved(self):
        self.plan_last_week()
        response = self.close(self.last_monday)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['closed'])
        self.assertEqual(response.data['score'], 50)
        self.assertEqual(self.task(self.last_monday, 'Unfinished')['status'], 'notDone')

        carried = self.week(self.this_monday)['tasks']
        self.assertEqual(len(carried), 1)
        self.assertEqual(carried[0]['title'], 'Unfinished')
        self.assertEqual(carried[0]['carryCount'], 1)
        self.assertEqual(carried[0]['plannedDate'], str(self.this_monday + timedelta(days=2)))
        self.assertEqual(carried[0]['status'], 'planned')
        self.assertFalse(carried[0]['addedLater'])

    def test_closing_twice_does_not_carry_tasks_twice(self):
        self.plan_last_week()
        self.close(self.last_monday)
        second = self.close(self.last_monday)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.data['score'], 50)
        self.assertEqual(len(self.week(self.this_monday)['tasks']), 1)

    def test_letting_go_removes_the_task_from_the_score_and_does_not_carry_it(self):
        self.plan_last_week()
        task_id = self.task(self.last_monday, 'Unfinished')['id']
        response = self.close(self.last_monday, [{'taskId': task_id, 'action': 'letgo'}])
        self.assertEqual(response.data['score'], 100)
        self.assertEqual(self.task(self.last_monday, 'Unfinished')['status'], 'dropped')
        self.assertEqual(self.week(self.this_monday)['tasks'], [])

    def test_moving_and_making_a_task_smaller(self):
        self.add(self.last_monday, 'Move me', 0)
        self.add(self.last_monday, 'Shrink me', 1)
        self.confirm(self.last_monday)
        move_id = self.task(self.last_monday, 'Move me')['id']
        shrink_id = self.task(self.last_monday, 'Shrink me')['id']
        friday = str(self.this_monday + timedelta(days=4))

        self.close(self.last_monday, [
            {'taskId': move_id, 'action': 'move', 'date': friday},
            {'taskId': shrink_id, 'action': 'smaller', 'title': 'Write one paragraph'},
        ])

        moved = self.task(self.this_monday, 'Move me')
        shrunk = self.task(self.this_monday, 'Write one paragraph')
        self.assertEqual(moved['plannedDate'], friday)
        self.assertEqual(shrunk['plannedDate'], str(self.this_monday + timedelta(days=1)))

    def test_a_bad_decision_changes_nothing(self):
        self.plan_last_week()
        task_id = self.task(self.last_monday, 'Unfinished')['id']
        outside = str(self.last_monday)  # not in next week
        response = self.close(self.last_monday, [{'taskId': task_id, 'action': 'move', 'date': outside}])
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.task(self.last_monday, 'Unfinished')['status'], 'planned')
        self.assertFalse(self.week(self.last_monday)['closed'])
        self.assertEqual(self.week(self.this_monday)['tasks'], [])

    def test_a_week_that_is_not_over_cannot_be_closed(self):
        self.add(self.this_monday, 'Still going')
        self.assertEqual(self.close(self.this_monday).status_code, 400)

    def test_a_closed_week_is_read_only(self):
        self.plan_last_week()
        self.close(self.last_monday)
        task_id = self.task(self.last_monday, 'Finished')['id']
        self.assertEqual(self.add(self.last_monday, 'Too late').status_code, 400)
        self.assertEqual(
            self.client.patch(f'/api/tasks/{task_id}/', {'status': 'planned'}, format='json').status_code, 400
        )

    def test_a_task_that_keeps_moving_counts_how_many_times(self):
        two_weeks_ago = self.this_monday - timedelta(days=14)
        self.add(two_weeks_ago, 'Stubborn')
        self.confirm(two_weeks_ago)
        self.close(two_weeks_ago)          # moves into last week (count 1)
        self.close(self.last_monday)       # moves into this week (count 2)
        self.assertEqual(self.task(self.this_monday, 'Stubborn')['carryCount'], 2)

    def test_the_review_answers_are_saved(self):
        self.plan_last_week()
        self.client.post(
            f'/api/weeks/{self.last_monday}/close/',
            {'review': {'easiest': 'Reading', 'hardest': 'Exercise', 'adjustment': 'Fewer tasks'}},
            format='json',
        )
        review = self.week(self.last_monday)['review']
        self.assertEqual(review, {'easiest': 'Reading', 'hardest': 'Exercise', 'adjustment': 'Fewer tasks'})


class NowTests(Base):
    def test_on_a_sunday_we_plan_the_coming_week(self):
        sunday = datetime(2026, 12, 13, 12, 0, tzinfo=dt_timezone.utc)
        with patch('habits.views.timezone.now', return_value=sunday):
            data = self.client.get('/api/weeks/now/').data
        self.assertEqual(data['thisWeek'], '2026-12-07')
        self.assertEqual(data['planWeek'], '2026-12-14')

    def test_on_other_days_we_plan_this_week(self):
        wednesday = datetime(2026, 12, 9, 12, 0, tzinfo=dt_timezone.utc)
        with patch('habits.views.timezone.now', return_value=wednesday):
            data = self.client.get('/api/weeks/now/').data
        self.assertEqual(data['planWeek'], '2026-12-07')