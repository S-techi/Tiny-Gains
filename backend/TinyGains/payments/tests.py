import json
import os
from unittest import mock

from django.test import TestCase
from django.urls import reverse

from . import daraja
from .models import Payment

ENV = {
    "MPESA_CONSUMER_KEY": "key",
    "MPESA_CONSUMER_SECRET": "secret",
    "MPESA_SHORTCODE": "174379",
    "MPESA_PASSKEY": "passkey",
    "MPESA_CALLBACK_BASE_URL": "https://example.com",
    "MPESA_CALLBACK_TOKEN": "secret-token",
}


class PhoneTests(TestCase):
    def test_normalise_phone(self):
        self.assertEqual(daraja.normalise_phone("0712 345 678"), "254712345678")
        self.assertEqual(daraja.normalise_phone("+254712345678"), "254712345678")
        self.assertEqual(daraja.normalise_phone("712345678"), "254712345678")
        self.assertEqual(daraja.normalise_phone("0112345678"), "254112345678")
        self.assertIsNone(daraja.normalise_phone("12345"))
        self.assertIsNone(daraja.normalise_phone("0812345678"))


class StkPushTests(TestCase):
    def post(self, body):
        return self.client.post(reverse("mpesa-stk-push"), json.dumps(body), content_type="application/json")

    @mock.patch.dict(os.environ, ENV)
    @mock.patch("payments.daraja.stk_push")
    def test_creates_pending_payment(self, stk_push):
        stk_push.return_value = {"ResponseCode": "0", "CheckoutRequestID": "ws_CO_1", "MerchantRequestID": "m1"}
        response = self.post({"amount": 10, "phone": "0712 345 678"})
        self.assertEqual(response.status_code, 201)
        payment = Payment.objects.get()
        self.assertEqual(payment.status, Payment.PENDING)
        self.assertEqual(payment.phone, "254712345678")

    @mock.patch.dict(os.environ, ENV)
    def test_rejects_small_amount(self):
        self.assertEqual(self.post({"amount": 5, "phone": "0712345678"}).status_code, 400)

    @mock.patch.dict(os.environ, {}, clear=True)
    def test_not_configured(self):
        self.assertEqual(self.post({"amount": 10, "phone": "0712345678"}).status_code, 503)


class CallbackTests(TestCase):
    def setUp(self):
        self.payment = Payment.objects.create(amount=10, phone="254712345678", checkout_request_id="ws_CO_1")

    def send(self, token, code, items=None):
        body = {
            "Body": {
                "stkCallback": {
                    "MerchantRequestID": "m1",
                    "CheckoutRequestID": "ws_CO_1",
                    "ResultCode": code,
                    "ResultDesc": "x",
                    "CallbackMetadata": {"Item": items or []},
                }
            }
        }
        return self.client.post(
            reverse("mpesa-callback", args=[token]), json.dumps(body), content_type="application/json"
        )

    @mock.patch.dict(os.environ, ENV)
    def test_success(self):
        self.send("secret-token", 0, [{"Name": "MpesaReceiptNumber", "Value": "ABC123"}])
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.SUCCESS)
        self.assertEqual(self.payment.mpesa_receipt, "ABC123")

    @mock.patch.dict(os.environ, ENV)
    def test_cancelled(self):
        self.send("secret-token", 1032)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.CANCELLED)

    @mock.patch.dict(os.environ, ENV)
    def test_wrong_token_is_rejected(self):
        response = self.send("wrong", 0)
        self.assertEqual(response.status_code, 403)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.PENDING)