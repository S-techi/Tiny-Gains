from django.contrib.auth import authenticate, login, logout
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Profile, User
from .serializers import LoginSerializer, RegisterSerializer


def me_payload(user):
    """The shape the React app expects (camelCase names)."""
    profile, _ = Profile.objects.get_or_create(user=user)
    return {
        'id': user.id,
        'name': user.name,
        'email': user.email,
        'timezone': profile.timezone,
        'reminderTime': profile.reminder_time.strftime('%H:%M') if profile.reminder_time else None,
        'reminderEnabled': profile.reminder_enabled,
        'setupComplete': profile.setup_complete,
    }


def error_response(serializer):
    fields = {key: [str(m) for m in messages] for key, messages in serializer.errors.items()}
    first = next(iter(fields.values()))[0] if fields else 'Please check the form and try again.'
    return Response({'detail': first, 'fields': fields}, status=status.HTTP_400_BAD_REQUEST)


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