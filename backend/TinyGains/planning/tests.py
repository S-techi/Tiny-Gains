from datetime import datetime, timedelta, timezone as dt_timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from habits.views import user_today

from .models import Task
from .scoring import monday_of

User = get_user_model()


def make_user(email):
    return User.objects.create_user(email=email, name=email.split('@')[0], password='Str0ng-pass-123')


class Base(APITestCase):
    """We act as Amina. last_monday is a week that is already over, so it can be closed."""

    def setUp(self):
        self.amina = make_user('amina@example.com')
        self.brian = make_user('brian@example.com')
        self.client.force_authenticate(user=self.amina)
        self.today = user_today(self.amina)
        self.this_monday = monday_of(self.today)
        self.last_monday = self.this_monday - timedelta(days=7)
        self.next_monday = self.this_monday + timedelta(days=7)

    def add(self, week, title='A task', day_number=0, time=None, status=None):
        body = {'title': title, 'plannedDate': str(week + timedelta(days=day_number))}
        if time:
            body['plannedTime'] = time
        if status:
            body['status'] = status
        return self.client.post('/api/tasks/', body, format='json')

    def add_today(self, title, **extra):
        body = {'title': title, 'plannedDate': str(self.today), **extra}
        return self.client.post('/api/tasks/', body, format='json')

    def week(self, week):
        return self.client.get(f'/api/weeks/{week}/').data

    def task(self, week, title):
        return [t for t in self.week(week)['tasks'] if t['title'] == title][0]

    def confirm(self, week):
        return self.client.post(f'/api/weeks/{week}/confirm/')

    def tick(self, week, title, status='done'):
        task_id = self.task(week, title)['id']
        return self.client.patch(f'/api/tasks/{task_id}/', {'status': status}, format='json')

    def carry(self, task_id, to):
        return self.client.post(f'/api/tasks/{task_id}/carry/', {'to': to}, format='json')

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

    def test_other_people_cannot_change_delete_or_carry_my_task(self):
        self.add_today('My private task')
        task_id = self.task(self.this_monday, 'My private task')['id']
        self.client.force_authenticate(user=self.brian)
        url = f'/api/tasks/{task_id}/'
        self.assertEqual(self.client.patch(url, {'title': 'Hacked'}, format='json').status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(self.carry(task_id, 'delete').status_code, 404)
        self.assertEqual(Task.objects.get(id=task_id).title, 'My private task')


class AddingTasksTests(Base):
    def test_adding_a_task_creates_the_week(self):
        response = self.add(self.this_monday, 'Read a chapter', 2)
        self.assertEqual(response.status_code, 201)
        task = response.data['tasks'][0]
        self.assertEqual(task['title'], 'Read a chapter')
        self.assertEqual(task['plannedDate'], str(self.this_monday + timedelta(days=2)))
        self.assertIsNone(task['plannedTime'])
        self.assertEqual(task['status'], 'planned')
        self.assertFalse(task['addedLater'])

    def test_a_day_that_is_too_far_away_is_rejected(self):
        far_ahead = {'title': 'Far', 'plannedDate': str(self.today + timedelta(days=400))}
        far_back = {'title': 'Old', 'plannedDate': str(self.today - timedelta(days=100))}
        self.assertEqual(self.client.post('/api/tasks/', far_ahead, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/tasks/', far_back, format='json').status_code, 400)

    def test_an_empty_title_is_rejected(self):
        self.assertEqual(self.add(self.this_monday, '   ').status_code, 400)

    def test_a_week_must_start_on_a_monday(self):
        tuesday = self.this_monday + timedelta(days=1)
        self.assertEqual(self.client.get(f'/api/weeks/{tuesday}/').status_code, 400)

    def test_several_tasks_can_share_one_day(self):
        for title in ['One', 'Two', 'Three']:
            self.add(self.this_monday, title, 0)
        self.assertEqual(len(self.week(self.this_monday)['tasks']), 3)

    def test_a_task_can_have_an_optional_time_and_tasks_are_sorted_by_it(self):
        self.add(self.this_monday, 'Evening', 0, time='18:00')
        self.add(self.this_monday, 'Anytime', 0)
        self.add(self.this_monday, 'Morning', 0, time='08:30')
        titles = [t['title'] for t in self.week(self.this_monday)['tasks']]
        self.assertEqual(titles, ['Morning', 'Evening', 'Anytime'])
        self.assertEqual(self.task(self.this_monday, 'Morning')['plannedTime'], '08:30')
        self.assertIsNone(self.task(self.this_monday, 'Anytime')['plannedTime'])

    def test_a_bad_time_is_rejected(self):
        self.assertEqual(self.add(self.this_monday, 'Bad', 0, time='25:99').status_code, 400)
        self.assertEqual(self.add(self.this_monday, 'Bad', 0, time='banana').status_code, 400)

    def test_a_time_can_be_changed_and_cleared(self):
        self.add(self.this_monday, 'Timed', 0, time='08:00')
        task_id = self.task(self.this_monday, 'Timed')['id']
        url = f'/api/tasks/{task_id}/'
        self.client.patch(url, {'plannedTime': '09:45'}, format='json')
        self.assertEqual(self.task(self.this_monday, 'Timed')['plannedTime'], '09:45')
        self.client.patch(url, {'plannedTime': None}, format='json')
        self.assertIsNone(self.task(self.this_monday, 'Timed')['plannedTime'])

    def test_moving_a_task_to_another_day_of_the_same_week(self):
        self.add(self.this_monday, 'Move me', 0)
        task_id = self.task(self.this_monday, 'Move me')['id']
        new_day = str(self.this_monday + timedelta(days=3))
        url = f'/api/tasks/{task_id}/'
        self.assertEqual(self.client.patch(url, {'plannedDate': new_day}, format='json').status_code, 200)
        self.assertEqual(self.task(self.this_monday, 'Move me')['plannedDate'], new_day)
        outside = str(self.this_monday + timedelta(days=9))
        self.assertEqual(self.client.patch(url, {'plannedDate': outside}, format='json').status_code, 400)


class ScoreAndConfirmTests(Base):
    def test_cannot_confirm_an_empty_plan(self):
        self.assertEqual(self.confirm(self.this_monday).status_code, 400)

    def test_a_plan_with_tasks_on_just_one_day_can_be_confirmed(self):
        self.add(self.this_monday, 'Monday only', 0)
        response = self.confirm(self.this_monday)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['confirmed'])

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

    def test_a_task_added_for_today_after_confirming_is_added_later_and_does_not_count(self):
        self.add_today('Planned today')
        self.confirm(self.this_monday)
        self.tick(self.this_monday, 'Planned today')
        response = self.add_today('Extra')
        self.assertEqual(response.status_code, 201)
        self.assertTrue(self.task(self.this_monday, 'Extra')['addedLater'])
        data = self.week(self.this_monday)
        self.assertEqual((data['tasksPlanned'], data['score']), (1, 100))

    def test_tasks_added_for_days_that_have_not_started_still_count(self):
        self.add(self.next_monday, 'A', 0)
        self.confirm(self.next_monday)
        self.add(self.next_monday, 'B', 1)
        self.assertFalse(self.task(self.next_monday, 'B')['addedLater'])
        self.assertEqual(self.week(self.next_monday)['tasksPlanned'], 2)

    def test_which_tasks_can_be_deleted(self):
        # Before confirming, anything can go
        self.add(self.this_monday, 'Draft', 0)
        draft_id = self.task(self.this_monday, 'Draft')['id']
        self.assertEqual(self.client.delete(f'/api/tasks/{draft_id}/').status_code, 200)

        # After confirming, a day that has started is kept (use the wrap-up instead)
        self.add_today('Planned')
        self.confirm(self.this_monday)
        planned_id = self.task(self.this_monday, 'Planned')['id']
        self.assertEqual(self.client.delete(f'/api/tasks/{planned_id}/').status_code, 400)

        # A task added later can be removed
        self.add_today('Extra')
        extra_id = self.task(self.this_monday, 'Extra')['id']
        self.assertEqual(self.client.delete(f'/api/tasks/{extra_id}/').status_code, 200)

        # A day that has not started can be changed, even in a confirmed plan
        self.add(self.next_monday, 'Future', 0)
        self.confirm(self.next_monday)
        future_id = self.task(self.next_monday, 'Future')['id']
        self.assertEqual(self.client.delete(f'/api/tasks/{future_id}/').status_code, 200)


class CarryTests(Base):
    def test_delete_lets_a_task_go_and_it_stops_counting(self):
        self.add_today('Did it')
        self.add_today('Let it go')
        self.confirm(self.this_monday)
        self.tick(self.this_monday, 'Did it')
        task_id = self.task(self.this_monday, 'Let it go')['id']
        self.assertEqual(self.carry(task_id, 'delete').status_code, 200)
        self.assertEqual(self.task(self.this_monday, 'Let it go')['status'], 'dropped')
        self.assertEqual(self.week(self.this_monday)['score'], 100)

    def test_tomorrow_moves_the_task_when_it_is_the_same_week(self):
        wednesday = datetime(2026, 12, 9, 12, 0, tzinfo=dt_timezone.utc)
        with patch('habits.views.timezone.now', return_value=wednesday):
            self.client.post('/api/tasks/', {'title': 'Move on', 'plannedDate': '2026-12-09'}, format='json')
            task = self.task('2026-12-07', 'Move on')
            self.assertEqual(self.carry(task['id'], 'tomorrow').status_code, 200)
            moved = self.task('2026-12-07', 'Move on')
        self.assertEqual(moved['id'], task['id'])
        self.assertEqual(moved['plannedDate'], '2026-12-10')
        self.assertEqual(moved['carryCount'], 1)
        self.assertEqual(moved['status'], 'planned')

    def test_tomorrow_across_the_weekend_makes_a_copy_in_the_new_week(self):
        sunday = datetime(2026, 12, 13, 12, 0, tzinfo=dt_timezone.utc)
        with patch('habits.views.timezone.now', return_value=sunday):
            self.client.post('/api/tasks/', {'title': 'Over the weekend', 'plannedDate': '2026-12-13'}, format='json')
            original = self.task('2026-12-07', 'Over the weekend')
            self.assertEqual(self.carry(original['id'], 'tomorrow').status_code, 200)
            self.assertEqual(self.task('2026-12-07', 'Over the weekend')['status'], 'notDone')
            copy = self.task('2026-12-14', 'Over the weekend')
        self.assertEqual(copy['plannedDate'], '2026-12-14')
        self.assertEqual(copy['carryCount'], 1)
        self.assertEqual(copy['status'], 'planned')

    def test_next_week_makes_a_copy_on_the_same_weekday(self):
        self.add_today('Later')
        task_id = self.task(self.this_monday, 'Later')['id']
        self.assertEqual(self.carry(task_id, 'nextweek').status_code, 200)
        self.assertEqual(self.task(self.this_monday, 'Later')['status'], 'notDone')
        copy = self.task(self.next_monday, 'Later')
        self.assertEqual(copy['plannedDate'], str(self.next_monday + timedelta(days=self.today.weekday())))
        self.assertEqual(copy['carryCount'], 1)

    def test_an_old_task_can_be_carried_to_tomorrow(self):
        self.add(self.last_monday, 'Old', 0)
        task_id = self.task(self.last_monday, 'Old')['id']
        tomorrow = self.today + timedelta(days=1)
        self.assertEqual(self.carry(task_id, 'tomorrow').status_code, 200)
        self.assertEqual(self.task(self.last_monday, 'Old')['status'], 'notDone')
        copy = self.task(monday_of(tomorrow), 'Old')
        self.assertEqual(copy['plannedDate'], str(tomorrow))
        self.assertEqual(copy['carryCount'], 1)

    def test_a_task_from_a_day_that_has_not_come_cannot_be_carried(self):
        self.add(self.next_monday, 'Future', 0)
        task_id = self.task(self.next_monday, 'Future')['id']
        self.assertEqual(self.carry(task_id, 'tomorrow').status_code, 400)

    def test_a_finished_task_cannot_be_carried(self):
        self.add_today('Finished')
        self.tick(self.this_monday, 'Finished')
        task_id = self.task(self.this_monday, 'Finished')['id']
        self.assertEqual(self.carry(task_id, 'tomorrow').status_code, 400)

    def test_a_bad_choice_is_rejected(self):
        self.add_today('Anything')
        task_id = self.task(self.this_monday, 'Anything')['id']
        self.assertEqual(self.carry(task_id, 'yesterday').status_code, 400)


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

    def test_the_time_of_a_task_travels_with_it(self):
        self.add(self.last_monday, 'Timed', 1, time='09:15')
        self.confirm(self.last_monday)
        self.close(self.last_monday)
        self.assertEqual(self.week(self.this_monday)['tasks'][0]['plannedTime'], '09:15')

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

        self.assertEqual(self.task(self.this_monday, 'Move me')['plannedDate'], friday)
        shrunk = self.task(self.this_monday, 'Write one paragraph')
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
        url = f'/api/tasks/{task_id}/'
        self.assertEqual(self.client.patch(url, {'status': 'planned'}, format='json').status_code, 400)

    def test_a_task_that_keeps_moving_counts_how_many_times(self):
        two_weeks_ago = self.this_monday - timedelta(days=14)
        self.add(two_weeks_ago, 'Stubborn')
        self.confirm(two_weeks_ago)
        self.close(two_weeks_ago)        # moves into last week (count 1)
        self.close(self.last_monday)     # moves into this week (count 2)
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


class TodayPageTests(Base):
    """The Today page gets its tasks from the planner."""

    def today_data(self):
        return self.client.get('/api/today/').data

    def test_todays_tasks_appear_in_time_order(self):
        self.add_today('Later', plannedTime='18:00')
        self.add_today('Anytime')
        self.add_today('Early', plannedTime='07:00')
        titles = [t['title'] for t in self.today_data()['tasks']]
        self.assertEqual(titles, ['Early', 'Later', 'Anytime'])

    def test_progress_line_and_week_numbers(self):
        self.add_today('A')
        self.add_today('B')
        self.confirm(self.this_monday)
        self.tick(self.this_monday, 'A')
        data = self.today_data()
        self.assertEqual((data['progress']['tasksDone'], data['progress']['tasksTotal']), (1, 2))
        self.assertEqual(data['week'], {'tasksPlanned': 2, 'tasksDone': 1, 'scoreSoFar': 50})

    def test_ticking_a_task_counts_as_showing_up(self):
        self.add_today('A')
        self.assertEqual(self.today_data()['streak'], 0)
        self.tick(self.this_monday, 'A')
        self.assertEqual(self.today_data()['streak'], 1)

    def test_tasks_that_were_let_go_do_not_show(self):
        self.add_today('Gone')
        task_id = self.task(self.this_monday, 'Gone')['id']
        self.carry(task_id, 'delete')
        self.assertEqual(self.today_data()['tasks'], [])