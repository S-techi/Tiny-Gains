"""
The workers of the planning app: weekly plans and their tasks.
Sections: 1) small helpers  2) how a plan looks to React  3) closing a week  4) the views
"""
from datetime import timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_time
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from habits.views import user_today

from .models import Task, WeeklyPlan
from .scoring import monday_of, score_of, sort_tasks, task_payload, week_numbers


# ---------- 1. Small helpers ----------

def read_week_start(text):
    """The week in the address must be a real date, and a Monday."""
    try:
        day = parse_date(text)
    except ValueError:
        day = None
    if day is None or day.weekday() != 0:
        raise ValidationError({'detail': 'A week must start on a Monday, like 2026-12-07.'})
    return day


def date_in_week(value, week_start):
    """A day that must fall inside a given week."""
    try:
        day = parse_date(str(value or ''))
    except ValueError:
        day = None
    if day is None or not (week_start <= day <= week_start + timedelta(days=6)):
        raise ValidationError({'detail': 'That day is not in this week.'})
    return day


def read_task_date(value, today):
    """A task's day: any real date, but not absurdly far away."""
    try:
        day = parse_date(str(value or ''))
    except ValueError:
        day = None
    if day is None:
        raise ValidationError({'detail': 'Please choose a day for the task.'})
    if not (today - timedelta(days=60) <= day <= today + timedelta(days=120)):
        raise ValidationError({'detail': 'That day is too far away.'})
    return day


def read_time(value):
    """An optional time like '08:30'. Empty means the task has no time."""
    if value in (None, ''):
        return None
    try:
        parsed = parse_time(str(value))
    except ValueError:
        parsed = None
    if parsed is None:
        raise ValidationError({'detail': 'That time does not look right. Use hours and minutes, like 08:30.'})
    return parsed.replace(second=0, microsecond=0)


def clean_title(value):
    title = str(value or '').strip()
    if not title:
        raise ValidationError({'detail': 'Please write what you plan to do.'})
    if len(title) > 200:
        raise ValidationError({'detail': 'Please keep it under 200 characters.'})
    return title


# ---------- 2. How a plan looks to React ----------

def plan_payload(user, week_start):
    """Everything React needs to show one week. A week with no plan yet is just empty."""
    plan = WeeklyPlan.objects.filter(owner=user, week_start=week_start).first()
    tasks = sort_tasks(list(plan.tasks.all())) if plan else []
    week_end = week_start + timedelta(days=6)

    planned, done, live_score = week_numbers(plan)
    # Once the week is closed, the saved score is final
    score = plan.score if plan and plan.closed_at else live_score

    return {
        'weekStart': week_start.isoformat(),
        'weekEnd': week_end.isoformat(),
        'confirmed': bool(plan and plan.confirmed_at),
        'closed': bool(plan and plan.closed_at),
        'ended': user_today(user) >= week_end,  # a week can only be closed once it is over
        'score': score,
        'tasksPlanned': planned,
        'tasksDone': done,
        'review': {
            'easiest': plan.review_easiest if plan else '',
            'hardest': plan.review_hardest if plan else '',
            'adjustment': plan.review_adjustment if plan else '',
        },
        'tasks': [task_payload(task) for task in tasks],
    }


# ---------- 3. Closing a week (the Sunday review) ----------

def close_week(user, plan, decisions, review):
    """Work out the score, and carry the unfinished tasks into next week.

    decisions says what to do with each unfinished task:
    keep (same day next week), move (another day), smaller (new title), letgo (drop it).
    """
    next_start = plan.week_start + timedelta(days=7)
    next_plan, _ = WeeklyPlan.objects.get_or_create(owner=user, week_start=next_start)

    for task in plan.tasks.filter(status=Task.PLANNED):
        choice = decisions.get(task.id, {})
        action = choice.get('action', 'keep')

        if action == 'letgo':
            task.status = Task.DROPPED  # let go on purpose, so it does not count against the score
            task.save(update_fields=['status'])
            continue

        # Anything else: it was not done this week, and a copy moves on to next week
        task.status = Task.NOT_DONE
        task.save(update_fields=['status'])

        new_date = next_start + timedelta(days=task.planned_date.weekday())
        new_title = task.title
        if action == 'move':
            new_date = date_in_week(choice.get('date'), next_start)
        elif action == 'smaller':
            new_title = clean_title(choice.get('title'))

        Task.objects.create(
            owner=user,
            plan=next_plan,
            planned_date=new_date,
            planned_time=task.planned_time,
            title=new_title,
            carried_from=task,
            carry_count=task.carry_count + 1,
        )

    plan.score = score_of(list(plan.tasks.all())) if plan.confirmed_at else None
    plan.closed_at = timezone.now()
    plan.review_easiest = str(review.get('easiest', ''))[:2000]
    plan.review_hardest = str(review.get('hardest', ''))[:2000]
    plan.review_adjustment = str(review.get('adjustment', ''))[:2000]
    plan.save()


# ---------- 4. The views ----------

class NowView(APIView):
    """Which weeks matter today. On Sundays we plan the coming week, otherwise this week."""

    def get(self, request):
        today = user_today(request.user)
        this_week = monday_of(today)
        next_week = this_week + timedelta(days=7)
        plan_week = next_week if today.weekday() == 6 else this_week
        return Response({
            'today': today.isoformat(),
            'thisWeek': this_week.isoformat(),
            'nextWeek': next_week.isoformat(),
            'planWeek': plan_week.isoformat(),
        })


class WeekView(APIView):
    def get(self, request, start):
        return Response(plan_payload(request.user, read_week_start(start)))


class TaskCreateView(APIView):
    def post(self, request):
        """Add a task to any day. The week is found from the day."""
        user = request.user
        today = user_today(user)
        title = clean_title(request.data.get('title'))
        planned_date = read_task_date(request.data.get('plannedDate'), today)
        planned_time = read_time(request.data.get('plannedTime'))
        status = request.data.get('status', Task.PLANNED)  # 'done' is for things already done
        if status not in (Task.PLANNED, Task.DONE):
            raise ValidationError({'detail': 'A new task can only be planned or done.'})

        week_start = monday_of(planned_date)
        plan, _ = WeeklyPlan.objects.get_or_create(owner=user, week_start=week_start)
        if plan.closed_at:
            raise ValidationError({'detail': 'That week is closed.'})

        Task.objects.create(
            owner=user,
            plan=plan,
            planned_date=planned_date,
            planned_time=planned_time,
            title=title,
            status=status,
            # Added after confirming, for a day that has already started
            added_later=plan.confirmed_at is not None and planned_date <= today,
        )
        return Response(plan_payload(user, week_start), status=201)


class TaskView(APIView):
    def patch(self, request, task_id):
        """Tick a task, rename it, change its day or time, or mark it a win."""
        task = get_object_or_404(Task.objects.select_related('plan'), id=task_id, owner=request.user)
        plan = task.plan
        if plan.closed_at:
            raise ValidationError({'detail': 'That week is closed.'})
        if task.status in (Task.NOT_DONE, Task.DROPPED):
            raise ValidationError({'detail': 'That task has already moved on or been let go.'})

        data = request.data
        if 'title' in data:
            task.title = clean_title(data['title'])
        if 'plannedDate' in data:
            task.planned_date = date_in_week(data['plannedDate'], plan.week_start)
        if 'plannedTime' in data:
            task.planned_time = read_time(data['plannedTime'])
        if 'status' in data:
            if data['status'] not in (Task.PLANNED, Task.DONE):
                raise ValidationError({'detail': 'A task can only be marked done or not done.'})
            task.status = data['status']
        if 'isWin' in data:
            task.is_win = bool(data['isWin'])
        task.save()

        return Response(plan_payload(request.user, plan.week_start))

    def delete(self, request, task_id):
        """Remove a task. In a confirmed plan, only days that have not started can be removed."""
        task = get_object_or_404(Task.objects.select_related('plan'), id=task_id, owner=request.user)
        plan = task.plan
        if plan.closed_at:
            raise ValidationError({'detail': 'That week is closed.'})
        if task.status in (Task.NOT_DONE, Task.DROPPED):
            raise ValidationError({'detail': 'That task has already moved on or been let go.'})

        today = user_today(request.user)
        if plan.confirmed_at and not task.added_later and task.planned_date <= today:
            raise ValidationError({
                'detail': 'This task is part of your confirmed plan. At the end of the day you can move it or let it go.',
            })

        week_start = plan.week_start
        task.delete()
        return Response(plan_payload(request.user, week_start))


class CarryTaskView(APIView):
    def post(self, request, task_id):
        """The end-of-day choice for an unfinished task: tomorrow, next week, or delete."""
        user = request.user
        task = get_object_or_404(Task.objects.select_related('plan'), id=task_id, owner=user)
        plan = task.plan
        today = user_today(user)

        if plan.closed_at:
            raise ValidationError({'detail': 'That week is closed.'})
        if task.status != Task.PLANNED:
            raise ValidationError({'detail': 'Only a task that is not finished can be carried over.'})
        if task.planned_date > today:
            raise ValidationError({'detail': 'That day has not come yet.'})

        choice = request.data.get('to')
        if choice not in ('tomorrow', 'next', 'nextweek', 'delete'):
            raise ValidationError({'detail': 'Choose tomorrow, next, next week or delete.'})

        with transaction.atomic():
            if choice == 'delete':
                task.status = Task.DROPPED  # let go on purpose: it stops counting towards the score
                task.save(update_fields=['status'])
            else:
                if choice == 'tomorrow':
                    target = today + timedelta(days=1)
                elif choice == 'next':
                    # The day after the task's own day, but never a day that has already gone by.
                    # So Monday's unfinished task goes to Tuesday, even when you carry it on Tuesday.
                    target = max(task.planned_date + timedelta(days=1), today)
                else:
                    target = monday_of(today) + timedelta(days=7 + task.planned_date.weekday())

                target_start = monday_of(target)
                if target_start == plan.week_start:
                    # Same week: just move the task
                    task.planned_date = target
                    task.carry_count += 1
                    task.save(update_fields=['planned_date', 'carry_count'])
                else:
                    # A different week: this one counts as not done, and a copy moves on
                    target_plan, _ = WeeklyPlan.objects.get_or_create(owner=user, week_start=target_start)
                    if target_plan.closed_at:
                        raise ValidationError({'detail': 'That week is closed.'})
                    task.status = Task.NOT_DONE
                    task.save(update_fields=['status'])
                    Task.objects.create(
                        owner=user,
                        plan=target_plan,
                        planned_date=target,
                        planned_time=task.planned_time,
                        title=task.title,
                        carried_from=task,
                        carry_count=task.carry_count + 1,
                    )

        return Response(plan_payload(user, plan.week_start))


class ConfirmWeekView(APIView):
    def post(self, request, start):
        """Confirm the plan. Tasks on just one day are enough."""
        week_start = read_week_start(start)
        plan = WeeklyPlan.objects.filter(owner=request.user, week_start=week_start).first()
        if plan is None or not plan.tasks.exclude(status=Task.DROPPED).exists():
            raise ValidationError({'detail': 'Add at least one task before you confirm your plan.'})
        if plan.closed_at:
            raise ValidationError({'detail': 'That week is closed.'})

        if plan.confirmed_at is None:
            plan.confirmed_at = timezone.now()
            plan.save(update_fields=['confirmed_at'])
        return Response(plan_payload(request.user, week_start))


class CloseWeekView(APIView):
    def post(self, request, start):
        """The Sunday review: save the score and carry unfinished tasks into next week."""
        week_start = read_week_start(start)
        user = request.user
        if user_today(user) < week_start + timedelta(days=6):
            raise ValidationError({'detail': 'This week is not over yet. You can close it on Sunday.'})

        raw = request.data.get('decisions') or []
        if not isinstance(raw, list):
            raise ValidationError({'detail': 'Decisions must be a list.'})
        decisions = {}
        for item in raw:
            try:
                decisions[int(item['taskId'])] = item
            except (KeyError, TypeError, ValueError):
                raise ValidationError({'detail': 'Each decision needs a taskId.'})

        review = request.data.get('review') or {}

        # Either everything is saved, or nothing is
        with transaction.atomic():
            plan, _ = WeeklyPlan.objects.get_or_create(owner=user, week_start=week_start)
            if plan.closed_at is None:  # closing twice must never carry tasks twice
                close_week(user, plan, decisions, review)

        return Response(plan_payload(user, week_start))