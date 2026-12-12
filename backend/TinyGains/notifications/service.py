"""Finds the reminders that are due and sends them by the channels each person chose."""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from habits.views import showed_up_dates
from planning.models import WeeklyPlan

from . import messages, push, schedule
from .models import ReminderPreference

logger = logging.getLogger(__name__)


def send_email(user, message):
    try:
        send_mail(
            subject=message['title'],
            message=messages.email_text(message),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
        return True
    except Exception as error:
        logger.warning('Email reminder to user %s failed: %s', user.pk, error)
        return False


def send_push_to_devices(user, message):
    """Returns how many devices received it. Devices the browser has dropped are removed."""
    delivered = 0
    for subscription in list(user.push_subscriptions.all()):
        result = push.send(subscription, message)
        if result == push.SENT:
            delivered += 1
        elif result == push.GONE:
            subscription.delete()
    return delivered


def deliver(preference, message, channels=None):
    """Send `message` by the chosen channels. Returns {'email': bool, 'push': int}."""
    user = preference.owner
    wanted = channels or {
        'email': preference.email_enabled,
        'push': preference.push_enabled,
    }
    result = {'email': False, 'push': 0}
    if wanted.get('email'):
        result['email'] = send_email(user, message)
    if wanted.get('push'):
        result['push'] = send_push_to_devices(user, message)
    return result


def _did_anything_work(result):
    return result['email'] or result['push'] > 0


def run(now=None, dry_run=False):
    """Look at everyone once. Returns counts, handy for the command and for tests."""
    now = now or timezone.now()
    counts = {'checked': 0, 'daily_sent': 0, 'sunday_sent': 0, 'skipped': 0}

    preferences = (
        ReminderPreference.objects
        .filter(owner__is_active=True)
        .exclude(email_enabled=False, push_enabled=False)
        .select_related('owner', 'owner__profile')
    )

    for preference in preferences:
        counts['checked'] += 1
        user = preference.owner
        profile = getattr(user, 'profile', None)
        local = schedule.local_now(now, getattr(profile, 'timezone', None), settings.TIME_ZONE)
        today = local.date()

        # Evening check-in
        if preference.daily_enabled and schedule.is_due(local, preference.daily_time, preference.last_daily_sent_on):
            if today in showed_up_dates(user):
                counts['skipped'] += 1  # already checked in today: no nudge needed
                if not dry_run:
                    preference.last_daily_sent_on = today
                    preference.save(update_fields=['last_daily_sent_on'])
            elif dry_run:
                counts['daily_sent'] += 1
            else:
                result = deliver(preference, messages.build('daily', user.name))
                if _did_anything_work(result):
                    preference.last_daily_sent_on = today
                    preference.save(update_fields=['last_daily_sent_on'])
                    counts['daily_sent'] += 1

        # Sunday planning
        if (
            preference.sunday_enabled
            and schedule.is_sunday(local)
            and schedule.is_due(local, preference.sunday_time, preference.last_sunday_sent_on)
        ):
            already_planned = WeeklyPlan.objects.filter(
                owner=user, week_start=schedule.next_monday(today), confirmed_at__isnull=False,
            ).exists()
            if already_planned:
                counts['skipped'] += 1
                if not dry_run:
                    preference.last_sunday_sent_on = today
                    preference.save(update_fields=['last_sunday_sent_on'])
            elif dry_run:
                counts['sunday_sent'] += 1
            else:
                result = deliver(preference, messages.build('sunday', user.name))
                if _did_anything_work(result):
                    preference.last_sunday_sent_on = today
                    preference.save(update_fields=['last_sunday_sent_on'])
                    counts['sunday_sent'] += 1

    return counts