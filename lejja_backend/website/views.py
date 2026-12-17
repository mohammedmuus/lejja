import json
import logging
import secrets

from django.conf import settings
from django.contrib import messages
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from audit.utils import client_ip, log
from billing.services import tiers
from lejja.i18n import tr
from lejja.ratelimit import over_limit
from reports.charts import spark
from siteconfig import policies
from siteconfig.models import ContactMessage, PlatformSettings, SiteSettings, Testimonial

from .forms import ContactForm, TestimonialForm, contact_stamp

logger = logging.getLogger(__name__)


def testimonial(request):
    """The page where a shop owner writes a few words about Lejja. Saved hidden until an admin makes it active."""
    form = TestimonialForm()
    if request.method == "POST":
        form = TestimonialForm(request.POST)
        if over_limit(f"testimonial:{client_ip(request)}", 3, 3600):
            messages.error(request, tr("Too many messages. Please wait a little.", request.lang))
        elif form.is_valid():
            d = form.cleaned_data
            Testimonial.objects.create(name=d["name"], shop=d["shop"], area=d["area"], message=d["message"])
            return redirect(f"{reverse('website:testimonial')}?sent=1")
        else:
            messages.error(request, tr("Please check the details and try again.", request.lang))
    return render(request, "site/testimonial.html", {"form": form, "stamp": contact_stamp(), "sent": request.GET.get("sent") == "1"})


def home(request):
    sent = False
    form = ContactForm()
    if request.method == "POST":
        form = ContactForm(request.POST)
        if over_limit(f"contact:{client_ip(request)}", 5, 3600):
            messages.error(request, tr("Too many messages. Please wait a little.", request.lang))
        elif form.is_valid():
            data = form.cleaned_data
            ContactMessage.objects.create(name=data["name"], phone=data["phone"], shop=data["shop"], message=data["message"])
            return redirect("/?sent=1#contact")
        else:
            messages.error(request, tr("Please check the details and try again.", request.lang))
    sent = request.GET.get("sent") == "1"
    wall = list(Testimonial.objects.filter(active=True).order_by("-approved_at", "-created_at")[:18])
    return render(request, "site/home.html", {"form": form, "stamp": contact_stamp(), "sent": sent, "tiers": tiers(), "wall": wall,
                                              "hero_spark": spark([0, 64, 150, 310, 420, 610, 770, 905, 1010, 1180, 1300, 1420, 1486],
                                                                  ["06:00", "09:00", "13:00", "18:00"], tr("Sales today", request.lang)),
                                              "trial_days": PlatformSettings.load().trial_days})


def privacy(request):
    site = SiteSettings.load()
    return render(request, "site/page.html", {"title": "Privacy", "body": policies.render(site.privacy_text or policies.PRIVACY, site)})


def terms(request):
    site = SiteSettings.load()
    return render(request, "site/page.html", {"title": "Terms", "body": policies.render(site.terms_text or policies.TERMS, site)})


def delete_account(request):
    """Public page for app stores and people who want to know how deletion works."""
    return render(request, "site/delete_account.html")


@require_POST
def prefs(request):
    """Language and light or dark. Kept on the account when signed in, and in a cookie for everyone."""
    nxt = request.POST.get("next", "/")
    if not url_has_allowed_host_and_scheme(nxt, {request.get_host()}, require_https=request.is_secure()):
        nxt = "/"
    response = redirect(nxt)
    lang, theme = request.POST.get("lang"), request.POST.get("theme")
    year = 60 * 60 * 24 * 365
    if lang in ("en", "sw"):
        response.set_cookie("lj_lang", lang, max_age=year, samesite="Lax", secure=settings.SESSION_COOKIE_SECURE)
    if theme in ("light", "dark"):
        response.set_cookie("lj_theme", theme, max_age=year, samesite="Lax", secure=settings.SESSION_COOKIE_SECURE)
    user = request.user
    if user.is_authenticated and (lang in ("en", "sw") or theme in ("light", "dark")):
        if lang in ("en", "sw"):
            user.lang = lang
        if theme in ("light", "dark"):
            user.theme = theme
        user.save(update_fields=["lang", "theme"])
    return response


def robots(request):
    lines = ["User-agent: *", "Disallow: /app/", "Disallow: /api/", "Disallow: /pay/", "Disallow: /tasks/", f"Sitemap: {settings.SITE_URL}/sitemap.xml"]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")


def sitemap(request):
    base = settings.SITE_URL
    urls = "".join(f"<url><loc>{base}{path}</loc></url>" for path in ("/", "/privacy/", "/terms/", "/account/delete/"))
    return HttpResponse(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
                        content_type="application/xml")


# Payments: only AzamPay's callback marks a payment as paid.
@csrf_exempt
@require_POST
def azampay_callback(request, token):
    from billing import azampay, services
    from billing.models import PlanPayment

    expected = azampay.callback_token()
    if not expected or not secrets.compare_digest(str(token), expected):
        raise Http404()
    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"ok": False}, status=400)
    external = str(data.get("utilityref") or data.get("externalreference") or data.get("externalId") or "")[:40]
    status = str(data.get("transactionstatus") or data.get("status") or "").lower()
    payment = PlanPayment.objects.filter(external_id=external).first()
    if payment is None:
        logger.warning("AzamPay callback for an unknown payment %s", external)
        return JsonResponse({"ok": True})
    if status in ("success", "successful", "completed"):
        services.confirm(payment, reference=str(data.get("reference") or data.get("transid") or "")[:60])
        log(request, "payment", f"Plan payment {payment.external_id}", f"TSh {payment.amount:,} confirmed by AzamPay", actor=None, shop=payment.shop)
    elif payment.state == "pending":
        payment.state, payment.note = "failed", str(data.get("message") or "Not paid")[:200]
        payment.save(update_fields=["state", "note"])
    return JsonResponse({"ok": True})


# Secret links for hosting without scheduled tasks. A free outside scheduler opens them.
JOBS = ("plan-reminders", "day-close", "backup", "sweep")


@require_GET
def task(request, job, key):
    if not settings.TASK_KEY or not secrets.compare_digest(str(key), settings.TASK_KEY) or job not in JOBS:
        raise Http404()
    if over_limit(f"task:{job}", 6, 3600):
        return JsonResponse({"ok": False, "error": "Too soon"}, status=429)
    from django.core.management import call_command

    name = {"plan-reminders": "plan_reminders", "day-close": "day_close_reminders", "backup": "nightly_backup", "sweep": "sweep"}[job]
    call_command(name)
    return JsonResponse({"ok": True, "job": job, "at": timezone.now().isoformat()})


# Error pages
def _error(request, status, title, text):
    return render(request, "error.html", {"status": status, "title": title, "text": text}, status=status)


def error_400(request, exception=None):
    return _error(request, 400, "Something was not right", "The page could not understand that request. Go back and try again.")


def error_403(request, exception=None):
    return _error(request, 403, "Not allowed", "You do not have permission to open this page.")


def error_404(request, exception=None):
    return _error(request, 404, "Page not found", "This page does not exist or has moved.")


def error_500(request):
    return _error(request, 500, "Something went wrong", "We could not finish that. Please try again in a moment.")


def csrf_failure(request, reason=""):
    return _error(request, 403, "Please try again", "The page was open for a long time. Go back, refresh the page and try again.")


def get_the_app(request):
    """
    The link to share for the app. Chat apps get the app download card; people land on the
    app section of the home page, where the download buttons are.
    """
    from lejja.share import PREVIEW_BOTS, preview_page

    if PREVIEW_BOTS.search(request.headers.get("User-Agent", "")):
        return HttpResponse(preview_page(request))
    return redirect(reverse("website:home") + "#app")
