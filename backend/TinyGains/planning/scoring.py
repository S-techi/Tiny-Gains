"""
Shared helpers for tasks and scores.
Both the planning pages and the Today page use these, so the maths lives in one place.
"""
from datetime import time, timedelta

from .models import Task


def monday_of(day):
    """The Monday of the week a date falls in."""
    return day - timedelta(days=day.weekday())


def counted_tasks(tasks):
    """Tasks that count towards the score: planned ahead, and not let go."""
    return [task for task in tasks if not task.added_later and task.status != Task.DROPPED]


def score_of(tasks):
    """Done divided by planned, as a whole percentage. None when nothing counts."""
    counted = counted_tasks(tasks)
    if not counted:
        return None
    done = len([task for task in counted if task.status == Task.DONE])
    return int(done * 100 / len(counted) + 0.5)


def sort_tasks(tasks):
    """Earliest day first. Inside a day, tasks with a time come first, in time order."""
    return sorted(
        tasks,
        key=lambda t: (t.planned_date, t.planned_time is None, t.planned_time or time.min, t.id),
    )


def task_payload(task):
    return {
        'id': task.id,
        'title': task.title,
        'plannedDate': task.planned_date.isoformat(),
        'plannedTime': task.planned_time.strftime('%H:%M') if task.planned_time else None,
        'status': task.status,
        'addedLater': task.added_later,
        'carryCount': task.carry_count,
        'isWin': task.is_win,
    }


def week_numbers(plan):
    """(tasks planned, tasks done, live score) for a plan. The score waits for confirmation."""
    tasks = list(plan.tasks.all()) if plan else []
    counted = counted_tasks(tasks)
    done = len([task for task in counted if task.status == Task.DONE])
    score = score_of(tasks) if plan and plan.confirmed_at else None
    return len(counted), done, score