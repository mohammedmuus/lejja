"""
The owner's pages across all their shops: the dashboard, adding a shop, staff
and the plan. Every query starts from the signed in owner's own shops, so
nothing from another owner's shop can be read or changed from here.
"""
import json

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from audit.utils import log
from billing import services as billing
from lejja.i18n import tr
from lejja.ratelimit import over_limit
from reports import pdf
from shops import overview, team
from shops.models import MENUS, ACTIONS
from shops.services import member_of, memberships, open_shop

from .views import first_page, paginate


def _t(request, value):
    return tr(value, request.lang)


def owner(request):
    """All shops at a glance: totals, each shop's figures, the sales trend, stock and expenses."""
    span = request.GET.get("span", "month")
    span = span if span in overview.SPANS else "month"
    shops = request.owned_shops
    view = overview.build(shops, span)
    q = request.GET.get("q", "").strip()[:60]
    rows = [r for r in view["rows"] if not q or q.lower() in r["shop"].name.lower() or q.lower() in (r["shop"].area or "").lower()
            or q.lower() in r["shop"].number.lower()]
    working = [m for m in memberships(request.user) if m.shop.owner_id != request.user.pk]
    return render(request, "owner/dashboard.html", {
        "v": view, "page": paginate(request, rows, 8), "q": q, "span": span, "spans": [(k, overview.LABELS[k]) for k in overview.SPANS],
        "working": working, "staff_count": len(team.people(request.user)),
    })


def owner_report(request):
    span = request.GET.get("span", "month")
    span = span if span in overview.SPANS else "month"
    if over_limit(f"owner-pdf:{request.user.pk}", 20, 3600):
        messages.error(request, _t(request, "Too many attempts. Please wait a few minutes."))
        return redirect("shopapp:owner")
    view = overview.build(request.owned_shops, span)
    data = pdf.owner_report(request.user, view, request.lang)
    log(request, "exported", "All shops report", f"PDF, {span}", platform=False)
    response = HttpResponse(data, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="Lejja all shops {timezone.localdate():%Y-%m-%d}.pdf"'
    response["Cache-Control"] = "private, no-store"
    return response


def owner_shop_new(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()[:120]
        sells = request.POST.get("sells", "both")
        if not name:
            messages.error(request, _t(request, "Type the shop's name."))
        elif over_limit(f"shop-open:{request.user.pk}", 5, 3600):
            messages.error(request, _t(request, "Too many attempts. Please wait a few minutes."))
        elif not billing.can_add_shop(request.user)[0]:
            messages.error(request, _t(request, billing.can_add_shop(request.user)[1]))
            return redirect("shopapp:owner_plan")
        else:
            shop = open_shop(request.user, name, request.POST.get("area", "").strip()[:120], sells if sells in ("retail", "wholesale", "both") else "both",
                             phone=request.user.phone or "", email=request.user.email or "")
            log(request, "created", f"Shop: {shop.name}", f"New shop {shop.number}", shop=shop, platform=False)
            messages.success(request, _t(request, "The shop is ready. Your plan covers it."))
            return redirect("shopapp:owner")
    return render(request, "owner/shop_new.html", {})


def owner_staff(request):
    q = request.GET.get("q", "").strip()[:60]
    rows = team.people(request.user, q)
    return render(request, "owner/staff.html", {"page": paginate(request, rows, 12), "q": q})


def _form_context(request, person=None, picked=None, role="cashier", rights=None):
    from shops.models import ROLE_DEFAULTS

    return {"person": person, "shops": request.owned_shops, "picked": {str(i) for i in (picked or [])}, "role": role,
            "rights": set(rights if rights is not None else ROLE_DEFAULTS[role]), "roles": team.STAFF_ROLES, "menus": MENUS, "actions": ACTIONS,
            "defaults": json.dumps(ROLE_DEFAULTS)}


def owner_staff_form(request, public_id=None):
    person = team.person(request.user, public_id) if public_id else None
    if public_id and person is None:
        return render(request, "shop/denied.html", status=403)
    if request.method == "POST":
        if over_limit(f"staff-save:{request.user.pk}", 60, 3600):
            messages.error(request, _t(request, "Too many attempts. Please wait a few minutes."))
            return redirect("shopapp:owner_staff")
        try:
            user, invited = team.save(request.user, name=request.POST.get("name", ""), contact=request.POST.get("contact", ""),
                                      shop_ids=request.POST.getlist("shops"), role=request.POST.get("role", ""),
                                      rights=request.POST.getlist("rights"), user=person, lang=request.lang)
        except team.TeamError as error:
            messages.error(request, _t(request, str(error)))
            return render(request, "owner/staff_form.html", {
                **_form_context(request, person, request.POST.getlist("shops"), request.POST.get("role", "cashier") or "cashier", request.POST.getlist("rights")),
                "name": request.POST.get("name", ""), "contact": request.POST.get("contact", "")})
        log(request, "changed", f"Staff: {user}", f"{len(request.POST.getlist('shops'))} shops", platform=False)
        if invited:
            messages.success(request, _t(request, "Saved. We sent them a temporary password and the sign in link."))
        else:
            messages.success(request, _t(request, "Saved."))
        return redirect("shopapp:owner_staff")
    if person is None:
        return render(request, "owner/staff_form.html", _form_context(request, picked=[s.pk for s in request.owned_shops[:1]]))
    row = next((r for r in team.people(request.user) if r["user"].pk == person.pk), None)
    return render(request, "owner/staff_form.html", {
        **_form_context(request, person, [s.pk for s in row["shops"]] if row else [], row["role"] if row else "cashier", row["rights"] if row else None),
        "name": person.name, "contact": person.email or person.phone_display})


@require_POST
def owner_staff_remove(request, public_id):
    person = team.person(request.user, public_id)
    if person is None:
        return render(request, "shop/denied.html", status=403)
    team.remove(request.user, person)
    log(request, "changed", f"Staff: {person}", "Removed from every shop", platform=False)
    messages.success(request, _t(request, "Removed from your shops."))
    return redirect("shopapp:owner_staff")


@require_POST
def owner_staff_invite(request, public_id):
    person = team.person(request.user, public_id)
    if person is None:
        return render(request, "shop/denied.html", status=403)
    if team.invite(request.user, person, [r for r in request.owned_shops], request.lang):
        messages.success(request, _t(request, "We sent them a new temporary password."))
    else:
        messages.error(request, _t(request, "Wait a moment before asking for a new code."))
    return redirect("shopapp:owner_staff")


def owner_plan(request):
    """The plan page, from the owner's first shop. One plan covers all the owner's shops."""
    from .context import _owner_nav
    from .views import plan

    shop = request.owned_shops[0]
    request.shop, request.member = shop, member_of(request.user, shop.pk)
    return plan(request, "owner/base.html", {"owner_nav": _owner_nav(request), "shop_plan": request.plan})


def choose(request):
    """A staff member who works in more than one shop picks where to work."""
    places = list(memberships(request.user))
    if not places:
        return redirect(reverse("shopapp:signin") + "?tab=signin")
    if len(places) == 1 and not request.user.owned_shops.filter(state="active").exists():
        request.session["shop"] = str(places[0].shop_id)
        return redirect(first_page(places[0]))
    return render(request, "owner/choose.html", {"places": places})
