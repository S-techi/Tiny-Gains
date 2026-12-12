from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import messages, push, service
from .models import PushSubscription, ReminderPreference
from .serializers import (
    EndpointSerializer, PushSubscriptionSerializer, ReminderPreferenceSerializer, TestSerializer,
)

TEST_COOLDOWN_SECONDS = 30


def get_preference(user):
    preference, _ = ReminderPreference.objects.get_or_create(owner=user)
    return preference


def payload(user):
    """Everything the Reminders page needs, for this person only."""
    preference = get_preference(user)
    profile = getattr(user, 'profile', None)
    return {
        'emailEnabled': preference.email_enabled,
        'pushEnabled': preference.push_enabled,
        'dailyEnabled': preference.daily_enabled,
        'dailyTime': preference.daily_time.strftime('%H:%M'),
        'sundayEnabled': preference.sunday_enabled,
        'sundayTime': preference.sunday_time.strftime('%H:%M'),
        'email': user.email,
        'timezone': getattr(profile, 'timezone', None) or settings.TIME_ZONE,
        'push': {
            'available': push.is_configured(),
            'publicKey': settings.VAPID_PUBLIC_KEY or None,
            'devices': user.push_subscriptions.count(),
        },
    }


def error_response(serializer):
    fields = {key: [str(m) for m in messages_] for key, messages_ in serializer.errors.items()}
    first = next(iter(fields.values()))[0] if fields else 'Please check the form and try again.'
    return Response({'detail': first, 'fields': fields}, status=status.HTTP_400_BAD_REQUEST)


class ReminderPreferenceView(APIView):
    """GET your reminder choices, PUT to change them. Only ever your own."""

    def get(self, request):
        return Response(payload(request.user))

    def put(self, request):
        preference = get_preference(request.user)
        serializer = ReminderPreferenceSerializer(
            preference, data=request.data, partial=True, context={'user': request.user},
        )
        if not serializer.is_valid():
            return error_response(serializer)
        serializer.save()
        return Response(payload(request.user))


class PushSubscribeView(APIView):
    """A device agreed to show notifications. Saves it and switches push on."""

    def post(self, request):
        serializer = PushSubscriptionSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(serializer)
        data = serializer.validated_data
        # If this browser was used by someone else before, the device now belongs to this person.
        PushSubscription.objects.update_or_create(
            endpoint=data['endpoint'],
            defaults={
                'owner': request.user,
                'p256dh': data['keys']['p256dh'],
                'auth': data['keys']['auth'],
                'user_agent': request.META.get('HTTP_USER_AGENT', '')[:255],
            },
        )
        preference = get_preference(request.user)
        if not preference.push_enabled:
            preference.push_enabled = True
            preference.save(update_fields=['push_enabled'])
        return Response(payload(request.user), status=status.HTTP_201_CREATED)


class PushUnsubscribeView(APIView):
    """Forget one device. Switches push off when no device is left."""

    def post(self, request):
        serializer = EndpointSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(serializer)
        request.user.push_subscriptions.filter(endpoint=serializer.validated_data['endpoint']).delete()
        if not request.user.push_subscriptions.exists():
            preference = get_preference(request.user)
            if preference.push_enabled:
                preference.push_enabled = False
                preference.save(update_fields=['push_enabled'])
        return Response(payload(request.user))


class SendTestView(APIView):
    """Send yourself one test reminder by email or push."""

    def post(self, request):
        serializer = TestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(serializer)
        channel = serializer.validated_data['channel']

        preference = get_preference(request.user)
        now = timezone.now()
        if preference.last_test_at and now - preference.last_test_at < timedelta(seconds=TEST_COOLDOWN_SECONDS):
            return Response(
                {'detail': 'One test at a time, please. Wait a few seconds and try again.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        if channel == 'push':
            if not push.is_configured():
                return Response({'detail': 'Push notifications are not set up on this server yet.'}, status=status.HTTP_400_BAD_REQUEST)
            if not request.user.push_subscriptions.exists():
                return Response({'detail': 'Allow notifications on this device first.'}, status=status.HTTP_400_BAD_REQUEST)

        preference.last_test_at = now
        preference.save(update_fields=['last_test_at'])

        message = messages.build('test', request.user.name)
        result = service.deliver(preference, message, channels={channel: True})
        worked = result['email'] if channel == 'email' else result['push'] > 0
        if not worked:
            return Response(
                {'detail': 'We could not send that just now. Nothing is wrong with your settings. Please try again soon.'},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        return Response({'sent': channel})