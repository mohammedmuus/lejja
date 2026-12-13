import logging
import re
import secrets
import time

from django.conf import settings
from django.contrib.sessions.backends.base import UpdateError
from django.contrib.sessions.exceptions import SessionInterrupted
from django.contrib.sessions.middleware import SessionMiddleware
from django.utils.cache import patch_vary_headers
from django.utils.http import http_date

log = logging.getLogger("django.request")

PRIVATE_PREFIXES = (f"/{settings.MANAGEMENT_PATH}/", "/app/", "/api/", "/pay/", "/tasks/")

CSP = (
    "default-src 'self'; "
    "script-src 'self' 'nonce-{nonce}'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "media-src 'self' blob:; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)


class SecurityHeadersMiddleware:
    """Strict nonce based Content Security Policy plus isolation headers."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.csp_nonce = secrets.token_urlsafe(16)
        response = self.get_response(request)
        response.setdefault("Content-Security-Policy", CSP.format(nonce=request.csp_nonce))
        response.setdefault("Permissions-Policy", "camera=(self), microphone=(self), geolocation=(), payment=()")
        response.setdefault("Cross-Origin-Resource-Policy", "same-site")
        return response


LANGS = ("en", "sw")
THEMES = ("light", "dark")


class LanguageMiddleware:
    """
    English or Kiswahili, and light or dark, for every page. A signed in person
    keeps their own choice; visitors keep theirs in a cookie.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        lang = request.COOKIES.get("lj_lang", "")
        theme = request.COOKIES.get("lj_theme", "")
        if user is not None and user.is_authenticated:
            lang = user.lang or lang
            theme = user.theme or theme
        request.lang = lang if lang in LANGS else "en"
        request.theme = theme if theme in THEMES else "light"
        return self.get_response(request)


class LinkPreviewMiddleware:
    """
    Chat and social preview bots get a small card page for areas behind a sign in,
    so a pasted shop or management link still shows the Lejja picture and title.
    Nothing private is in it.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.http import HttpResponse

        from .share import PREVIEW_BOTS, preview_page

        if request.method in ("GET", "HEAD") and request.path.startswith((f"/{settings.MANAGEMENT_PATH}/", "/app/")) \
                and PREVIEW_BOTS.search(request.headers.get("User-Agent", "")):
            response = HttpResponse(preview_page(request), content_type="text/html; charset=utf-8")
            response.private_cache = True
            response["Cache-Control"] = "public, max-age=3600"
            return response
        return self.get_response(request)


class PrivatePathMiddleware:
    """Keeps private areas out of search engines and out of browser caches."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith(PRIVATE_PREFIXES):
            response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
            if not getattr(response, "private_cache", False):
                response["Cache-Control"] = "no-store, private"
        return response


_PROTECTED = re.compile(r"(<(pre|textarea|script|style)\b[^>]*>.*?</\2>)", re.S | re.I)
_BETWEEN_TAGS = re.compile(r">\s+<")
_SPACES = re.compile(r"\s{2,}")
_EDGE_START = re.compile(r"^\s+<")
_EDGE_END = re.compile(r">\s+$")


def minify_html(html):
    parts = _PROTECTED.split(html)
    out = []
    for i, part in enumerate(parts):
        kind = i % 3
        if kind == 0:
            part = _BETWEEN_TAGS.sub("><", part)
            part = _EDGE_END.sub(">", _EDGE_START.sub("<", part))
            out.append(_SPACES.sub(" ", part))
        elif kind == 1:
            out.append(part)
    return "".join(out).strip()


class HtmlMinifyMiddleware:
    """Serves HTML on one line. Script, style, pre and textarea blocks are left untouched."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if (
            not getattr(response, "streaming", False)
            and response.get("Content-Type", "").startswith("text/html")
            and response.status_code == 200
        ):
            response.content = minify_html(response.content.decode("utf-8")).encode("utf-8")
            response["Content-Length"] = str(len(response.content))
        return response


# Separate sign ins for shops and platform staff. The management area keeps
# its own session cookie, limited to its path.
STAFF_SESSION_COOKIE = "lj_staff"


class AreaSessionMiddleware(SessionMiddleware):
    def _cookie(self, request):
        prefix = f"/{settings.MANAGEMENT_PATH}/"
        if request.path.startswith(prefix):
            return STAFF_SESSION_COOKIE, prefix
        return settings.SESSION_COOKIE_NAME, settings.SESSION_COOKIE_PATH

    def process_request(self, request):
        name, _ = self._cookie(request)
        request.session = self.SessionStore(request.COOKIES.get(name))

    def process_response(self, request, response):
        try:
            accessed, modified, empty = request.session.accessed, request.session.modified, request.session.is_empty()
        except AttributeError:
            return response
        name, path = self._cookie(request)
        if name in request.COOKIES and empty:
            response.delete_cookie(name, path=path, domain=settings.SESSION_COOKIE_DOMAIN, samesite=settings.SESSION_COOKIE_SAMESITE)
            need_vary = True
        else:
            need_vary = accessed
            if (modified or settings.SESSION_SAVE_EVERY_REQUEST) and not empty:
                if request.session.get_expire_at_browser_close():
                    max_age = expires = None
                else:
                    max_age = request.session.get_expiry_age()
                    expires = http_date(time.time() + max_age)
                if response.status_code < 500:
                    try:
                        request.session.save()
                    except UpdateError:
                        raise SessionInterrupted("The session was deleted before the request finished.")
                    response.set_cookie(name, request.session.session_key, max_age=max_age, expires=expires,
                                        domain=settings.SESSION_COOKIE_DOMAIN, path=path,
                                        secure=settings.SESSION_COOKIE_SECURE or None,
                                        httponly=settings.SESSION_COOKIE_HTTPONLY or None,
                                        samesite=settings.SESSION_COOKIE_SAMESITE)
                    need_vary = True
        if need_vary:
            patch_vary_headers(response, ("Cookie",))
        return response


# Branded error pages while developing. With DEBUG on, Django shows its own
# yellow pages; this swaps them for the site's error pages.
TECHNICAL_MARK = b'name="robots" content="NONE,NOARCHIVE"'


class FriendlyErrorsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not settings.DEBUG or response.status_code not in (400, 403, 404, 500) or getattr(response, "streaming", False):
            return response
        if not response.get("Content-Type", "").startswith("text/html") or TECHNICAL_MARK not in response.content:
            return response
        from website import views

        page = {400: views.error_400, 403: views.error_403, 404: views.error_404}.get(response.status_code)
        try:
            return page(request) if page else views.error_500(request)
        except Exception:
            log.exception("The error page itself failed")
            return response
