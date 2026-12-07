from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .today_views import TodayView
from .views import (
    GrowthAreaViewSet,
    HabitLogView,
    HabitViewSet,
    PromptPackViewSet,
    PromptViewSet,
)

router = SimpleRouter()
router.register('growth-areas', GrowthAreaViewSet, basename='growth-area')
router.register('habits', HabitViewSet, basename='habit')
router.register('prompts', PromptViewSet, basename='prompt')
router.register('prompt-packs', PromptPackViewSet, basename='prompt-pack')

urlpatterns = [
    path('today/', TodayView.as_view()),
    path('habit-logs/', HabitLogView.as_view()),
    path('', include(router.urls)),
]