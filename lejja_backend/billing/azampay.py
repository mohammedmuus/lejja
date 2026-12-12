"""
AzamPay mobile money checkout.

The shop owner approves the payment on their phone. AzamPay then calls our
callback link, and only that callback marks a payment as paid. The keys and
the mode (off, sandbox or live) are set in Admin settings in management.
"""
import logging

import requests
from django.core.cache import cache

logger = logging.getLogger(__name__)

URLS = {
    "sandbox": {
        "token": "https://authenticator-sandbox.azampay.co.tz/AppRegistration/GenerateToken",
        "checkout": "https://sandbox.azampay.co.tz/azampay/mno/checkout",
    },
    "live": {
        "token": "https://authenticator.azampay.co.tz/AppRegistration/GenerateToken",
        "checkout": "https://checkout.azampay.co.tz/azampay/mno/checkout",
    },
}
TOKEN_CACHE_KEY = "azampay:token:{mode}"


class AzamPayError(Exception):
    pass


def keys():
    from siteconfig.models import PaymentKeys

    return PaymentKeys.load()


def mode():
    return keys().azampay_mode


def is_on():
    k = keys()
    return k.azampay_mode in ("sandbox", "live") and all([k.azampay_app_name, k.azampay_client_id, k.reveal("azampay_client_secret"), k.reveal("azampay_api_key")])


def callback_token():
    return keys().reveal("azampay_callback_token")


def _token():
    k = keys()
    key = TOKEN_CACHE_KEY.format(mode=k.azampay_mode)
    token = cache.get(key)
    if token:
        return token
    try:
        response = requests.post(URLS[k.azampay_mode]["token"], json={
            "appName": k.azampay_app_name, "clientId": k.azampay_client_id, "clientSecret": k.reveal("azampay_client_secret"),
        }, timeout=20)
        data = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("AzamPay token request failed: %s", exc)
        raise AzamPayError("We could not reach the payment service. Please try again.") from exc
    token = (data.get("data") or {}).get("accessToken")
    if not token:
        logger.warning("AzamPay token refused: %s", data.get("message"))
        raise AzamPayError("The payment service is not available right now.")
    cache.set(key, token, 50 * 60)
    return token


def mno_checkout(payment, provider):
    """Sends the payment request to the owner's phone. Returns the AzamPay transaction id."""
    k = keys()
    try:
        response = requests.post(URLS[k.azampay_mode]["checkout"], json={
            "accountNumber": payment.phone, "amount": str(payment.amount), "currency": "TZS",
            "externalId": payment.external_id, "provider": provider,
        }, headers={"Authorization": f"Bearer {_token()}", "X-API-Key": k.reveal("azampay_api_key")}, timeout=30)
        data = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("AzamPay checkout failed: %s", exc)
        raise AzamPayError("We could not reach the payment service. Please try again.") from exc
    if response.status_code == 401:
        cache.delete(TOKEN_CACHE_KEY.format(mode=k.azampay_mode))
    if not data.get("success"):
        logger.warning("AzamPay checkout refused: %s", data.get("message"))
        raise AzamPayError("The payment could not be started. Check the phone number and network, then try again.")
    return str(data.get("transactionId") or "")
