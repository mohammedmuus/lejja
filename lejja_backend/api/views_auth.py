from django.conf import settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny

from accounts import codes, passwords
from accounts.closing import keep
from accounts.models import User
from audit.utils import log
from billing.services import plan_of
from lejja.i18n import tr
from shops.phones import is_email
from shops.services import memberships, open_shop
from siteconfig.models import AppControl, EstimateSettings, PlatformSettings, SiteSettings

from . import serial
from .auth import IsSignedIn
from .base import fail, lang, limited, ok, text
from .tokens import end, end_all, pair, rotate, start_session


def public(view):
    """No sign in needed: config, sending and checking codes, and refresh."""
    return authentication_classes([])(permission_classes([AllowAny])(view))


def signed_in(view):
    return permission_classes([IsSignedIn])(view)


def _account(target):
    field = "email" if is_email(target) else "phone"
    return User.objects.filter(**{field: target}, is_active=True, is_staff=False).first()


def shops_of(user):
    price = PlatformSettings.load().monthly_price
    return [{**serial.shop(m.shop, m), "plan": serial.plan(plan_of(m.shop), price)} for m in memberships(user).select_related("shop__owner")]


def person(user):
    from shops.team import owns

    return {"id": str(user.public_id), "name": user.name, "phone": user.phone or "", "email": user.email or "", "lang": user.lang or "sw",
            "theme": user.theme or "light", "owner": owns(user)}


def latest_release():
    from siteconfig.releases import latest

    return latest()


@api_view(["GET"])
@public
def config(request):
    site, control, platform = SiteSettings.load(), AppControl.load(), PlatformSettings.load()
    return ok({
        "name": site.site_name, "min_android": control.min_android, "min_ios": control.min_ios, "banner": control.banner,
        "support_whatsapp": site.support_whatsapp, "email": site.email, "phone": site.phone, "signup_open": site.signup_open,
        "price": platform.monthly_price, "trial_days": platform.trial_days, "code_minutes": platform.code_minutes, "resend_seconds": platform.resend_seconds,
        "play_link": site.play_link, "appstore_link": site.appstore_link, "apk_link": site.apk_link, "site_url": settings.SITE_URL,
        "terms_url": request.build_absolute_uri(reverse("website:terms")), "privacy_url": request.build_absolute_uri(reverse("website:privacy")),
        "estimates": EstimateSettings.load().enabled, "latest_android": latest_release(),
    })


def _shops_payload(request):
    rows = request.data.get("shops") if isinstance(request.data.get("shops"), list) else []
    if not rows and text(request, "shop_name", 120):
        rows = [{"name": text(request, "shop_name", 120), "area": text(request, "area", 120), "sells": text(request, "sells", 9)}]
    out = []
    for r in rows[:10]:
        if not isinstance(r, dict):
            continue
        name = str(r.get("name") or "").strip()[:120]
        sells = str(r.get("sells") or "both")
        if name:
            out.append({"name": name, "area": str(r.get("area") or "").strip()[:120], "sells": sells if sells in ("retail", "wholesale", "both") else "both"})
    return out


@api_view(["POST"])
@public
def signin(request):
    """Phone number or email and password. Says plainly when no account uses the number, so people open a shop first."""
    target = codes.clean_target(text(request, "target", 254))
    if not target:
        return fail("Type your phone number or email.", request=request)
    if limited(request, "signin", 20, 900):
        return fail("Too many attempts. Please wait a few minutes.", 429, request=request)
    try:
        user = passwords.check(target, str(request.data.get("password") or "")[:128])
    except passwords.LoginError as error:
        status = {"missing": 404, "wrong": 401, "locked": 429, "unset": 409, "temp": 409}[error.kind]
        return fail(str(error), status, request=request, reason=error.kind, wait=error.wait)
    return _signed_in(request, user, "password")


@api_view(["POST"])
@public
def code_start(request):
    """
    Sends a code: to open a shop (with the shops and the password, saved only
    once the code is confirmed), or to set or reset a password. A staff member
    invited by an owner uses the code from the invitation instead.
    """
    target = codes.clean_target(text(request, "target", 254))
    purpose = text(request, "purpose", 10)
    if purpose not in ("signup", "reset"):
        return fail("Sign in with your phone number or email and your password. Update the app if you do not see the password box.", 400, request=request)
    if not target:
        return fail("Type your phone number or email.", request=request)
    if limited(request, "code", 8, 900):
        return fail("Too many codes asked for. Please wait a few minutes.", 429, request=request)
    user = _account(target)
    config = PlatformSettings.load()
    answer = {"channel": "email" if is_email(target) else "sms", "minutes": config.code_minutes, "resend": config.resend_seconds, "invite": False}
    if purpose == "reset":
        if user is None:
            return fail("No Lejja account uses this number or email. Open your shop first.", 404, request=request, reason="missing")
        if codes.pending_invite(target) is not None:
            return ok({**answer, "invite": True}, "Use the temporary password from your invitation.", request=request)
        try:
            codes.send(target, "reset", user=user, lang=lang(request))
        except codes.CodeError as error:
            if not error.recent:
                return fail(str(error), 429, request=request, wait=error.wait)
        return ok(answer, "We sent a temporary password.", request=request)
    if not SiteSettings.load().signup_open:
        return fail("New shops cannot sign up right now. Please try again soon.", 403, request=request)
    if User.objects.filter(**{"email" if is_email(target) else "phone": target}).exists():
        return fail("This number or email already has a Lejja account. Sign in instead.", 409, request=request)
    name, shops = text(request, "name", 120), _shops_payload(request)
    if not name or not shops:
        return fail("Type your name and the shop's name.", request=request)
    payload = {"name": name, "shops": shops}
    try:
        codes.send(target, "signup", payload=payload, lang=lang(request))
    except codes.CodeError as error:
        if not error.recent:
            return fail(str(error), 429, request=request, wait=error.wait)
        from accounts.models import LoginCode

        LoginCode.objects.filter(target=target, purpose="signup", used_at__isnull=True).update(payload=payload)
    return ok(answer, "We sent a 6 digit code.", request=request)


def _signed_in(request, user, how):
    session, refresh = start_session(user, request, platform=text(request, "platform", 10), device_name=text(request, "device_name", 80),
                                     app_version=request.headers.get("X-App-Version", "")[:20])
    User.objects.filter(pk=user.pk).update(last_login=timezone.now())
    log(request._request, "signed_in", "Shop account", f"App, {how}", actor=user, platform=False)
    kept = keep(user)
    out = {**pair(session, refresh), "user": person(user), "shops": shops_of(user)}
    if kept:
        out["notice"] = tr("Welcome back. Your account will not be deleted.", lang(request))
    return ok(out)


@api_view(["POST"])
@public
def code_verify(request):
    """
    Two steps, like the web. Without a password: checks the temporary password
    and keeps it, answering next=password. With a password: spends it, then
    opens the account and its shops or sets the new password, and signs in.
    """
    target = codes.clean_target(text(request, "target", 254))
    purpose = text(request, "purpose", 10)
    if purpose not in ("signup", "reset"):
        return fail("Sign in with your phone number or email and your password. Update the app if you do not see the password box.", 400, request=request)
    if limited(request, "code-check", 20, 900):
        return fail("Too many attempts. Please wait a few minutes.", 429, request=request)
    typed = text(request, "code", 12)
    user = _account(target) if purpose == "reset" else None
    if purpose == "reset" and user is None:
        return fail("No Lejja account uses this number or email. Open your shop first.", 404, request=request, reason="missing")
    password = str(request.data.get("password") or "")[:128]
    if not password:
        try:
            codes.peek(target, ("signup",) if purpose == "signup" else ("reset", "invite"), typed)
        except codes.CodeError as error:
            return fail(str(error), 401 if not error.wait else 429, request=request, wait=error.wait)
        return ok({"next": "password"}, "Now choose your own password.", request=request)
    problem = passwords.problem(password, str(request.data.get("password2", password) or "")[:128], user)
    if problem:
        return fail(problem, request=request)
    try:
        record = codes.check_set(target, typed) if purpose == "reset" else codes.check(target, "signup", typed)
    except codes.CodeError as error:
        return fail(str(error), 401 if not error.wait else 429, request=request, wait=error.wait)
    if purpose == "reset":
        passwords.set_new(user, password)
        user.refresh_from_db()
        log(request._request, "changed", "Shop account", "Password set", actor=user, platform=False)
        return _signed_in(request, user, "new password")
    if User.objects.filter(**{"email" if is_email(target) else "phone": target}).exists():
        return fail("This number or email already has a Lejja account. Sign in instead.", 409, request=request)
    from shopapp.views_auth import create_owner

    user, made = create_owner(target, record, lang(request), password=password)
    for shop in made:
        log(request._request, "created", f"Shop: {shop.name}", f"New shop {shop.number}, trial started", actor=user, shop=shop, platform=False)
    return _signed_in(request, user, "new shop")


@api_view(["POST"])
@public
def refresh(request):
    session, raw = rotate(text(request, "refresh", 200), request)
    if session is None:
        return fail("Please sign in again.", 401, request=request)
    return ok(pair(session, raw))


@api_view(["POST"])
@signed_in
def signout(request):
    end(request.app_session, "signed out")
    log(request._request, "signed_out", "Shop account", "App", platform=False)
    return ok(message="Signed out.", request=request)


@api_view(["POST"])
@signed_in
def signout_everywhere(request):
    end_all(request.user, "signed out everywhere")
    log(request._request, "signed_out", "Shop account", "App, every device", platform=False)
    return ok(message="Signed out on every device.", request=request)


@api_view(["GET", "POST"])
@signed_in
def me(request):
    user = request.user
    if request.method == "POST":
        name = text(request, "name", 120)
        if name:
            user.name = name
        if request.data.get("lang") in ("en", "sw"):
            user.lang = request.data["lang"]
        if request.data.get("theme") in ("light", "dark"):
            user.theme = request.data["theme"]
        user.save(update_fields=["name", "lang", "theme"])
    return ok({"user": person(user), "shops": shops_of(user)})


@api_view(["POST"])
@signed_in
def shop_open(request):
    """An owner opens another shop under the same account. The owner's one plan covers it."""
    name = text(request, "name", 120)
    if not name:
        return fail("Type the shop's name.", request=request)
    if limited(request, "shop-open", 5, 3600):
        return fail("Too many attempts. Please wait a few minutes.", 429, request=request)
    from billing.services import can_add_shop

    allowed, why = can_add_shop(request.user)
    if not allowed:
        return fail(why, 402, request=request)
    sells = text(request, "sells", 9)
    shop = open_shop(request.user, name, text(request, "area", 120), sells if sells in ("retail", "wholesale", "both") else "both",
                     phone=request.user.phone or "", email=request.user.email or "")
    log(request._request, "created", f"Shop: {shop.name}", f"New shop {shop.number}", shop=shop, platform=False)
    return ok({"shops": shops_of(request.user)}, "The shop is ready.", 201, request=request)


@api_view(["POST"])
@signed_in
def account_delete(request):
    """Closes the account after the person types DELETE (or FUTA). Signing in within the grace days keeps it."""
    from accounts.closing import GRACE_DAYS, request_delete

    if text(request, "confirm", 10).upper() not in ("DELETE", "FUTA"):
        return fail("Type the word DELETE in capital letters.", request=request)
    log(request._request, "deleted", "Shop account", f"Asked to delete the account, erased after {GRACE_DAYS} days", actor=request.user, platform=False)
    when = request_delete(request.user)
    return ok({"delete_after": when.isoformat()})


@api_view(["GET"])
@signed_in
def voice_words(request):
    """The words the app listens for. Sent again only when something changed since the app's copy."""
    from voice.services import as_data, version

    current = version()
    if request.query_params.get("version") == current:
        return ok({"version": current, "changed": False})
    return ok({"version": current, "changed": True, "words": as_data()})
