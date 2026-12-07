from django.shortcuts import render

from django.utils.dateparse import parse_date
from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import GrowthArea, Habit, HabitLog, Prompt, PromptPack
from .serializers import (
    GrowthAreaSerializer,
    HabitLogSerializer,
    HabitSerializer,
    PromptPackSerializer,
    PromptSerializer,
)


class OwnedViewSet(viewsets.ModelViewSet):
    """Every query is filtered to the logged-in user. Nobody sees anyone else's data."""

    def get_queryset(self):
        return super().get_queryset().filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class ArchivableViewSet(OwnedViewSet):
    """Deleting hides the item and keeps its history."""

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == 'list' and self.request.query_params.get('includeArchived') != 'true':
            queryset = queryset.filter(archived=False)
        return queryset

    def perform_destroy(self, instance):
        instance.archived = True
        instance.save(update_fields=['archived'])


class GrowthAreaViewSet(ArchivableViewSet):
    queryset = GrowthArea.objects.select_related('pack').prefetch_related('pack__prompts', 'custom_prompts')
    serializer_class = GrowthAreaSerializer

    def perform_destroy(self, instance):
        super().perform_destroy(instance)
        instance.habits.update(archived=True)


class HabitViewSet(ArchivableViewSet):
    queryset = Habit.objects.all()
    serializer_class = HabitSerializer


class PromptViewSet(OwnedViewSet):
    """Custom questions only. The built-in ones come from prompt-packs."""
    queryset = Prompt.objects.all()
    serializer_class = PromptSerializer


class PromptPackViewSet(viewsets.ReadOnlyModelViewSet):
    """The eight built-in growth areas and their questions (same for everyone, read only)."""
    queryset = PromptPack.objects.prefetch_related('prompts')
    serializer_class = PromptPackSerializer
    lookup_field = 'key'


class HabitLogView(APIView):
    def _date_param(self, request, name):
        raw = request.query_params.get(name)
        if not raw:
            return None
        try:
            return parse_date(raw)
        except ValueError:
            return None

    def get(self, request):
        logs = HabitLog.objects.filter(owner=request.user)
        start = self._date_param(request, 'from')
        end = self._date_param(request, 'to')
        if start:
            logs = logs.filter(log_date__gte=start)
        if end:
            logs = logs.filter(log_date__lte=end)
        return Response(HabitLogSerializer(logs, many=True, context={'request': request}).data)

    def put(self, request):
        """Set a habit to done, partly or skipped for one day. Sending it again updates it."""
        serializer = HabitLogSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        status_value = data['status']
        reason = (data.get('skip_reason') or '') if status_value == HabitLog.SKIPPED else ''

        log, _ = HabitLog.objects.update_or_create(
            owner=request.user,
            habit=data['habit'],
            log_date=data['log_date'],
            defaults={'status': status_value, 'skip_reason': reason},
        )
        return Response(HabitLogSerializer(log, context={'request': request}).data)
