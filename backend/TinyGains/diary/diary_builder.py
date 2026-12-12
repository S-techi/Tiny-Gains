"""
Builds the monthly diary from what the person really did each day.

Nothing is duplicated or stored separately except the three optional month-review answers.
Tasks, habits, reflections and milestones are gathered fresh for the logged-in user only.
"""
import calendar
from collections import Counter, defaultdict
from datetime import date, timedelta

from django.db.models import Q
from rest_framework.exceptions import ValidationError

from habits.models import DailyEntry, GrowthArea, HabitLog, PromptAnswer
from habits.views import showed_up_dates, user_today
from planning.models import Task, WeeklyPlan
from planning.scoring import counted_tasks, monday_of, score_of

from .models import MonthReview
from .progress import MILESTONES, longest_streak, rounded, trend_of


# ---------- 1. Month helpers ----------

def parse_month(text):
    """Turn '2026-12' into (2026, 12), or raise a clear validation error."""
    parts = str(text or '').split('-')
    if len(parts) != 2 or len(parts[0]) != 4 or len(parts[1]) != 2:
        raise ValidationError({'detail': 'That month does not look right. Use year-month, like 2026-12.'})
    try:
        year = int(parts[0])
        month = int(parts[1])
        date(year, month, 1)
    except ValueError:
        raise ValidationError({'detail': 'That month does not look right. Use year-month, like 2026-12.'})
    return year, month


def month_bounds(year, month):
    """First and last calendar day of a month."""
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def month_key(year, month):
    return f'{year:04d}-{month:02d}'


def month_label(year, month):
    return date(year, month, 1).strftime('%B %Y')


def prev_month_of(year, month):
    if month == 1:
        return year - 1, 12
    return year, month - 1


def iter_months_desc(start_date, end_date):
    """All (year, month) pairs from end_date back to start_date, newest first."""
    year, month = end_date.year, end_date.month
    start_ym = (start_date.year, start_date.month)
    result = []
    while (year, month) >= start_ym:
        result.append((year, month))
        year, month = prev_month_of(year, month)
    return result


# ---------- 2. Small data helpers ----------

def task_score_for(tasks):
    """Completion percentage across counted tasks in a list, or None."""
    counted = counted_tasks(tasks)
    if not counted:
        return None
    done = len([task for task in counted if task.status == Task.DONE])
    return rounded(done * 100 / len(counted))


def entry_has_text(entry):
    if not entry:
        return False
    return any([
        entry.rating is not None,
        bool(entry.mood),
        bool(entry.best_part.strip()),
        bool(entry.worst_part.strip()),
        bool(entry.learned.strip()),
        bool(entry.failed_to_learn.strip()),
        bool(entry.do_differently.strip()),
    ])


def resolve_area_map(user):
    """Map pack_id -> the user's GrowthArea title so answers show under their own area name."""
    pack_titles = {}
    for area in GrowthArea.objects.filter(owner=user).order_by('archived', 'created_at', 'id'):
        if area.pack_id and area.pack_id not in pack_titles:
            pack_titles[area.pack_id] = area.title
    return pack_titles


def area_name_for(answer, pack_titles):
    prompt = answer.prompt
    if prompt:
        if prompt.growth_area_id and prompt.growth_area:
            return prompt.growth_area.title
        if prompt.pack_id:
            return pack_titles.get(prompt.pack_id) or (prompt.pack.title if prompt.pack else 'Growth area')
    return 'Growth area'


def milestones_in_month(showed_up, start, end):
    """Which milestones (7, 21, 66, 100) were reached during this month."""
    ordered = sorted(showed_up)
    reached = []
    for target in MILESTONES:
        if len(ordered) >= target:
            reached_on = ordered[target - 1]
            if start <= reached_on <= end:
                reached.append({'days': target, 'date': reached_on.isoformat()})
    return reached


def weekly_scores_for_month(user, start, end, today):
    """Confirmed weekly plans whose days overlap this month, oldest first."""
    first_monday = monday_of(start)
    plans = (
        WeeklyPlan.objects.filter(
            owner=user,
            confirmed_at__isnull=False,
            week_start__gte=first_monday,
            week_start__lte=min(end, monday_of(today)),
        )
        .prefetch_related('tasks')
        .order_by('week_start')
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
            'tasksDone': len([t for t in counted if t.status == Task.DONE]),
            'ended': week_end < today,
            'inProgress': plan.week_start <= today <= week_end,
        })
    return entries


def trend_up_to(user, end, today):
    """Trend from the last four finished weeks up to this month's end."""
    cutoff = min(end, today)
    plans = (
        WeeklyPlan.objects.filter(owner=user, confirmed_at__isnull=False, week_start__lte=cutoff)
        .prefetch_related('tasks')
        .order_by('-week_start')[:8]
    )
    finished = []
    for plan in plans:
        week_end = plan.week_start + timedelta(days=6)
        if week_end >= today:
            continue
        if week_end > end + timedelta(days=6):
            continue
        score = score_of(list(plan.tasks.all()))
        if score is not None:
            finished.append({'score': score, 'ended': True})
        if len(finished) >= 4:
            break
    finished.reverse()
    return trend_of(finished)


def skipped_lesson(name, count, top_reason, tiny_version):
    day_word = 'day' if count == 1 else 'days'
    if top_reason and tiny_version:
        return (
            f'You skipped {name} on {count} {day_word}, mostly because of {top_reason.lower()}. '
            f'Next month, try the two-minute version ("{tiny_version}") on days like that.'
        )
    if top_reason:
        return (
            f'You skipped {name} on {count} {day_word}, mostly because of {top_reason.lower()}. '
            'Next month, try making the cue easier to notice.'
        )
    if tiny_version:
        return (
            f'You skipped {name} on {count} {day_word}. '
            f'Next month, lean on the two-minute version ("{tiny_version}") when energy is low.'
        )
    return f'You skipped {name} on {count} {day_word}. Next month, consider adjusting when it happens.'


# ---------- 3. Month list and search ----------

def matching_months(user, query):
    """Months that contain the search text anywhere in reflections, answers, tasks, habits or reviews."""
    term = query.strip()
    if not term:
        return None

    hits = set()
    entries = DailyEntry.objects.filter(owner=user).filter(
        Q(mood__icontains=term)
        | Q(best_part__icontains=term)
        | Q(worst_part__icontains=term)
        | Q(learned__icontains=term)
        | Q(failed_to_learn__icontains=term)
        | Q(do_differently__icontains=term)
    ).values_list('entry_date', flat=True)
    for d in entries:
        hits.add(month_key(d.year, d.month))

    answers = PromptAnswer.objects.filter(owner=user).filter(
        Q(question_text__icontains=term) | Q(answer_text__icontains=term)
    ).select_related('daily_entry')
    for ans in answers:
        d = ans.daily_entry.entry_date
        hits.add(month_key(d.year, d.month))

    for d in Task.objects.filter(owner=user, title__icontains=term).values_list('planned_date', flat=True):
        hits.add(month_key(d.year, d.month))

    logs = HabitLog.objects.filter(owner=user).filter(
        Q(habit__name__icontains=term) | Q(skip_reason__icontains=term)
    ).values_list('log_date', flat=True)
    for d in logs:
        hits.add(month_key(d.year, d.month))

    reviews = MonthReview.objects.filter(owner=user).filter(
        Q(proudest_moment__icontains=term)
        | Q(biggest_lesson__icontains=term)
        | Q(next_focus__icontains=term)
    ).values_list('month', flat=True)
    hits.update(reviews)
    return hits


def list_months(user, query=''):
    """All months from the user's earliest record up to today's month, newest first."""
    today = user_today(user)
    showed_up = {d for d in showed_up_dates(user) if d <= today}

    candidates = [today]
    for model, field in (
        (HabitLog, 'log_date'),
        (DailyEntry, 'entry_date'),
        (Task, 'planned_date'),
    ):
        earliest = model.objects.filter(owner=user).order_by(field).values_list(field, flat=True).first()
        if earliest and earliest <= today:
            candidates.append(earliest)

    earliest_review = MonthReview.objects.filter(owner=user).order_by('month').values_list('month', flat=True).first()
    if earliest_review:
        ry, rm = parse_month(earliest_review)
        rdate = date(ry, rm, 1)
        if rdate <= today:
            candidates.append(rdate)

    first_date = min(candidates)
    matched = matching_months(user, query)

    tasks_by_month = defaultdict(list)
    for task in Task.objects.filter(owner=user, planned_date__lte=today):
        tasks_by_month[(task.planned_date.year, task.planned_date.month)].append(task)

    months = []
    for year, month in iter_months_desc(first_date, today):
        key = month_key(year, month)
        if matched is not None and key not in matched:
            continue
        start, end = month_bounds(year, month)
        check_ins = len([d for d in showed_up if start <= d <= end])
        score = task_score_for(tasks_by_month.get((year, month), []))
        months.append({
            'month': key,
            'label': month_label(year, month),
            'checkIns': check_ins,
            'score': score,
            'inProgress': year == today.year and month == today.month,
        })

    return {
        'latestMonth': month_key(today.year, today.month),
        'query': query.strip(),
        'months': months,
    }


# ---------- 4. Full diary for one month ----------

def build_diary(user, year, month):
    """Everything the Diary page renders for one month (yyyy-mm)."""
    today = user_today(user)
    start, end = month_bounds(year, month)
    visible_end = min(end, today)
    key = month_key(year, month)
    in_progress = year == today.year and month == today.month

    showed_up = {d for d in showed_up_dates(user) if d <= today}
    month_showed = {d for d in showed_up if start <= d <= visible_end}

    entries_by_day = {
        e.entry_date: e
        for e in DailyEntry.objects.filter(owner=user, entry_date__range=(start, visible_end))
        .prefetch_related('answers__prompt__growth_area', 'answers__prompt__pack')
    }

    logs_by_day = defaultdict(list)
    month_logs = list(
        HabitLog.objects.filter(owner=user, log_date__range=(start, visible_end))
        .select_related('habit')
        .order_by('log_date', 'habit__created_at', 'id')
    )
    for log in month_logs:
        logs_by_day[log.log_date].append(log)

    tasks_by_day = defaultdict(list)
    month_tasks = list(
        Task.objects.filter(owner=user, planned_date__range=(start, visible_end))
        .order_by('planned_date', 'planned_time', 'id')
    )
    for task in month_tasks:
        tasks_by_day[task.planned_date].append(task)

    pack_titles = resolve_area_map(user)

    # 1. Day-by-day entries (chronological, only days with something recorded)
    days = []
    learned_list = []
    confused_list = []

    cursor = start
    while cursor <= visible_end:
        entry = entries_by_day.get(cursor)
        day_logs = logs_by_day.get(cursor, [])
        day_tasks = tasks_by_day.get(cursor, [])

        area_answers = []
        if entry:
            for ans in entry.answers.all():
                if ans.answer_text.strip():
                    area_answers.append({
                        'areaName': area_name_for(ans, pack_titles),
                        'question': ans.question_text or (ans.prompt.question_text if ans.prompt else ''),
                        'answer': ans.answer_text,
                    })

        has_anything = entry_has_text(entry) or bool(area_answers) or bool(day_logs) or bool(day_tasks)
        if has_anything:
            done_tasks = []
            missed_tasks = []
            dropped_tasks = []
            for task in day_tasks:
                item = {
                    'id': task.id,
                    'title': task.title,
                    'plannedTime': task.planned_time.strftime('%H:%M') if task.planned_time else None,
                    'addedLater': task.added_later,
                    'carryCount': task.carry_count,
                    'isWin': task.is_win,
                    'status': task.status,
                }
                if task.status == Task.DONE:
                    done_tasks.append(item)
                elif task.status == Task.DROPPED:
                    dropped_tasks.append(item)
                else:
                    missed_tasks.append(item)

            entry_payload = {
                'rating': entry.rating if entry else None,
                'mood': entry.mood if entry else '',
                'bestPart': entry.best_part if entry else '',
                'worstPart': entry.worst_part if entry else '',
                'learned': entry.learned if entry else '',
                'failedToLearn': entry.failed_to_learn if entry else '',
                'doDifferently': entry.do_differently if entry else '',
            }

            if entry and entry.learned.strip():
                learned_list.append({
                    'date': cursor.isoformat(),
                    'label': f'{cursor.strftime("%a")} {cursor.day} {cursor.strftime("%b")}',
                    'text': entry.learned.strip(),
                })
            if entry and entry.failed_to_learn.strip():
                confused_list.append({
                    'date': cursor.isoformat(),
                    'text': entry.failed_to_learn.strip(),
                })

            days.append({
                'date': cursor.isoformat(),
                'weekday': cursor.strftime('%A'),
                'dateLabel': f'{cursor.day} {cursor.strftime("%B")}',
                'entry': entry_payload,
                'tasks': {
                    'done': done_tasks,
                    'missed': missed_tasks,
                    'dropped': dropped_tasks,
                },
                'habits': [
                    {
                        'id': log.habit_id,
                        'name': log.habit.name,
                        'tinyVersion': log.habit.two_minute_version,
                        'status': log.status,
                        'reason': log.skip_reason or None,
                    }
                    for log in day_logs
                ],
                'areaAnswers': area_answers,
            })

        cursor += timedelta(days=1)

    # 2. Glance numbers & weekly chart
    habits_done = len([log for log in month_logs if log.status == HabitLog.DONE])
    habits_partly = len([log for log in month_logs if log.status == HabitLog.PARTLY])
    habits_skipped = len([log for log in month_logs if log.status == HabitLog.SKIPPED])

    counted = counted_tasks(month_tasks)
    tasks_done = len([task for task in counted if task.status == Task.DONE])
    month_weekly_scores = weekly_scores_for_month(user, start, end, today)

    # 3. Wins
    win_tasks = [
        {
            'id': task.id,
            'date': task.planned_date.isoformat(),
            'title': task.title,
            'status': task.status,
        }
        for task in month_tasks
        if task.is_win
    ]
    extra_done = [
        {
            'id': task.id,
            'date': task.planned_date.isoformat(),
            'title': task.title,
        }
        for task in month_tasks
        if task.added_later and task.status == Task.DONE
    ]
    high_weeks = [w for w in month_weekly_scores if w['ended'] and w['score'] >= 80]

    # 4. Misses and lessons
    dropped_list = [
        {'id': task.id, 'date': task.planned_date.isoformat(), 'title': task.title}
        for task in month_tasks
        if task.status == Task.DROPPED
    ]
    carried_list = [
        {
            'id': task.id,
            'date': task.planned_date.isoformat(),
            'title': task.title,
            'carryCount': task.carry_count,
        }
        for task in month_tasks
        if task.carry_count >= 2
    ]

    skip_groups = defaultdict(list)
    for log in month_logs:
        if log.status == HabitLog.SKIPPED:
            skip_groups[log.habit].append(log.skip_reason)

    skipped_habits = []
    for habit, reasons in sorted(skip_groups.items(), key=lambda pair: len(pair[1]), reverse=True):
        clean_reasons = [r for r in reasons if r]
        top_reason = Counter(clean_reasons).most_common(1)[0][0] if clean_reasons else ''
        skipped_habits.append({
            'habitId': habit.id,
            'name': habit.name,
            'count': len(reasons),
            'topReason': top_reason or None,
            'tinyVersion': habit.two_minute_version or '',
            'lesson': skipped_lesson(habit.name, len(reasons), top_reason, habit.two_minute_version),
        })

    # 5. Look-back sentence compared with previous month
    py, pm = prev_month_of(year, month)
    p_start, p_end = month_bounds(py, pm)
    prev_checkins = len([d for d in showed_up if p_start <= d <= p_end])
    prev_habits_done = HabitLog.objects.filter(
        owner=user, log_date__range=(p_start, p_end), status=HabitLog.DONE
    ).count()
    look_back = None
    if prev_checkins > 0 or prev_habits_done > 0:
        prev_name = month_label(py, pm)
        look_back = (
            f'In {prev_name}, you checked in on {prev_checkins} '
            f'{"day" if prev_checkins == 1 else "days"} and completed {prev_habits_done} '
            f'{"habit" if prev_habits_done == 1 else "habits"}. '
            f'In {month_label(year, month)}, that became {len(month_showed)} '
            f'{"day" if len(month_showed) == 1 else "days"} and {habits_done} '
            f'{"habit" if habits_done == 1 else "habits"}.'
        )

    # 6. Month review questions
    review = MonthReview.objects.filter(owner=user, month=key).first()
    review_data = {
        'proudestMoment': review.proudest_moment if review else '',
        'biggestLesson': review.biggest_lesson if review else '',
        'nextFocus': review.next_focus if review else '',
    }

    is_empty = not days and not any(review_data.values())

    return {
        'month': key,
        'label': month_label(year, month),
        'inProgress': in_progress,
        'isEmpty': is_empty,
        'glance': {
            'checkIns': len(month_showed),
            'longestStreak': longest_streak(month_showed, visible_end),
            'habitsDone': habits_done,
            'habitsPartly': habits_partly,
            'habitsSkipped': habits_skipped,
            'tasksDone': tasks_done,
            'tasksPlanned': len(counted),
            'score': task_score_for(month_tasks),
            'weeklyScores': month_weekly_scores,
            'trend': trend_up_to(user, end, today),
        },
        'days': days,
        'wins': {
            'milestones': milestones_in_month(showed_up, start, visible_end),
            'highWeeks': high_weeks,
            'winTasks': win_tasks,
            'extraDone': extra_done,
        },
        'missesAndLessons': {
            'droppedTasks': dropped_list,
            'carriedTasks': carried_list,
            'skippedHabits': skipped_habits,
            'confusedTopics': confused_list,
        },
        'learned': learned_list,
        'lookBack': look_back,
        'review': review_data,
    }