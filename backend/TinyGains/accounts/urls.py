from django.urls import path

from .views import (
    AvatarView, CsrfView, EmailChangeView, EmailConfirmView, LoginView, LogoutView, MeView, RegisterView,
)

urlpatterns = [
    path('auth/csrf/', CsrfView.as_view()),
    path('auth/register/', RegisterView.as_view()),
    path('auth/login/', LoginView.as_view()),
    path('auth/logout/', LogoutView.as_view()),
    path('me/', MeView.as_view()),
    path('me/avatar/', AvatarView.as_view()),
    path('me/email/', EmailChangeView.as_view()),
    path('me/email/confirm/', EmailConfirmView.as_view()),
]