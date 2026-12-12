"""
SMS through Twilio, which delivers to Tanzania and most other countries.

The account SID, auth token and sender are pasted in Admin settings in the
management portal and kept encrypted. With SMS switched off, messages are
written to the server console on a development machine and logged as not sent.
"""
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)
TWILIO_URL = "https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"


class SmsError(Exception):
    pass


def keys():
    from siteconfig.models import SmsKeys

    return SmsKeys.load()


def is_on():
    k = keys()
    return k.mode == "live" and bool(k.account_sid and k.reveal("auth_token") and (k.sender or k.messaging_service_sid))


def send(phone_digits, body):
    """Sends one SMS to digits like 255712345678. Returns the provider's message id."""
    k = keys()
    if not is_on():
        if settings.DEBUG:
            logger.warning("SMS is off. To +%s: %s", phone_digits, body)
            print(f"[SMS off] to +{phone_digits}: {body}")
        raise SmsError("off")
    data = {"To": f"+{phone_digits}", "Body": body[:600]}
    if k.messaging_service_sid:
        data["MessagingServiceSid"] = k.messaging_service_sid
    else:
        data["From"] = k.sender
    try:
        response = requests.post(TWILIO_URL.format(sid=k.account_sid), data=data, auth=(k.account_sid, k.reveal("auth_token")), timeout=20)
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("SMS request failed: %s", exc)
        raise SmsError("The SMS service could not be reached.") from exc
    if response.status_code >= 400:
        logger.warning("SMS refused: %s", payload.get("message"))
        raise SmsError(str(payload.get("message") or "The SMS was refused.")[:200])
    return str(payload.get("sid") or "")
