import base64
import binascii
import logging
from urllib.parse import quote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core import signing
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Profile, User
from .serializers import LoginSerializer, RegisterSerializer

log = logging.getLogger(__name__)

EMAIL_SALT = 'tiny-gains-email-change'
EMAIL_LINK_HOURS = 24

# The picture types we accept, and the first bytes a real file of that type starts with
AVATAR_TYPES = {
    'data:image/jpeg;base64': b'\xff\xd8\xff',
    'data:image/png;base64': b'\x89PNG\r\n\x1a\n',
    'data:image/webp;base64': b'RIFF',
}
MAX_AVATAR_BYTES = 150_000


def me_payload(user):
    """The shape the React app expects (camelCase names)."""
    profile, _ = Profile.objects.get_or_create(user=user)
    return {
        'id': user.id,
        'name': user.name,
        'email': user.email,
        'avatar': profile.avatar or None,
        'timezone': profile.timezone,
        'reminderTime': profile.reminder_time.strftime('%H:%M') if profile.reminder_time else None,
        'reminderEnabled': profile.reminder_enabled,
        'setupComplete': profile.setup_complete,
    }


def error_response(serializer):
    fields = {key: [str(m) for m in messages] for key, messages in serializer.errors.items()}
    first = next(iter(fields.values()))[0] if fields else 'Please check the form and try again.'
    return Response({'detail': first, 'fields': fields}, status=status.HTTP_400_BAD_REQUEST)


def fail(text, code=status.HTTP_400_BAD_REQUEST):
    return Response({'detail': text}, status=code)


def read_avatar(value):
    """Returns the picture (as sent) if it is a small, real JPEG, PNG or WebP. Otherwise None."""
    if not isinstance(value, str) or len(value) > 220_000:
        return None
    header, _, encoded = value.partition(',')
    magic = AVATAR_TYPES.get(header)
    if magic is None:
        return None
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        return None
    if not raw or len(raw) > MAX_AVATAR_BYTES or not raw.startswith(magic):
        return None
    if header.endswith('webp;base64') and raw[8:12] != b'WEBP':
        return None
    return value


def known_timezone(name):
    try:
        ZoneInfo(name)
        return True
    except (ZoneInfoNotFoundError, ValueError, OSError, TypeError):
        return False


@method_decorator(ensure_csrf_cookie, name='dispatch')
class CsrfView(APIView):
    """The React app calls this first so the browser receives the CSRF cookie."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({'detail': 'CSRF cookie set'})


@method_decorator(csrf_protect, name='dispatch')
class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(serializer)
        data = serializer.validated_data
        user = User.objects.create_user(email=data['email'], name=data['name'].strip(), password=data['password'])
        login(request, user)
        return Response(me_payload(user), status=status.HTTP_201_CREATED)


@method_decorator(csrf_protect, name='dispatch')
class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(serializer)
        data = serializer.validated_data
        user = authenticate(request, email=data['email'].strip().lower(), password=data['password'])
        if user is None:
            return Response(
                {'detail': 'That email and password do not match. Please try again.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        login(request, user)
        return Response(me_payload(user))


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(me_payload(request.user))

    def patch(self, request):
        """Change your own name and/or timezone. Anything you leave out stays as it is."""
        user = request.user
        profile, _ = Profile.objects.get_or_create(user=user)
        data = request.data

        name = None
        if 'name' in data:
            name = ' '.join(str(data['name']).split())  # trims, and turns runs of spaces into one
            if not name or len(name) > 100:
                return fail('Please enter a name of 1 to 100 characters.')

        zone = None
        if 'timezone' in data:
            zone = str(data['timezone']).strip()
            if not known_timezone(zone):
                return fail('We do not know that timezone. Try one like Africa/Nairobi.')

        if name is not None:
            user.name = name
            user.save(update_fields=['name'])
        if zone is not None:
            profile.timezone = zone
            profile.save(update_fields=['timezone'])
        return Response(me_payload(user))


class AvatarView(APIView):
    permission_classes = [IsAuthenticated]

    def put(self, request):
        """Set your picture. The browser sends it already resized, as a small data URL."""
        picture = read_avatar(request.data.get('image'))
        if picture is None:
            return fail('Please choose a JPEG, PNG or WebP picture. It must be small, under 150 KB.')
        profile, _ = Profile.objects.get_or_create(user=request.user)
        profile.avatar = picture
        profile.save(update_fields=['avatar'])
        return Response(me_payload(request.user))

    def delete(self, request):
        profile, _ = Profile.objects.get_or_create(user=request.user)
        profile.avatar = ''
        profile.save(update_fields=['avatar'])
        return Response(me_payload(request.user))


class EmailChangeView(APIView):
    """Step 1: ask to change your email. A link goes to the NEW address. Nothing changes yet."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        if not user.check_password(str(request.data.get('password') or '')):
            return fail('That password is not right. Please try again.')

        new_email = str(request.data.get('email') or '').strip().lower()
        try:
            validate_email(new_email)
        except DjangoValidationError:
            return fail('Please enter a valid email address.')
        if new_email == user.email:
            return fail('That is already your email.')
        if User.objects.filter(email__iexact=new_email).exists():
            return fail('That email is already used by another account.')

        token = signing.dumps({'u': user.id, 'e': new_email}, salt=EMAIL_SALT)
        link = f"{settings.FRONTEND_URL.rstrip('/')}/confirm-email?token={quote(token)}"
        text = (
            f"Hi {user.name.split(' ')[0] or 'there'},\n\n"
            f"Someone, hopefully you, asked to use this email address for a Tiny Gains account.\n\n"
            f"To confirm, open this link while you are logged in:\n{link}\n\n"
            f"The link works for {EMAIL_LINK_HOURS} hours. If this was not you, ignore this email "
            f"and nothing will change.\n"
        )
        try:
            send_mail('Confirm your new Tiny Gains email', text, settings.DEFAULT_FROM_EMAIL, [new_email])
        except Exception as error:
            log.warning('Email-change message to user %s failed: %s', user.pk, error)
            return fail('We could not send the email just now. Your email has not changed. Please try again soon.',
                        status.HTTP_502_BAD_GATEWAY)
        return Response({'sentTo': new_email})


class EmailConfirmView(APIView):
    """Step 2: the link from that email. Only the logged-in owner of the link can use it."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        try:
            data = signing.loads(
                str(request.data.get('token') or ''), salt=EMAIL_SALT, max_age=EMAIL_LINK_HOURS * 3600,
            )
        except signing.BadSignature:  # also covers an expired link
            return fail('That link has expired or is not valid. Please ask for a new one in Settings.')

        if data.get('u') != user.id:
            return fail('That link belongs to a different account. Log in with the account that asked for it.')

        new_email = str(data.get('e') or '')
        if user.email == new_email:
            return Response(me_payload(user))  # already done, so opening the link twice is harmless
        if User.objects.filter(email__iexact=new_email).exclude(pk=user.pk).exists():
            return fail('That email was taken by another account in the meantime.')

        old_email = user.email
        user.email = new_email
        try:
            user.save(update_fields=['email'])
        except IntegrityError:
            return fail('That email was taken by another account in the meantime.')

        try:  # tell the old address, in case this was not the owner's doing
            send_mail(
                'Your Tiny Gains email was changed',
                f'The email on your Tiny Gains account was changed to {new_email}. '
                f'If this was not you, please contact the developer right away.',
                settings.DEFAULT_FROM_EMAIL, [old_email],
            )
        except Exception as error:
            log.warning('Notice to the old email of user %s failed: %s', user.pk, error)
        return Response(me_payload(user))