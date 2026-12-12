from django.urls import path

from . import views

urlpatterns = [
    path("config/", views.config, name="mpesa-config"),
    path("stk-push/", views.stk_push, name="mpesa-stk-push"),
    path("status/<uuid:payment_id>/", views.status, name="mpesa-status"),
    path("callback/<str:token>/", views.callback, name="mpesa-callback"),
]