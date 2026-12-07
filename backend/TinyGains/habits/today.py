from django.db import transaction
from django.db.models import Q
from rest_framework.exceptions import ValidationError

from .dates import user_today
from .models import DailyEntry, GrowthArea, Habit, HabitLog, Prompt, PromptAnswer
from .streaks import calculate_streak

# The name React uses  ->  the field on DailyEntry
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
    """Every day the person showed up. Later the weekly planner will add ticked tasks here."""
    dates = set(
        HabitLog.objects.filter(owner=user, status__in=[HabitLog.DONE, HabitLog.PARTLY])
        .values_list('log_date', flat=True)
    )

    has_content = (
        Q(rating__isnull=False)
        | ~Q(mood='')
        | ~Q(best_part='')
        | ~Q(worst_part='')
        | ~Q(learned='')
        | ~Q(failed_to_learn='')
        | ~Q(do_differently='')
    )
    dates |= set(
        DailyEntry.objects.filter(owner=user).filter(has_content).values_list('entry_date', flat=True)
    )
    dates |= set(
        PromptAnswer.objects.filter(owner=user)
        .exclude(answer_text='')
        .values_list('daily_entry__entry_date', flat=True)
    )
    return dates


def active_area(user):
    return (
        GrowthArea.objects.filter(owner=user, archived=False)
        .select_related('pack')
        .order_by('created_at', 'id')
        .first()
    )


def area_prompts(area):
    prompts = []
    if area.pack_id:
        prompts.extend(area.pack.prompts.all())
    prompts.extend(area.custom_prompts.filter(owner=area.owner))
    return prompts


def allowed_prompts(user):
    """Questions this person may answer: the built-in ones for their areas, and their own."""
    return Prompt.objects.filter(
        Q(pack__growth_areas__owner=user, pack__growth_areas__archived=False) | Q(owner=user)
    ).distinct()


def build_today(user, day):
    today = user_today(user)

    habits = Habit.objects.filter(owner=user, archived=False, growth_area__archived=False)
    logs = {log.habit_id: log for log in HabitLog.objects.filter(owner=user, log_date=day)}

    habit_items = []
    for habit in habits:
        log = logs.get(habit.id)
        habit_items.append({
            'id': habit.id,
            'growthAreaId': habit.growth_area_id,
            'name': habit.name,
            'tinyVersion': habit.two_minute_version,
            'cue': habit.cue,
            'reward': habit.reward,
            'status': log.status if log else None,
            'reason': (log.skip_reason or None) if log else None,
        })

    entry = DailyEntry.objects.filter(owner=user, entry_date=day).first()
    entry_payload = {
        camel: (getattr(entry, field) if entry else (None if camel == 'rating' else ''))
        for camel, field in ENTRY_FIELDS.items()
    }

    area = active_area(user)
    area_payload = None
    if area:
        answers = {}
        if entry:
            answers = dict(entry.answers.values_list('prompt_id', 'answer_text'))
        area_payload = {
            'id': area.id,
            'name': area.title,
            'identityStatement': area.identity_statement,
            'prompts': [
                {'id': prompt.id, 'text': prompt.question_text, 'answer': answers.get(prompt.id, '')}
                for prompt in area_prompts(area)
            ],
        }

    showed_up = showed_up_dates(user)
    before_today = len([d for d in showed_up if d < today])

    return {
        'date': day.isoformat(),
        'isToday': day == today,
        'dayNumber': before_today + 1,  # "Day 12" = today is your 12th day
        'streak': calculate_streak(showed_up, today),
        'tasks': [],  # filled in when the weekly planner is built (Section 6)
        'habits': habit_items,
        'entry': entry_payload,
        'area': area_payload,
        'progress': {
            'habitsDone': sum(1 for h in habit_items if h['status'] == HabitLog.DONE),
            'habitsTotal': len(habit_items),
            'tasksDone': 0,
            'tasksTotal': 0,
        },
        'week': {'tasksPlanned': 0, 'tasksDone': 0, 'scoreSoFar': None},
    }


def save_today(user, day, entry_data, answers):
    """Save the reflection. Saving twice for the same day updates the same check-in."""
    prompts = {prompt.id: prompt for prompt in allowed_prompts(user)}
    for item in answers:
        if item['promptId'] not in prompts:
            raise ValidationError({'detail': 'One of those questions could not be found.'})

    if not entry_data and not answers:
        return

    with transaction.atomic():
        entry, _ = DailyEntry.objects.get_or_create(owner=user, entry_date=day)

        for camel, value in entry_data.items():
            setattr(entry, ENTRY_FIELDS[camel], value)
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