import json
import logging
import secrets
from datetime import timedelta

from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from . import conf, daraja
from .models import Payment

logger = logging.getLogger(__name__)

DEFAULT_AMOUNT = 10
MIN_AMOUNT = 10
MAX_AMOUNT = 150000
THROTTLE_SECONDS = 60
QUERY_AFTER_SECONDS = 15
QUERY_EVERY_SECONDS = 5

START_FAILED = "We could not start the payment. No money was taken. Please try again."


def _message(text, status):
    return JsonResponse({"message": text}, status=status)


def _public(payment):
    return {"id": str(payment.id), "status": payment.status}


def _apply_result(payment_id, code, description, receipt=""):
    """Record the outcome once. Safe to call from the callback and from the status check."""
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment_id)
        if payment.status == Payment.PENDING:
            payment.result_code = code
            payment.result_desc = (description or "")[:255]
            if code == 0:
                payment.status = Payment.SUCCESS
            elif code == 1032:
                payment.status = Payment.CANCELLED
            else:
                payment.status = Payment.FAILED
        if receipt and not payment.mpesa_receipt:
            payment.mpesa_receipt = str(receipt)[:30]
        payment.save()
    return payment


@ensure_csrf_cookie
@require_GET
def config(request):
    return JsonResponse(
        {
            "enabled": conf.is_configured(),
            "defaultAmount": DEFAULT_AMOUNT,
            "minAmount": MIN_AMOUNT,
            "maxAmount": MAX_AMOUNT,
        }
    )


@require_POST
def stk_push(request):
    if not conf.is_configured():
        return _message("Coffee payments are not switched on yet. Nothing was charged.", 503)

    try:
        payload = json.loads(request.body or b"{}")
    except ValueError:
        return _message("We could not read that request. Please try again.", 400)
    if not isinstance(payload, dict):
        return _message("We could not read that request. Please try again.", 400)

    try:
        amount = int(str(payload.get("amount", "")).strip())
    except ValueError:
        return _message("Please choose an amount.", 400)
    if amount < MIN_AMOUNT or amount > MAX_AMOUNT:
        return _message(f"Please choose an amount between KES {MIN_AMOUNT} and KES {MAX_AMOUNT}.", 400)

    phone = daraja.normalise_phone(payload.get("phone", ""))
    if not phone:
        return _message("Please enter a valid M-Pesa number, like 0712 345 678.", 400)

    recent = timezone.now() - timedelta(seconds=THROTTLE_SECONDS)
    if Payment.objects.filter(phone=phone, status=Payment.PENDING, created_at__gte=recent).exists():
        return _message(
            "A request is already waiting on that phone. Check your phone, or try again in a minute.",
            429,
        )

    payment = Payment.objects.create(
        user=request.user if request.user.is_authenticated else None,
        amount=amount,
        phone=phone,
    )

    try:
        result = daraja.stk_push(phone=phone, amount=amount)
    except daraja.DarajaError as exc:
        logger.warning("STK push failed for payment %s: %s", payment.id, exc)
        payment.status = Payment.FAILED
        payment.result_desc = "Could not start the payment"
        payment.save(update_fields=["status", "result_desc", "updated_at"])
        return _message(START_FAILED, 502)

    if str(result.get("ResponseCode")) != "0" or not result.get("CheckoutRequestID"):
        logger.warning("STK push refused for payment %s: %s", payment.id, result)
        payment.status = Payment.FAILED
        payment.result_desc = str(result.get("errorMessage") or result.get("ResponseDescription") or "")[:255]
        payment.save(update_fields=["status", "result_desc", "updated_at"])
        return _message(START_FAILED, 502)

    payment.checkout_request_id = result["CheckoutRequestID"]
    payment.merchant_request_id = result.get("MerchantRequestID", "")
    payment.save(update_fields=["checkout_request_id", "merchant_request_id", "updated_at"])
    return JsonResponse(_public(payment), status=201)


def _refresh_from_daraja(payment):
    """If the callback has not arrived, ask Daraja directly (at most every few seconds)."""
    now = timezone.now()
    if not payment.checkout_request_id:
        return payment
    if now - payment.created_at < timedelta(seconds=QUERY_AFTER_SECONDS):
        return payment
    if payment.last_checked_at and now - payment.last_checked_at < timedelta(seconds=QUERY_EVERY_SECONDS):
        return payment

    payment.last_checked_at = now
    payment.save(update_fields=["last_checked_at"])
    try:
        data = daraja.stk_query(payment.checkout_request_id)
        code = int(data.get("ResultCode"))
    except (daraja.DarajaError, TypeError, ValueError):
        return payment  # still being processed
    return _apply_result(payment.pk, code, data.get("ResultDesc", ""))


@require_GET
def status(request, payment_id):
    try:
        payment = Payment.objects.get(pk=payment_id)
    except Payment.DoesNotExist:
        return _message("We could not find that payment.", 404)
    if payment.status == Payment.PENDING:
        payment = _refresh_from_daraja(payment)
    return JsonResponse(_public(payment))


@csrf_exempt
@require_POST
def callback(request, token):
    expected = conf.get("MPESA_CALLBACK_TOKEN")
    if not expected or not secrets.compare_digest(token.encode(), expected.encode()):
        return JsonResponse({"ResultCode": 1, "ResultDesc": "Rejected"}, status=403)

    try:
        stk = json.loads(request.body)["Body"]["stkCallback"]
        checkout_id = stk["CheckoutRequestID"]
        code = int(stk["ResultCode"])
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"ResultCode": 1, "ResultDesc": "Bad request"}, status=400)

    items = (stk.get("CallbackMetadata") or {}).get("Item", [])
    receipt = next((i.get("Value") for i in items if i.get("Name") == "MpesaReceiptNumber"), "")

    try:
        payment = Payment.objects.get(checkout_request_id=checkout_id)
    except Payment.DoesNotExist:
        logger.warning("Callback for unknown checkout request %s", checkout_id)
    else:
        _apply_result(payment.pk, code, stk.get("ResultDesc", ""), receipt)

    return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})