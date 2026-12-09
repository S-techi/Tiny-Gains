from django.urls import path

from .views import (
    CarryTaskView,
    CloseWeekView,
    ConfirmWeekView,
    NowView,
    TaskCreateView,
    TaskView,
    WeekView,
)

urlpatterns = [
    path('weeks/now/', NowView.as_view()),  # must come before the next line
    path('weeks/<str:start>/', WeekView.as_view()),
    path('weeks/<str:start>/confirm/', ConfirmWeekView.as_view()),
    path('weeks/<str:start>/close/', CloseWeekView.as_view()),
    path('tasks/', TaskCreateView.as_view()),
    path('tasks/<int:task_id>/', TaskView.as_view()),
    path('tasks/<int:task_id>/carry/', CarryTaskView.as_view()),
]