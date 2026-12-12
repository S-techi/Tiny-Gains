from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from .diary_builder import build_diary, list_months, parse_month
from .models import MonthReview
from .progress import build_progress


class MonthReviewInputSerializer(serializers.Serializer):
    proudestMoment = serializers.CharField(max_length=5000, allow_blank=True, required=False, trim_whitespace=False)
    biggestLesson = serializers.CharField(max_length=5000, allow_blank=True, required=False, trim_whitespace=False)
    nextFocus = serializers.CharField(max_length=5000, allow_blank=True, required=False, trim_whitespace=False)


class ProgressView(APIView):
    """Everything the Progress page shows, for the logged-in person only."""

    def get(self, request):
        return Response(build_progress(request.user))


class DiaryListView(APIView):
    """All months the logged-in person can read in their diary, optionally filtered by search text."""

    def get(self, request):
        query = request.query_params.get('q', '')
        return Response(list_months(request.user, query=query))


class DiaryMonthView(APIView):
    """Read one monthly diary, or save the three month-review reflections."""

    def get(self, request, month):
        year, month_num = parse_month(month)
        return Response(build_diary(request.user, year, month_num))

    def put(self, request, month):
        year, month_num = parse_month(month)
        serializer = MonthReviewInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        review, _ = MonthReview.objects.get_or_create(
            owner=request.user,
            month=f'{year:04d}-{month_num:02d}',
        )
        if 'proudestMoment' in data:
            review.proudest_moment = data['proudestMoment']
        if 'biggestLesson' in data:
            review.biggest_lesson = data['biggestLesson']
        if 'nextFocus' in data:
            review.next_focus = data['nextFocus']
        review.save()

        return Response({
            'proudestMoment': review.proudest_moment,
            'biggestLesson': review.biggest_lesson,
            'nextFocus': review.next_focus,
        })