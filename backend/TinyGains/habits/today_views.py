from django.utils.dateparse import parse_date
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .dates import user_today
from .today import build_today, save_today
from .today_serializers import TodayInputSerializer


def resolve_day(user, value):
    """Today by default. A past day is allowed up to 7 days back."""
    today = user_today(user)
    if not value:
        return today

    if isinstance(value, str):
        try:
            day = parse_date(value)
        except ValueError:
            day = None
        if day is None:
            raise ValidationError({'detail': 'That date does not look right. Use year-month-day.'})
    else:
        day = value

    if day > today:
        raise ValidationError({'detail': 'That day has not happened yet.'})
    if (today - day).days > 7:
        raise ValidationError({'detail': 'You can fill in up to 7 days back.'})
    return day


class TodayView(APIView):
    def get(self, request):
        day = resolve_day(request.user, request.query_params.get('date'))
        return Response(build_today(request.user, day))

    def put(self, request):
        serializer = TodayInputSerializer(data=request.data)
        if not serializer.is_valid():
            first = next(iter(serializer.errors.values()))
            message = 'Please check what you entered and try again.'
            if isinstance(first, list) and first:
                message = str(first[0])
            return Response({'detail': message, 'fields': serializer.errors}, status=400)

        data = serializer.validated_data
        day = resolve_day(request.user, data.get('date') or request.query_params.get('date'))

        save_today(request.user, day, dict(data.get('entry', {})), list(data.get('answers', [])))
        return Response(build_today(request.user, day))