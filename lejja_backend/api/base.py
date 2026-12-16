from django.core.paginator import Paginator
from django.http import JsonResponse
from rest_framework import status
from rest_framework.response import Response

from lejja.i18n import tr
from lejja.ratelimit import over_limit

PAGE_SIZE = 30


def lang(request):
    value = request.headers.get("X-Lang", "") or getattr(getattr(request, "user", None), "lang", "") or "sw"
    return value if value in ("en", "sw") else "sw"


def ok(data=None, message="", code=status.HTTP_200_OK, request=None):
    body = {"ok": True}
    if data:
        body.update(data)
    if message:
        body["message"] = tr(message, lang(request)) if request is not None else message
    return Response(body, status=code)


def fail(message, code=status.HTTP_400_BAD_REQUEST, fields=None, request=None, wait=0, reason=""):
    body = {"ok": False, "error": tr(message, lang(request)) if request is not None else message}
    if reason:
        body["reason"] = reason
    if fields:
        body["fields"] = fields
    if wait:
        body["wait"] = wait
    return Response(body, status=code)


def limited(request, key, limit, seconds):
    who = request.user.pk if getattr(request, "user", None) and request.user.is_authenticated else request.META.get("REMOTE_ADDR")
    return over_limit(f"api:{key}:{who}", limit, seconds)


def page_of(request, queryset, size=PAGE_SIZE):
    """One page plus whether more follow. The app asks for ?page=2 and so on."""
    page = Paginator(queryset, size).get_page(request.query_params.get("page"))
    return page, {"page": page.number, "has_more": page.has_next(), "total": page.paginator.count}


def text(request, name, length):
    return str(request.data.get(name, "") or "").strip()[:length]


def number(request, name, default=0):
    try:
        return int(request.data.get(name, default) or default)
    except (TypeError, ValueError):
        return default


def flag(request, name):
    return request.data.get(name) in (True, "true", "True", "1", 1, "on")


def json_error(message, code):
    return JsonResponse({"ok": False, "error": message}, status=code)
