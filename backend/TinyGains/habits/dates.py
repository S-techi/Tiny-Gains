from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.utils import timezone


def user_timezone(user):
    try:
        name = user.profile.timezone
    except ObjectDoesNotExist:
        name = settings.TIME_ZONE
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        return ZoneInfo(settings.TIME_ZONE)


def user_today(user):
    """Today's date where the user lives (not where the server is)."""
    return timezone.now().astimezone(user_timezone(user)).date()