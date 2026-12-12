"""When is a reminder due? Plain Python, no Django, so it can be tested on its own."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# A reminder is only sent within this many minutes after its time. If the server was
# switched off at 20:00 we do not send a "tonight's check-in" message at 23:45.
WINDOW_MINUTES = 120


def zone_for(name, fallback='Africa/Nairobi'):
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        return ZoneInfo(fallback)


def local_now(now_utc, timezone_name, fallback='Africa/Nairobi'):
    """The current moment where the person lives. now_utc must be timezone-aware."""
    return now_utc.astimezone(zone_for(timezone_name, fallback))


def is_due(local, target_time, last_sent_on, window_minutes=WINDOW_MINUTES):
    """True when `local` is inside the sending window of `target_time` and nothing was sent today."""
    if last_sent_on == local.date():
        return False
    start = datetime.combine(local.date(), target_time, tzinfo=local.tzinfo)
    end_of_day = datetime.combine(local.date() + timedelta(days=1), datetime.min.time(), tzinfo=local.tzinfo)
    end = min(start + timedelta(minutes=window_minutes), end_of_day)
    return start <= local < end


def is_sunday(local):
    return local.weekday() == 6


def next_monday(local_date):
    """The Monday that starts the week after `local_date`."""
    return local_date + timedelta(days=7 - local_date.weekday())