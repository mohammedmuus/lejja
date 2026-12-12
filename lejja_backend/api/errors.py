from rest_framework.exceptions import Throttled
from rest_framework.views import exception_handler

from lejja.i18n import tr


def handle_errors(exc, context):
    """Every error the app sees has one shape: {"ok": false, "error": "...", "fields": {...}}."""
    response = exception_handler(exc, context)
    if response is None:
        return None
    request = context.get("request")
    lang = (request.headers.get("X-Lang", "sw") if request is not None else "sw") or "sw"
    if isinstance(exc, Throttled):
        response.data = {"ok": False, "error": tr("Too many requests at once. Please wait a moment and try again.", lang)}
        return response
    data = response.data
    if isinstance(data, dict) and "detail" in data:
        response.data = {"ok": False, "error": tr(str(data["detail"]), lang)}
    elif isinstance(data, dict):
        response.data = {"ok": False, "error": tr("Please check the details and try again.", lang), "fields": data}
    else:
        response.data = {"ok": False, "error": str(data)}
    return response
