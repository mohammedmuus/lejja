from django.contrib import messages
from django.contrib.auth import login, logout
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts import codes
from accounts.closing import keep
from accounts.models import User
from audit.utils import log
from lejja.i18n import tr
from lejja.ratelimit import over_limit
from shops.phones import is_email, mask_email, masked
from shops.services import member_of, open_shop
from siteconfig.models import PlatformSettings, SiteSettings

BACKEND = "django.contrib.auth.backends.ModelBackend"


def _ip(request):
    return request.META.get("REMOTE_ADDR", "")


def _account(target):
    field = "email" if is_email(target) else "phone"
    return User.objects.filter(**{field: target}, is_active=True, is_staff=False).first()


def _start(request, target, purpose):
    request.session["code_target"] = target
    request.session["code_purpose"] = purpose
    return redirect("shopapp:code")


def signin(request):
    if request.user.is_authenticated and not request.user.is_staff:
        return redirect("shopapp:sell")
    if request.method == "POST":
        target = codes.clean_target(request.POST.get("target", ""))
        if not target:
            messages.error(request, tr("Type your phone number or email.", request.lang))
        elif over_limit(f"web-code:{_ip(request)}", 10, 900):
            messages.error(request, tr("Too many codes asked for. Please wait a few minutes.", request.lang))
        else:
            user = _account(target)
            if user is not None:
                try:
                    codes.send(target, "signin", user=user, lang=request.lang)
                except codes.CodeError as error:
                    if error.recent:
                        return _start(request, target, "signin")
                    messages.error(request, tr(str(error), request.lang))
                    return render(request, "shop/signin.html", {"tab": "signin", "target": request.POST.get("target", "")})
            return _start(request, target, "signin")
    return render(request, "shop/signin.html", {"tab": "signin"})


def signup(request):
    site = SiteSettings.load()
    if request.method == "POST":
        data = {k: request.POST.get(k, "").strip()[:120] for k in ("name", "shop_name", "area", "sells", "target")}
        target = codes.clean_target(data["target"])
        error = ""
        if not site.signup_open:
            error = "New shops cannot sign up right now. Please try again soon."
        elif not data["name"] or not data["shop_name"]:
            error = "Type your name and the shop's name."
        elif not target:
            error = "Type your phone number or email."
        elif _account(target) is not None or User.objects.filter(**{"email" if is_email(target) else "phone": target}).exists():
            error = "This number or email already has a Lejja account. Sign in instead."
        elif over_limit(f"web-code:{_ip(request)}", 10, 900):
            error = "Too many codes asked for. Please wait a few minutes."
        if not error:
            payload = {"name": data["name"], "shop_name": data["shop_name"], "area": data["area"],
                       "sells": data["sells"] if data["sells"] in ("retail", "wholesale", "both") else "both"}
            try:
                codes.send(target, "signup", payload=payload, lang=request.lang)
                return _start(request, target, "signup")
            except codes.CodeError as exc:
                error = str(exc)
        messages.error(request, tr(error, request.lang))
        return render(request, "shop/signin.html", {"tab": "signup", "form": data})
    return render(request, "shop/signin.html", {"tab": "signup", "form": {"sells": "both"}})


def code(request):
    target, purpose = request.session.get("code_target"), request.session.get("code_purpose")
    if not target:
        return redirect("shopapp:signin")
    config = PlatformSettings.load()
    shown = mask_email(target) if is_email(target) else masked(target)
    context = {"shown": shown, "channel": "email" if is_email(target) else "sms", "minutes": config.code_minutes, "wait": config.resend_seconds}
    if request.method == "POST":
        if request.POST.get("action") == "resend":
            try:
                user = _account(target)
                if purpose == "signin" and user is None:
                    pass
                else:
                    from accounts.models import LoginCode

                    previous = LoginCode.objects.filter(target=target, purpose=purpose).order_by("-created_at").first()
                    codes.send(target, purpose, user=user, payload=previous.payload if previous else None, lang=request.lang)
                messages.success(request, tr("We sent a new code.", request.lang))
            except codes.CodeError as error:
                context["wait"] = error.wait
                messages.error(request, tr(str(error), request.lang))
            return render(request, "shop/code.html", context)
        if over_limit(f"web-check:{_ip(request)}", 25, 900):
            messages.error(request, tr("Too many attempts. Please wait a few minutes.", request.lang))
            return render(request, "shop/code.html", {**context, "wait": 0})
        try:
            record = codes.check(target, purpose, request.POST.get("code", ""))
        except codes.CodeError as error:
            messages.error(request, tr(str(error), request.lang))
            return render(request, "shop/code.html", {**context, "wait": 0})
        if purpose == "signin":
            user = _account(target)
            if user is None:
                messages.error(request, tr("That code is not right. Check it and try again.", request.lang))
                return render(request, "shop/code.html", {**context, "wait": 0})
            return _finish(request, user, "code")
        if User.objects.filter(**{"email" if is_email(target) else "phone": target}).exists():
            messages.error(request, tr("This number or email already has a Lejja account. Sign in instead.", request.lang))
            return redirect("shopapp:signin")
        data = record.payload or {}
        with transaction.atomic():
            fields = {"email": target} if is_email(target) else {"phone": target}
            user = User.objects.create_user(name=data.get("name", ""), lang=request.lang, theme=request.theme, **fields)
            shop = open_shop(user, data.get("shop_name", ""), data.get("area", ""), data.get("sells", "both"), phone=fields.get("phone", ""),
                             email=fields.get("email", ""))
        log(request, "created", f"Shop: {shop.name}", f"New shop {shop.number}, trial started", actor=user, shop=shop, platform=False)
        request.session["shop"] = str(shop.pk)
        return _finish(request, user, "new shop", welcome=True)
    return render(request, "shop/code.html", context)


def _finish(request, user, how, welcome=False):
    shop = request.session.get("shop")
    request.session.cycle_key()
    login(request, user, backend=BACKEND)
    request.session["mark"] = user.session_mark
    if keep(user):
        messages.success(request, tr("Welcome back. Your account will not be deleted.", request.lang))
    if shop:
        request.session["shop"] = shop
    for key in ("code_target", "code_purpose"):
        request.session.pop(key, None)
    if user.lang:
        request.lang = user.lang
    log(request, "signed_in", "Shop account", f"Computer, {how}", actor=user, platform=False)
    if welcome:
        return redirect("shopapp:welcome")
    nxt = request.GET.get("next", "")
    if nxt and url_has_allowed_host_and_scheme(nxt, {request.get_host()}) and nxt.startswith("/app/"):
        return redirect(nxt)
    return redirect("shopapp:sell")


def account_delete(request):
    """Confirm, then close the account. Signing in again within the grace days keeps it."""
    from accounts.closing import GRACE_DAYS, request_delete

    owned = request.user.owned_shops.exclude(state="closing")
    if request.method == "POST":
        word = request.POST.get("confirm", "").strip().upper()
        if word not in ("DELETE", "FUTA"):
            return render(request, "shop/account_delete.html", {"owned": owned, "days": GRACE_DAYS, "error": True})
        user = request.user
        log(request, "deleted", "Shop account", f"Asked to delete the account, erased after {GRACE_DAYS} days", actor=user, platform=False)
        request_delete(user)
        logout(request)
        messages.success(request, tr("Your account is closed. Sign in within 30 days if you change your mind.", request.lang))
        return redirect("shopapp:signin")
    return render(request, "shop/account_delete.html", {"owned": owned, "days": GRACE_DAYS})


@require_POST
def signout(request):
    if request.user.is_authenticated:
        log(request, "signed_out", "Shop account", "Computer", platform=False)
    logout(request)
    return redirect("website:home")


@require_POST
def switch(request):
    member = member_of(request.user, request.POST.get("shop", "")) if request.POST.get("shop") else None
    if member is not None:
        request.session["shop"] = str(member.shop_id)
    return redirect("shopapp:sell")
