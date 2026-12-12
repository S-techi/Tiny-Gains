from datetime import time

from django.conf import settings
from django.db import models


class ReminderPreference(models.Model):
    """How one person wants to be reminded, and when. Both channels start switched off."""
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reminder_preference')

    # Which channels the person chose
    email_enabled = models.BooleanField(default=False)
    push_enabled = models.BooleanField(default=False)

    # The evening check-in reminder
    daily_enabled = models.BooleanField(default=True)
    daily_time = models.TimeField(default=time(20, 0))

    # The Sunday "plan your week" reminder
    sunday_enabled = models.BooleanField(default=True)
    sunday_time = models.TimeField(default=time(17, 0))

    # Bookkeeping so the same reminder is never sent twice on one day
    last_daily_sent_on = models.DateField(null=True, blank=True)
    last_sunday_sent_on = models.DateField(null=True, blank=True)
    last_test_at = models.DateTimeField(null=True, blank=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Reminders for {self.owner}'


class PushSubscription(models.Model):
    """One browser or phone that agreed to show notifications for one person."""
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='push_subscriptions')
    endpoint = models.TextField(unique=True)
    p256dh = models.CharField(max_length=255)
    auth = models.CharField(max_length=255)
    user_agent = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Push device of {self.owner}'