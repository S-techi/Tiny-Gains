import os

SANDBOX_URL = "https://sandbox.safaricom.co.ke"
PRODUCTION_URL = "https://api.safaricom.co.ke"

REQUIRED = (
    "MPESA_CONSUMER_KEY",
    "MPESA_CONSUMER_SECRET",
    "MPESA_SHORTCODE",
    "MPESA_PASSKEY",
    "MPESA_CALLBACK_BASE_URL",
    "MPESA_CALLBACK_TOKEN",
)


def get(name, default=""):
    return os.environ.get(name, default).strip()


def base_url():
    if get("MPESA_ENV", "sandbox").lower() == "production":
        return PRODUCTION_URL
    return SANDBOX_URL


def is_configured():
    if not all(get(name) for name in REQUIRED):
        return False
    return get("MPESA_CALLBACK_BASE_URL").startswith("https://")


def callback_url():
    base = get("MPESA_CALLBACK_BASE_URL").rstrip("/")
    return f"{base}/api/support/mpesa/callback/{get('MPESA_CALLBACK_TOKEN')}/"