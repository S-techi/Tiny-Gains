from django.urls import path

from .views import DiaryListView, DiaryMonthView, ProgressView

urlpatterns = [
    path('progress/', ProgressView.as_view()),
    path('diary/', DiaryListView.as_view()),
    path('diary/<str:month>/', DiaryMonthView.as_view()),
]