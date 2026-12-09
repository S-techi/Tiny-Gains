"""
The workers of the habits app. They answer requests from the website.
Sections: 1) dates  2) the streak  3) the Today page  4) lists  5) habit ticks  6) the Today address
"""
from datetime import timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import DailyEntry, GrowthArea, Habit, HabitLog, Prompt, PromptAnswer, PromptPack

from planning.models import Task, WeeklyPlan
from planning.scoring import monday_of, sort_tasks, task_payload, week_numbers

from .serializers import (
    GrowthAreaSerializer,
    HabitLogSerializer,
    HabitSerializer,
    PromptPackSerializer,
    PromptSerializer,
    TodayInputSerializer,
    area_prompts,
)


# ---------- 1. Dates ----------

def user_today(user):
    """Today's date where the person lives, not where the server is."""
    name = getattr(getattr(user, 'profile', None), 'timezone', None) or settings.TIME_ZONE
    try:
        zone = ZoneInfo(name)
    except ZoneInfoNotFoundError:
        zone = ZoneInfo(settings.TIME_ZONE)
    return timezone.now().astimezone(zone).date()


def check_day(user, day):
    """People may fill in today, or up to 7 days back."""
    today = user_today(user)
    if day > today:
        raise ValidationError({'detail': 'That day has not happened yet.'})
    if (today - day).days > 7:
        raise ValidationError({'detail': 'You can fill in up to 7 days back.'})


def pick_day(user, value):
    """Turn what the website sent into a date. No date means today."""
    if not value:
        return user_today(user)
    if isinstance(value, str):
        try:
            day = parse_date(value)
        except ValueError:
            day = None
        if day is None:
            raise ValidationError({'detail': 'That date does not look right. Use year-month-day.'})
    else:
        day = value
    check_day(user, day)
    return day


# ---------- 2. The streak ("never miss twice") ----------

def calculate_streak(showed_up_dates, today):
    """Count the days in a row the person showed up.

    - One missed day does not break the streak.
    - Two missed days in a row reset it to 0.
    - If today is not done yet, the day is still going, so we count up to yesterday.
    """
    dates = {day for day in showed_up_dates if day <= today}
    if not dates:
        return 0

    count = 1 if today in dates else 0
    earliest = min(dates)
    day = today - timedelta(days=1)
    missed_in_a_row = 0

    while day >= earliest:
        if day in dates:
            count += 1
            missed_in_a_row = 0
        else:
            missed_in_a_row += 1
            if missed_in_a_row >= 2:
                break
        day -= timedelta(days=1)

    return count


# ---------- 3. The Today page ----------

# The name React uses  ->  the column in the database
ENTRY_FIELDS = {
    'rating': 'rating',
    'mood': 'mood',
    'bestPart': 'best_part',
    'worstPart': 'worst_part',
    'learned': 'learned',
    'failedToLearn': 'failed_to_learn',
    'doDifferently': 'do_differently',
}


def showed_up_dates(user):
    """Days the person showed up: a habit marked Done or Partly, a task marked done, or a reflection with something written."""
    dates = set(
        HabitLog.objects.filter(owner=user, status__in=['done', 'partly'])
        .values_list('log_date', flat=True)
    )

    something_written = (
        Q(rating__isnull=False) | ~Q(mood='') | ~Q(best_part='') | ~Q(worst_part='')
        | ~Q(learned='') | ~Q(failed_to_learn='') | ~Q(do_differently='')
    )
    dates |= set(
        DailyEntry.objects.filter(owner=user).filter(something_written)
        .values_list('entry_date', flat=True)
    )
    dates |= set(
        PromptAnswer.objects.filter(owner=user).exclude(answer_text='')
        .values_list('daily_entry__entry_date', flat=True)
    )
    # A finished task counts as showing up, on the day it was planned for
    dates |= set(
        Task.objects.filter(owner=user, status=Task.DONE)
        .values_list('planned_date', flat=True)
    )
    return dates


def build_today(user, day):
    """Collect everything the Today page needs into one answer."""
    today = user_today(user)

    # 1. The habits, each with its status for this day
    logs = {log.habit_id: log for log in HabitLog.objects.filter(owner=user, log_date=day)}
    habits = []
    for habit in Habit.objects.filter(owner=user, archived=False, growth_area__archived=False):
        log = logs.get(habit.id)
        habits.append({
            'id': habit.id,
            'growthAreaId': habit.growth_area_id,
            'name': habit.name,
            'tinyVersion': habit.two_minute_version,
            'cue': habit.cue,
            'reward': habit.reward,
            'status': log.status if log else None,
            'reason': (log.skip_reason or None) if log else None,
        })

    # 2. The reflection (blank if not written yet)
    entry = DailyEntry.objects.filter(owner=user, entry_date=day).first()
    entry_data = {}
    for name, field in ENTRY_FIELDS.items():
        if entry:
            entry_data[name] = getattr(entry, field)
        else:
            entry_data[name] = None if name == 'rating' else ''

    # 3. The questions for the person's first growth area
    area = GrowthArea.objects.filter(owner=user, archived=False).order_by('created_at', 'id').first()
    area_data = None
    if area:
        answers = {}
        if entry:
            answers = dict(entry.answers.values_list('prompt_id', 'answer_text'))
        area_data = {
            'id': area.id,
            'name': area.title,
            'identityStatement': area.identity_statement,
            'prompts': [
                {'id': p.id, 'text': p.question_text, 'answer': answers.get(p.id, '')}
                for p in area_prompts(area)
            ],
        }

    # 4. The streak, and which day of the journey this is
    days_shown_up = showed_up_dates(user)
    days_before_today = len([d for d in days_shown_up if d < today])

    # 5. The tasks planned for this day, and the numbers for its week
    day_tasks = sort_tasks(list(
        Task.objects.filter(owner=user, planned_date=day).exclude(status=Task.DROPPED)
    ))
    plan = WeeklyPlan.objects.filter(owner=user, week_start=monday_of(day)).first()
    week_planned, week_done, week_score = week_numbers(plan)

    return {
        'date': day.isoformat(),
        'isToday': day == today,
        'dayNumber': days_before_today + 1,  # "Day 12" means today is your 12th day
        'streak': calculate_streak(days_shown_up, today),
        'tasks': [task_payload(task) for task in day_tasks],
        'habits': habits,
        'entry': entry_data,
        'area': area_data,
        'progress': {
            'habitsDone': len([h for h in habits if h['status'] == 'done']),
            'habitsTotal': len(habits),
            'tasksDone': len([task for task in day_tasks if task.status == Task.DONE]),
            'tasksTotal': len(day_tasks),
        },
        'week': {'tasksPlanned': week_planned, 'tasksDone': week_done, 'scoreSoFar': week_score},
    }


def save_today(user, day, entry_data, answers):
    """Save the reflection. Saving twice for the same day updates the same one."""
    # Only questions this person may answer: the built-in ones for their areas, and their own
    allowed = Prompt.objects.filter(
        Q(pack__growth_areas__owner=user, pack__growth_areas__archived=False) | Q(owner=user)
    ).distinct()
    prompts = {prompt.id: prompt for prompt in allowed}

    for item in answers:
        if item['promptId'] not in prompts:
            raise ValidationError({'detail': 'One of those questions could not be found.'})

    if not entry_data and not answers:
        return

    with transaction.atomic():
        entry, _ = DailyEntry.objects.get_or_create(owner=user, entry_date=day)

        for name, value in entry_data.items():
            setattr(entry, ENTRY_FIELDS[name], value)
        entry.save()

        for item in answers:
            prompt = prompts[item['promptId']]
            PromptAnswer.objects.update_or_create(
                daily_entry=entry,
                prompt=prompt,
                defaults={
                    'owner': user,
                    'question_text': prompt.question_text,
                    'answer_text': item['answer'],
                },
            )


# ---------- 4. Lists: growth areas, habits, questions ----------

class OwnedViewSet(viewsets.ModelViewSet):
    """Everyone only ever sees and changes their own things."""

    def get_queryset(self):
        return super().get_queryset().filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class ArchivableViewSet(OwnedViewSet):
    """'Deleting' hides the item but keeps its history."""

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == 'list' and self.request.query_params.get('includeArchived') != 'true':
            queryset = queryset.filter(archived=False)
        return queryset

    def perform_destroy(self, instance):
        instance.archived = True
        instance.save(update_fields=['archived'])


class GrowthAreaViewSet(ArchivableViewSet):
    queryset = GrowthArea.objects.all()
    serializer_class = GrowthAreaSerializer

    def perform_destroy(self, instance):
        super().perform_destroy(instance)
        instance.habits.update(archived=True)  # its habits are hidden too


class HabitViewSet(ArchivableViewSet):
    queryset = Habit.objects.all()
    serializer_class = HabitSerializer


class PromptViewSet(OwnedViewSet):
    """The person's own custom questions."""
    queryset = Prompt.objects.all()
    serializer_class = PromptSerializer


class PromptPackViewSet(viewsets.ReadOnlyModelViewSet):
    """The eight built-in growth areas and their questions. Same for everyone."""
    queryset = PromptPack.objects.all()
    serializer_class = PromptPackSerializer
    lookup_field = 'key'


# ---------- 5. Ticking a habit ----------

class HabitLogView(APIView):
    def get(self, request):
        logs = HabitLog.objects.filter(owner=request.user)
        for param, lookup in (('from', 'log_date__gte'), ('to', 'log_date__lte')):
            text = request.query_params.get(param)
            try:
                day = parse_date(text) if text else None
            except ValueError:
                day = None
            if day:
                logs = logs.filter(**{lookup: day})
        return Response(HabitLogSerializer(logs, many=True, context={'request': request}).data)

    def put(self, request):
        """Set a habit to done, partly or skipped for one day. Sending it again updates it."""
        serializer = HabitLogSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        check_day(request.user, data['log_date'])

        # A reason only makes sense when the habit was skipped
        reason = (data.get('skip_reason') or '') if data['status'] == 'skipped' else ''

        log, _ = HabitLog.objects.update_or_create(
            owner=request.user,
            habit=data['habit'],
            log_date=data['log_date'],
            defaults={'status': data['status'], 'skip_reason': reason},
        )
        return Response(HabitLogSerializer(log, context={'request': request}).data)


# ---------- 6. The Today address ----------

class TodayView(APIView):
    def get(self, request):
        day = pick_day(request.user, request.query_params.get('date'))
        return Response(build_today(request.user, day))

    def put(self, request):
        serializer = TodayInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        day = pick_day(request.user, data.get('date') or request.query_params.get('date'))
        save_today(request.user, day, dict(data.get('entry', {})), list(data.get('answers', [])))
        return Response(build_today(request.user, day))