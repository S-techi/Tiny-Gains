from django.contrib import admin

from .models import PushSubscription, ReminderPreference

admin.site.register(ReminderPreference)
admin.site.register(PushSubscription)