from django.urls import path

from .views import PushSubscribeView, PushUnsubscribeView, ReminderPreferenceView, SendTestView

urlpatterns = [
    path('reminders/', ReminderPreferenceView.as_view()),
    path('reminders/push/subscribe/', PushSubscribeView.as_view()),
    path('reminders/push/unsubscribe/', PushUnsubscribeView.as_view()),
    path('reminders/test/', SendTestView.as_view()),
]