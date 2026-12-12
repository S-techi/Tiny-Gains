from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("created_at", "amount", "status", "mpesa_receipt", "user")
    list_filter = ("status",)
    search_fields = ("mpesa_receipt", "checkout_request_id")
    readonly_fields = [field.name for field in Payment._meta.fields]