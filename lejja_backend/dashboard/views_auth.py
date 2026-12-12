import hashlib
import secrets
import time

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import url_has_allowed_host_and_scheme, urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.http import require_POST

from accounts.models import LoginCode, User
from accounts.security import note_failure
from audit.models import StaffDevice, StaffSession
from audit.utils import client_ip, device_label, log
from emails.utils import send_branded
from lejja.i18n import tr
from siteconfig.models import SecuritySettings

DEVICE_COOKIE = "lj_staff_device"
PENDING_SECONDS = 10 * 60
RESEND_SECONDS = 60


def _safe_next(request, value):
    if value and url_has_allowed_host_and_scheme(value, {request.get_host()}, require_https=request.is_secure()):
        if value.startswith(f"/{settings.MANAGEMENT_PATH}/"):
            return value
    return reverse("dashboard:overview")


def _finish_login(request, user, next_url):
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    request.session.cycle_key()
    request.session["staff_seen"] = time.time()
    User.objects.filter(pk=user.pk).update(failed_logins=0, locked_until=None)
    StaffSession.objects.create(user=user, session_key=request.session.session_key, ip=client_ip(request), device=device_label(request)[:120])
    log(request, "signed_in", "Admin account", "Password and code" if SecuritySettings.load().staff_code else "Password", actor=user)
    response = redirect(next_url)
    raw = request.COOKIES.get(DEVICE_COOKIE, "")
    known = raw and StaffDevice.objects.filter(user=user, token_hash=hashlib.sha256(raw.encode()).hexdigest()).exists()
    if not known:
        had_devices = StaffDevice.objects.filter(user=user).exists()
        raw = secrets.token_urlsafe(32)
        StaffDevice.objects.create(user=user, token_hash=hashlib.sha256(raw.encode()).hexdigest(), label=device_label(request)[:120])
        response.set_cookie(DEVICE_COOKIE, raw, max_age=365 * 86400, httponly=True, samesite="Lax", secure=request.is_secure(),
                            path=f"/{settings.MANAGEMENT_PATH}/")
        if had_devices and SecuritySettings.load().new_device_alert:
            send_branded(user.email, "New sign in to Lejja management", "staff_new_device",
                         {"device": device_label(request), "when": timezone.localtime(), "ip": client_ip(request)})
    return response


def login_view(request):
    if request.user.is_authenticated and request.user.is_staff and request.session.get("staff_seen"):
        return redirect("dashboard:overview")
    next_url = request.POST.get("next") or request.GET.get("next", "")
    error = ""
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()[:254]
        password = request.POST.get("password", "")[:128]
        user = User.objects.filter(email__iexact=email).first() if email else None
        if user is not None and user.is_locked():
            minutes = max(1, int((user.locked_until - timezone.now()).total_seconds() // 60) + 1)
            error = f"{tr('Too many wrong passwords. Try again in', request.lang)} {minutes} {tr('minutes', request.lang)}."
        else:
            authed = authenticate(request, email=email, password=password) if email and password else None
            if authed is None or not authed.is_staff or not authed.is_active:
                note_failure(request, user if user and user.is_staff else None, label="Admin sign in")
                error = tr("The email or password is not right.", request.lang)
            elif SecuritySettings.load().staff_code:
                _, code = LoginCode.issue(authed.email, "email", "staff_login", user=authed)
                send_branded(authed.email, f"{code} is your Lejja management code", "staff_code", {"code": code, "name": authed.name})
                request.session["staff_pending"] = {"uid": authed.pk, "at": time.time(), "next": next_url, "sent": time.time()}
                return redirect("dashboard:code")
            else:
                return _finish_login(request, authed, _safe_next(request, next_url))
    return render(request, "manage/login.html", {"next": next_url, "error": error})


def _pending_user(request):
    pending = request.session.get("staff_pending")
    if not pending or time.time() - pending.get("at", 0) > PENDING_SECONDS:
        request.session.pop("staff_pending", None)
        return None, None
    return User.objects.filter(pk=pending["uid"], is_staff=True, is_active=True).first(), pending


def code_view(request):
    user, pending = _pending_user(request)
    if user is None:
        messages.error(request, tr("Your sign in timed out. Please sign in again.", request.lang))
        return redirect("dashboard:login")
    error = ""
    if request.method == "POST" and request.POST.get("resend"):
        if time.time() - pending.get("sent", 0) < RESEND_SECONDS:
            messages.error(request, tr("Wait a moment before asking for a new code.", request.lang))
        else:
            _, code = LoginCode.issue(user.email, "email", "staff_login", user=user)
            send_branded(user.email, f"{code} is your Lejja management code", "staff_code", {"code": code, "name": user.name})
            pending["sent"] = time.time()
            request.session["staff_pending"] = pending
            messages.success(request, tr("We sent a new code.", request.lang))
        return redirect("dashboard:code")
    if request.method == "POST":
        code = request.POST.get("code", "").strip()
        record = LoginCode.objects.filter(user=user, purpose="staff_login", used_at__isnull=True).order_by("-created_at").first()
        if record and code.isdigit() and record.verify(code):
            next_url = _safe_next(request, pending.get("next"))
            request.session.pop("staff_pending", None)
            return _finish_login(request, user, next_url)
        note_failure(request, label="Admin sign in code", block=False)
        error = tr("That code is not right or has ended.", request.lang)
    masked = user.email[:2] + "***@" + user.email.split("@")[-1]
    return render(request, "manage/code.html", {"masked": masked, "error": error})


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        log(request, "signed_out", "Admin account")
        StaffSession.objects.filter(session_key=request.session.session_key).delete()
    logout(request)
    return redirect("dashboard:login")


def password_link(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    return settings.SITE_URL + reverse("dashboard:set_password", args=[uid, token])


def set_password_view(request, uidb64, token):
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uidb64)), is_staff=True, is_active=True)
    except (User.DoesNotExist, ValueError, TypeError, OverflowError):
        user = None
    if user is None or not default_token_generator.check_token(user, token):
        return render(request, "error.html", {"status": 400, "title": "Link expired", "text": "This link has ended or was already used. Ask a super admin for a new one."}, status=400)
    error = ""
    if request.method == "POST":
        one, two = request.POST.get("password1", ""), request.POST.get("password2", "")
        if one != two:
            error = tr("The two passwords are not the same.", request.lang)
        else:
            try:
                validate_password(one, user)
            except ValidationError as exc:
                error = " ".join(exc.messages)
        if not error:
            user.set_password(one)
            user.failed_logins, user.locked_until = 0, None
            user.save()
            StaffSession.objects.filter(user=user).delete()
            log(request, "changed", f"Admin account: {user}", "Password set", actor=user)
            messages.success(request, tr("Your password is set. Sign in to continue.", request.lang))
            return redirect("dashboard:login")
    return render(request, "manage/set_password.html", {"person": user, "error": error})
