"""
Everything the Progress page needs, worked out from the raw records.

Nothing here is stored. Streaks, the garden, weekly scores and the trend are always
calculated fresh from the habit logs, tasks and reflections, so they can never get out
of step with what the person really did.

Sections: 1) streaks  2) the garden  3) weekly scores  4) the trend  5) what needs to change
          6) milestones  7) putting it all together
"""
from collections import Counter, defaultdict
from datetime import date, timedelta

from django.utils import timezone

from habits.models import DailyEntry, Habit, HabitLog
from habits.views import calculate_streak, showed_up_dates, user_today
from planning.models import Task, WeeklyPlan
from planning.scoring import counted_tasks, monday_of, score_of, week_numbers

GARDEN_WEEKS = 17          # how many weeks the calendar garden shows
CHART_WEEKS = 8            # how many weeks the score chart shows
MILESTONES = [7, 21, 66, 100]
DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']


def rounded(number):
    """Round half up, so 52.5 becomes 53 (Python's own round() would give 52)."""
    return int(number + 0.5)


# ---------- 1. Streaks ----------

def longest_streak(days_shown_up, today):
    """The longest run of days showed up, using the same never-miss-twice rule.

    Two days that are at most 2 apart (one missed day between them) belong to the same run.
    """
    days = sorted(day for day in days_shown_up if day <= today)
    if not days:
        return 0

    best = run = 1
    for before, after in zip(days, days[1:]):
        if (after - before).days <= 2:
            run += 1
        else:
            run = 1
        best = max(best, run)
    return best


# ---------- 2. The calendar garden ----------

def garden_level(points, total, showed_up):
    """How dark a day looks, from 0 (nothing) to 4 (everything done).

    points: habits done (a Partly counts as half) plus tasks done.
    total:  habits tracked plus tasks planned that day.
    """
    if total > 0 and points > 0:
        share = min(points / total, 1)
        if share >= 1:
            return 4
        if share > 0.5:
            return 3
        if share > 0.25:
            return 2
        return 1
    # Nothing was ticked off, but writing a reflection still counts as showing up
    return 1 if showed_up else 0


def day_percent(points, total):
    """How much of what was planned got done, as a whole percentage. None if nothing was planned."""
    if total == 0:
        return None
    return rounded(min(points / total, 1) * 100)


def build_garden(user, today, showed_up):
    """One entry for every day of the last 17 weeks, Monday first, ending on this week's Sunday.

    Each day has a level (for the garden's colour) and a percentage (for the daily graph).
    """
    start = monday_of(today) - timedelta(weeks=GARDEN_WEEKS - 1)
    end = monday_of(today) + timedelta(days=6)

    habits = list(Habit.objects.filter(owner=user, archived=False, growth_area__archived=False))
    started = {habit.id: timezone.localtime(habit.created_at).date() for habit in habits}

    logs_by_day = defaultdict(list)
    for log in HabitLog.objects.filter(owner=user, habit__in=habits, log_date__range=(start, end)):
        logs_by_day[log.log_date].append(log)

    tasks_by_day = defaultdict(list)
    tasks = Task.objects.filter(owner=user, planned_date__range=(start, end)).exclude(status=Task.DROPPED)
    for task in tasks:
        tasks_by_day[task.planned_date].append(task)

    days = []
    day = start
    while day <= end:
        if day > today:
            days.append({
                'date': day.isoformat(), 'level': 0, 'percent': None, 'future': True,
                'habitsDone': 0, 'habitsTotal': 0, 'tasksDone': 0, 'tasksTotal': 0,
            })
        else:
            logs = logs_by_day.get(day, [])
            day_tasks = tasks_by_day.get(day, [])
            # The habits that existed on this day, plus any that were logged for it
            habit_ids = {h.id for h in habits if started[h.id] <= day} | {log.habit_id for log in logs}

            habits_done = len([log for log in logs if log.status == 'done'])
            habits_partly = len([log for log in logs if log.status == 'partly'])
            tasks_done = len([task for task in day_tasks if task.status == Task.DONE])

            points = habits_done + habits_partly * 0.5 + tasks_done
            total = len(habit_ids) + len(day_tasks)
            days.append({
                'date': day.isoformat(),
                'level': garden_level(points, total, day in showed_up),
                'percent': day_percent(points, total),
                'future': False,
                'habitsDone': habits_done,
                'habitsTotal': len(habit_ids),
                'tasksDone': tasks_done,
                'tasksTotal': len(day_tasks),
            })
        day += timedelta(days=1)
    return days


def week_figures(garden, today, plan):
    """The numbers for 'this week so far', with last week at the same point for comparison."""
    this_start = (GARDEN_WEEKS - 1) * 7
    so_far = today.weekday() + 1

    this_days = garden[this_start:this_start + so_far]
    last_days = garden[this_start - 7:this_start - 7 + so_far]

    planned, done, score = week_numbers(plan)
    return {
        'habitsDone': sum(d['habitsDone'] for d in this_days),
        'habitsPossible': sum(d['habitsTotal'] for d in this_days),
        'tasksFinished': sum(d['tasksDone'] for d in this_days),
        'tasksPlanned': planned,
        'tasksDone': done,
        'scoreSoFar': score,
        'lastSoFar': {
            'habitsDone': sum(d['habitsDone'] for d in last_days),
            'tasksFinished': sum(d['tasksDone'] for d in last_days),
        },
    }


# ---------- 3. Weekly scores ----------

def weekly_scores(user, today):
    """The score of each confirmed week, oldest first, for the last 8 weeks that have one."""
    plans = (
        WeeklyPlan.objects.filter(owner=user, confirmed_at__isnull=False, week_start__lte=monday_of(today))
        .prefetch_related('tasks')
        .order_by('-week_start')[:CHART_WEEKS]
    )

    entries = []
    for plan in plans:
        tasks = list(plan.tasks.all())
        score = score_of(tasks)
        if score is None:
            continue
        counted = counted_tasks(tasks)
        week_end = plan.week_start + timedelta(days=6)
        entries.append({
            'weekStart': plan.week_start.isoformat(),
            'weekEnd': week_end.isoformat(),
            'score': score,
            'tasksPlanned': len(counted),
            'tasksDone': len([task for task in counted if task.status == Task.DONE]),
            'ended': week_end < today,
            'inProgress': plan.week_start <= today <= week_end,
        })
    entries.reverse()
    return entries


# ---------- 4. The trend ----------

def trend_of(entries):
    """Rising, steady or falling, from the last four finished weeks. None if there is too little data."""
    scores = [entry['score'] for entry in entries if entry['ended']][-4:]
    if len(scores) < 3:
        return None

    first = scores[:2] if len(scores) == 4 else scores[:1]
    last = scores[-2:]
    first_average = sum(first) / len(first)
    last_average = sum(last) / len(last)
    difference = last_average - first_average

    if difference >= 5:
        verdict = 'rising'
    elif difference <= -5:
        verdict = 'falling'
    else:
        verdict = 'steady'

    return {
        'verdict': verdict,
        'from': rounded(first_average),
        'to': rounded(last_average),
        'weeks': len(scores),
    }


# ---------- 5. What needs to change (only used when the trend is falling) ----------

def needs_change(user, today, entries):
    """Gentle, data-based reasons a week may have gone worse. The page words them kindly."""
    recent = [entry for entry in entries if entry['ended']][-4:]
    if not recent:
        return []

    window_start = date.fromisoformat(recent[0]['weekStart'])
    tasks = list(
        Task.objects.filter(owner=user, planned_date__range=(window_start, today)).exclude(status=Task.DROPPED)
    )
    items = []

    # 1. Too many tasks planned
    per_week = sum(entry['tasksPlanned'] for entry in recent) / len(recent)
    if per_week >= 14:
        items.append({'key': 'tooMany', 'perWeek': rounded(per_week), 'suggest': rounded(per_week * 0.75)})

    # 2. One weekday where most tasks were left unfinished
    misses = Counter(
        task.planned_date.weekday()
        for task in counted_tasks(tasks)
        if task.status != Task.DONE and task.planned_date < today
    )
    if misses:
        weekday, count = misses.most_common(1)[0]
        if count >= 3:
            items.append({'key': 'hardDay', 'day': DAY_NAMES[weekday], 'misses': count})

    # 3. The same tasks carried over again and again
    carried = len([task for task in tasks if task.carry_count >= 2])
    if carried:
        items.append({'key': 'carried', 'count': carried})

    # 4. Days that have felt heavy lately
    ratings = list(
        DailyEntry.objects.filter(owner=user, entry_date__gte=today - timedelta(days=13), rating__isnull=False)
        .values_list('rating', flat=True)
    )
    if len(ratings) >= 3 and sum(ratings) / len(ratings) < 3:
        items.append({'key': 'ratings', 'average': round(sum(ratings) / len(ratings), 1)})

    return items


# ---------- 6. Milestones ----------

def milestones_for(days_shown_up):
    reached = [number for number in MILESTONES if days_shown_up >= number]
    upcoming = [number for number in MILESTONES if number > days_shown_up]
    return {
        'days': days_shown_up,
        'all': MILESTONES,
        'reached': reached,
        'next': upcoming[0] if upcoming else None,
    }


# ---------- 7. Putting it all together ----------

def build_progress(user):
    today = user_today(user)
    showed_up = {day for day in showed_up_dates(user) if day <= today}

    garden = build_garden(user, today, showed_up)
    plan = WeeklyPlan.objects.filter(owner=user, week_start=monday_of(today)).first()
    entries = weekly_scores(user, today)
    trend = trend_of(entries)

    return {
        'today': today.isoformat(),
        'daysShownUp': len(showed_up),
        'streak': {
            'current': calculate_streak(showed_up, today),
            'longest': longest_streak(showed_up, today),
        },
        'week': week_figures(garden, today, plan),
        'weeklyScores': entries,
        'trend': trend,
        'needsChange': needs_change(user, today, entries) if trend and trend['verdict'] == 'falling' else [],
        'garden': {'weeks': GARDEN_WEEKS, 'days': garden},
        'milestones': milestones_for(len(showed_up)),
    }