"""Sending a browser push notification. The pywebpush package is only needed for this part."""
import json
import logging

from django.conf import settings

logger = logging.getLogger(__name__)

SENT = 'sent'
GONE = 'gone'      # the browser says this device no longer exists
FAILED = 'failed'


def is_configured():
    return bool(settings.VAPID_PUBLIC_KEY and settings.VAPID_PRIVATE_KEY)


def send(subscription, message):
    """Send one notification to one device. Returns SENT, GONE or FAILED. Never raises."""
    if not is_configured():
        return FAILED
    try:
        from pywebpush import WebPushException, webpush
    except ImportError:
        logger.warning('pywebpush is not installed, so push notifications cannot be sent.')
        return FAILED

    payload = json.dumps({
        'title': message['title'],
        'body': message['body'],
        'url': message['url'],
        'tag': message['tag'],
    })
    try:
        webpush(
            subscription_info={
                'endpoint': subscription.endpoint,
                'keys': {'p256dh': subscription.p256dh, 'auth': subscription.auth},
            },
            data=payload,
            vapid_private_key=settings.VAPID_PRIVATE_KEY,
            vapid_claims={'sub': settings.VAPID_CLAIMS_EMAIL},
            ttl=3600,
        )
        return SENT
    except WebPushException as error:
        status = getattr(getattr(error, 'response', None), 'status_code', None)
        if status in (404, 410):
            return GONE
        logger.warning('Push failed (status %s): %s', status, error)
        return FAILED
    except Exception as error:  # a bad key or a network problem must not stop other reminders
        logger.warning('Push failed: %s', error)
        return FAILED