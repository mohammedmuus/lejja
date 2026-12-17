from django.contrib import messages
from django.contrib.auth import login, logout
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts import codes, passwords
from accounts.closing import keep
from accounts.models import User
from audit.utils import log
from lejja.i18n import tr
from lejja.ratelimit import over_limit
from shops.phones import is_email, mask_email, masked
from shops.services import member_of, open_shop
from siteconfig.models import PlatformSettings, SiteSettings

BACKEND = "django.contrib.auth.backends.ModelBackend"


MAX_SHOPS = 10
KNOWN = "lj_known"


def _ip(request):
    return request.META.get("REMOTE_ADDR", "")


def _account(target):
    return passwords.account(target)


def _tab(request):
    """Open your shop for new visitors; Sign in for people who signed in on this device before or were sent here."""
    if request.GET.get("tab") in ("signin", "signup"):
        return request.GET["tab"]
    return "signin" if request.COOKIES.get(KNOWN) or request.GET.get("next") or request.GET.get("out") else "signup"


def _trial_shops():
    """A new account starts on the trial with the Bronze number of shops."""
    from siteconfig.models import PlatformSettings

    return min(MAX_SHOPS, PlatformSettings.load().bronze_shops)


def _shops_from(post):
    """The shops typed on the open-your-shop form: one row per shop, up to ten."""
    names, areas, sells = post.getlist("shop_name"), post.getlist("area"), post.getlist("sells_list") or post.getlist("sells")
    rows = []
    for i, name in enumerate(names[:_trial_shops()]):
        name = name.strip()[:120]
        if not name:
            continue
        sell = sells[i] if i < len(sells) else "both"
        rows.append({"name": name, "area": (areas[i] if i < len(areas) else "").strip()[:120], "sells": sell if sell in ("retail", "wholesale", "both") else "both"})
    return rows


def signin(request):
    if request.user.is_authenticated and not request.user.is_staff:
        return redirect("shopapp:home")
    tab = _tab(request)
    if request.method != "POST":
        return render(request, "shop/signin.html", {"tab": tab, "form": {"shops": [{"sells": "both"}]}})
    target = codes.clean_target(request.POST.get("target", ""))
    shown = request.POST.get("target", "")[:254]
    error, kind = "", ""
    if not target:
        error = "Type your phone number or email."
    elif over_limit(f"web-signin:{_ip(request)}", 20, 900):
        error = "Too many attempts. Please wait a few minutes."
    else:
        try:
            user = passwords.check(target, request.POST.get("password", ""))
            return _finish(request, user, "password")
        except passwords.LoginError as exc:
            error, kind = str(exc), exc.kind
    if kind == "unset":
        return _send_set_code(request, target, notice=error)
    if kind == "temp":
        # The temporary password from the invitation is right: keep it on the server and ask for their own password.
        response = _start(request, target, "reset")
        request.session["temp_code"] = request.POST.get("password", "")[:20]
        messages.info(request, tr(error, request.lang))
        return response
    messages.error(request, tr(error, request.lang))
    return render(request, "shop/signin.html", {"tab": "signin", "target": shown, "missing": kind == "missing", "form": {"shops": [{"sells": "both"}]}})


def signup(request):
    site = SiteSettings.load()
    if request.method != "POST":
        return render(request, "shop/signin.html", {"tab": "signup", "form": {"shops": [{"sells": "both"}]}})
    data = {k: request.POST.get(k, "").strip()[:254] for k in ("name", "target")}
    shops = _shops_from(request.POST)
    target = codes.clean_target(data["target"])
    error = ""
    if not site.signup_open:
        error = "New shops cannot sign up right now. Please try again soon."
    elif not data["name"][:120] or not shops:
        error = "Type your name and the shop's name."
    elif not target:
        error = "Type your phone number or email."
    elif User.objects.filter(**{"email" if is_email(target) else "phone": target}).exists():
        error = "This number or email already has a Lejja account. Sign in instead."
    if not error and over_limit(f"web-code:{_ip(request)}", 10, 900):
        error = "Too many codes asked for. Please wait a few minutes."
    if not error:
        payload = {"name": data["name"][:120], "shops": shops}
        try:
            codes.send(target, "signup", payload=payload, lang=request.lang)
            return _start(request, target, "signup")
        except codes.CodeError as exc:
            if exc.recent:
                from accounts.models import LoginCode

                LoginCode.objects.filter(target=target, purpose="signup", used_at__isnull=True).update(payload=payload)
                return _start(request, target, "signup")
            error = str(exc)
    messages.error(request, tr(error, request.lang))
    return render(request, "shop/signin.html", {"tab": "signup", "form": {**data, "shops": shops or [{"sells": "both"}]}})


def _start(request, target, purpose):
    if request.session.get("code_target") != target:
        request.session.pop("temp_code", None)
    request.session["code_target"] = target
    request.session["code_purpose"] = purpose
    return redirect("shopapp:code")


def _send_set_code(request, target, notice=""):
    """Starts setting a password: uses a working invitation if there is one, else sends a new code."""
    user = _account(target)
    if user is None:
        messages.error(request, tr("No Lejja account uses this number or email. Open your shop first.", request.lang))
        return redirect(reverse("shopapp:signin") + "?tab=signup")
    if notice:
        messages.info(request, tr(notice, request.lang))
    if codes.pending_invite(target) is None:
        try:
            codes.send(target, "reset", user=user, lang=request.lang)
        except codes.CodeError as exc:
            if not exc.recent:
                messages.error(request, tr(str(exc), request.lang))
                return redirect(reverse("shopapp:password") + f"?to={target}")
    else:
        messages.info(request, tr("Use the temporary password from your invitation.", request.lang))
    return _start(request, target, "reset")


def password(request):
    """First time or forgot password: the person types their phone or email and gets a code."""
    if request.method == "POST":
        target = codes.clean_target(request.POST.get("target", ""))
        if not target:
            messages.error(request, tr("Type your phone number or email.", request.lang))
        elif over_limit(f"web-code:{_ip(request)}", 10, 900):
            messages.error(request, tr("Too many codes asked for. Please wait a few minutes.", request.lang))
        else:
            return _send_set_code(request, target)
    return render(request, "shop/password.html", {"target": request.GET.get("to", "")[:254]})


def code(request):
    """
    Two steps. First the temporary password we sent (or the one from an
    invitation); it is checked but kept. Then the person chooses their own
    password, and only then is it spent and the account opened or updated.
    """
    target, purpose = request.session.get("code_target"), request.session.get("code_purpose")
    if not target or purpose not in ("signup", "reset"):
        return redirect("shopapp:signin")
    config = PlatformSettings.load()
    shown = mask_email(target) if is_email(target) else masked(target)
    invite = purpose == "reset" and codes.pending_invite(target) is not None
    temp = request.session.get("temp_code") or ""
    context = {"shown": shown, "channel": "email" if is_email(target) else "sms", "minutes": config.code_minutes, "wait": config.resend_seconds,
               "purpose": purpose, "invite": invite, "temp": bool(temp)}
    if request.method != "POST":
        return render(request, "shop/code.html", context)
    if request.POST.get("action") == "resend":
        request.session.pop("temp_code", None)
        try:
            from accounts.models import LoginCode

            if purpose == "reset":
                codes.send(target, "reset", user=_account(target), lang=request.lang)
            else:
                previous = LoginCode.objects.filter(target=target, purpose="signup").order_by("-created_at").first()
                codes.send(target, "signup", payload=previous.payload if previous else None, lang=request.lang)
            messages.success(request, tr("We sent a new temporary password.", request.lang))
        except codes.CodeError as error:
            context["wait"] = error.wait
            messages.error(request, tr(str(error), request.lang))
        return render(request, "shop/code.html", {**context, "invite": False, "temp": False})
    if over_limit(f"web-check:{_ip(request)}", 25, 900):
        messages.error(request, tr("Too many attempts. Please wait a few minutes.", request.lang))
        return render(request, "shop/code.html", {**context, "wait": 0})
    if not temp:
        # Step one: the temporary password, checked without spending it.
        typed = request.POST.get("code", "")[:20]
        try:
            codes.peek(target, ("signup",) if purpose == "signup" else ("reset", "invite"), typed)
        except codes.CodeError as error:
            messages.error(request, tr(str(error), request.lang))
            return render(request, "shop/code.html", {**context, "wait": 0})
        request.session["temp_code"] = typed
        return redirect("shopapp:code")
    # Step two: their own password.
    user = _account(target) if purpose == "reset" else None
    if purpose == "reset" and user is None:
        messages.error(request, tr("No Lejja account uses this number or email. Open your shop first.", request.lang))
        return redirect(reverse("shopapp:signin") + "?tab=signup")
    password = request.POST.get("password", "")
    problem = passwords.problem(password, request.POST.get("password2", ""), user)
    if problem:
        messages.error(request, tr(problem, request.lang))
        return render(request, "shop/code.html", {**context, "wait": 0})
    try:
        record = codes.check_set(target, temp) if purpose == "reset" else codes.check(target, "signup", temp)
    except codes.CodeError as error:
        request.session.pop("temp_code", None)
        messages.error(request, tr(str(error), request.lang))
        return render(request, "shop/code.html", {**context, "temp": False, "wait": 0})
    request.session.pop("temp_code", None)
    if purpose == "reset":
        passwords.set_new(user, password)
        user.refresh_from_db()
        log(request, "changed", "Shop account", "Password set", actor=user, platform=False)
        messages.success(request, tr("Your password is set.", request.lang))
        return _finish(request, user, "new password")
    if User.objects.filter(**{"email" if is_email(target) else "phone": target}).exists():
        messages.error(request, tr("This number or email already has a Lejja account. Sign in instead.", request.lang))
        return redirect(reverse("shopapp:signin") + "?tab=signin")
    user, made = create_owner(target, record, request.lang, request.theme, password=password)
    for shop in made:
        log(request, "created", f"Shop: {shop.name}", f"New shop {shop.number}, trial started", actor=user, shop=shop, platform=False)
    if len(made) == 1:
        request.session["shop"] = str(made[0].pk)
    return _finish(request, user, "new shop", welcome=len(made) == 1)


def create_owner(target, record, lang, theme="", password=""):
    """The account, with the password the owner chose, and shops from a confirmed temporary password. The saved details are wiped once used."""
    from accounts.models import LoginCode

    data = record.payload or {}
    rows = data.get("shops") or ([{"name": data.get("shop_name", ""), "area": data.get("area", ""), "sells": data.get("sells", "both")}]
                                 if data.get("shop_name") else [])
    with transaction.atomic():
        fields = {"email": target} if is_email(target) else {"phone": target}
        user = User.objects.create_user(name=data.get("name", "")[:120], lang=lang, theme=theme, **fields)
        if password:
            user.set_password(password)
            user.save(update_fields=["password"])
        made = [open_shop(user, r.get("name", "")[:120], r.get("area", "")[:120], r.get("sells", "both"), phone=fields.get("phone", ""),
                          email=fields.get("email", "")) for r in rows[:_trial_shops()] if r.get("name")]
        LoginCode.objects.filter(pk=record.pk).update(payload={})
    return user, made


def _finish(request, user, how, welcome=False):
    shop = request.session.get("shop")
    request.session.cycle_key()
    login(request, user, backend=BACKEND)
    request.session["mark"] = user.session_mark
    if keep(user):
        messages.success(request, tr("Welcome back. Your account will not be deleted.", request.lang))
    if shop:
        request.session["shop"] = shop
    for key in ("code_target", "code_purpose", "temp_code"):
        request.session.pop(key, None)
    if user.lang:
        request.lang = user.lang
    log(request, "signed_in", "Shop account", f"Computer, {how}", actor=user, platform=False)
    if welcome:
        response = redirect("shopapp:welcome")
    else:
        nxt = request.GET.get("next", "")
        if nxt and url_has_allowed_host_and_scheme(nxt, {request.get_host()}) and nxt.startswith("/app/") and not nxt.startswith("/app/signout"):
            response = redirect(nxt)
        else:
            response = redirect("shopapp:home")
    response.set_cookie(KNOWN, "1", max_age=365 * 24 * 3600, samesite="Lax", secure=request.is_secure(), httponly=True)
    return response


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
    lang = request.lang
    logout(request)
    messages.success(request, tr("Signed out successfully.", lang))
    return redirect(reverse("shopapp:signin") + "?tab=signin&out=1")


@require_POST
def switch(request):
    """Enters one of the person's shops. Only a shop they work in or own can be chosen."""
    from .views import first_page

    member = member_of(request.user, request.POST.get("shop", "")) if request.POST.get("shop") else None
    if member is None or member.shop.state != "active":
        messages.error(request, tr("You do not work in this shop.", request.lang))
        return redirect("shopapp:home")
    request.session["shop"] = str(member.shop_id)
    return redirect(first_page(member))
