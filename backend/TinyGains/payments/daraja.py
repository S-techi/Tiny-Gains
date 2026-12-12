import base64
import json
import logging
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from . import conf

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT = 20
EAT = timezone(timedelta(hours=3))

_token = {"value": None, "expires_at": 0.0}


class DarajaError(Exception):
    pass


def normalise_phone(value):
    """Return 2547XXXXXXXX (or 2541XXXXXXXX) or None if the number is not valid."""
    digits = re.sub(r"\D", "", str(value or ""))
    if digits.startswith("254"):
        pass
    elif digits.startswith("0"):
        digits = "254" + digits[1:]
    elif len(digits) == 9:
        digits = "254" + digits
    if re.fullmatch(r"254[17]\d{8}", digits):
        return digits
    return None


def _timestamp():
    return datetime.now(EAT).strftime("%Y%m%d%H%M%S")


def _password(timestamp):
    raw = f"{conf.get('MPESA_SHORTCODE')}{conf.get('MPESA_PASSKEY')}{timestamp}"
    return base64.b64encode(raw.encode()).decode()


def _request(url, data=None, headers=None, method="GET"):
    body = json.dumps(data).encode("utf-8") if data is not None else None
    request = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise DarajaError(f"HTTP {exc.code}: {detail[:300]}") from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise DarajaError(str(exc)) from exc


def get_access_token():
    if _token["value"] and time.time() < _token["expires_at"]:
        return _token["value"]
    pair = f"{conf.get('MPESA_CONSUMER_KEY')}:{conf.get('MPESA_CONSUMER_SECRET')}"
    credentials = base64.b64encode(pair.encode()).decode()
    data = _request(
        f"{conf.base_url()}/oauth/v1/generate?grant_type=client_credentials",
        headers={"Authorization": f"Basic {credentials}"},
    )
    token = data.get("access_token")
    if not token:
        raise DarajaError("Daraja did not return an access token")
    _token["value"] = token
    _token["expires_at"] = time.time() + max(int(data.get("expires_in", 3599)) - 60, 0)
    return token


def _post(path, payload):
    return _request(
        f"{conf.base_url()}{path}",
        data=payload,
        headers={
            "Authorization": f"Bearer {get_access_token()}",
            "Content-Type": "application/json",
        },
        method="POST",
    )


def stk_push(phone, amount):
    timestamp = _timestamp()
    shortcode = conf.get("MPESA_SHORTCODE")
    payload = {
        "BusinessShortCode": shortcode,
        "Password": _password(timestamp),
        "Timestamp": timestamp,
        "TransactionType": conf.get("MPESA_TRANSACTION_TYPE", "CustomerPayBillOnline"),
        "Amount": int(amount),
        "PartyA": phone,
        "PartyB": conf.get("MPESA_PARTY_B") or shortcode,
        "PhoneNumber": phone,
        "CallBackURL": conf.callback_url(),
        "AccountReference": "TinyGains",
        "TransactionDesc": "Coffee",
    }
    return _post("/mpesa/stkpush/v1/processrequest", payload)


def stk_query(checkout_request_id):
    timestamp = _timestamp()
    payload = {
        "BusinessShortCode": conf.get("MPESA_SHORTCODE"),
        "Password": _password(timestamp),
        "Timestamp": timestamp,
        "CheckoutRequestID": checkout_request_id,
    }
    return _post("/mpesa/stkpushquery/v1/query", payload)