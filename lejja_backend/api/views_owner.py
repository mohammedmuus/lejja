"""
The owner's calls from the app: all shops at a glance, the PDF across all
shops, and staff for every shop. The account must own an open shop, and every
query starts from that owner's own shops.
"""
from django.core.paginator import Paginator
from django.urls import reverse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import BasePermission

from api.models import DownloadTicket
from audit.utils import log
from billing.services import plan_for
from lejja.i18n import tr
from shops import overview, team
from shops.models import ACTIONS, MENUS, ROLE_DEFAULTS
from siteconfig.models import PlatformSettings

from . import serial
from .base import fail, lang, limited, ok, text


class IsOwnerAccount(BasePermission):
    message = "Only a shop owner can do this."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active and not user.is_staff):
            return False
        request.owned = list(team.owned(user).filter(state="active"))
        return bool(request.owned)


def owner_only(view):
    return permission_classes([IsOwnerAccount])(view)


def _page(request, items, size):
    try:
        number = max(1, int(request.query_params.get("page", "1")))
    except ValueError:
        number = 1
    pages = Paginator(items, size)
    page = pages.get_page(number)
    return list(page.object_list), {"page": page.number, "pages": pages.num_pages, "count": pages.count}


@api_view(["GET"])
@owner_only
def overview_view(request):
    span = request.query_params.get("span", "month")
    span = span if span in overview.SPANS else "month"
    data = overview.as_data(overview.build(request.owned, span))
    q = (request.query_params.get("q") or "").strip().lower()[:60]
    shops = [s for s in data["shops"] if not q or q in s["name"].lower() or q in (s["area"] or "").lower() or q in s["number"].lower()]
    data["shops"], data["paging"] = _page(request, shops, 10)
    data["spans"] = [{"key": k, "label": tr(overview.LABELS[k], lang(request))} for k in overview.SPANS]
    data["plan"] = serial.plan(plan_for(request.user), PlatformSettings.load().monthly_price)
    data["staff_count"] = len(team.people(request.user))
    return ok(data)


@api_view(["POST"])
@owner_only
def report_ticket(request):
    span = text(request, "span", 6)
    span = span if span in overview.SPANS else "month"
    if limited(request, "owner-pdf", 20, 3600):
        return fail("Too many attempts. Please wait a few minutes.", 429, request=request)
    ticket = DownloadTicket.objects.create(user=request.user, shop=request.owned[0], params={"kind": "owner", "span": span, "lang": lang(request)})
    return ok({"url": request.build_absolute_uri(reverse("api:download", args=[ticket.pk]))})


def _person(row):
    u = row["user"]
    return {"id": str(u.public_id), "name": u.name, "phone": u.phone or "", "email": u.email or "", "role": row["role"], "rights": row["rights"],
            "shops": [str(s.pk) for s in row["shops"]], "shop_names": [s.name for s in row["shops"]], "ready": row["ready"]}


@api_view(["GET", "POST"])
@owner_only
def staff(request):
    """GET lists the owner's staff with the choices for the form. POST adds or changes one person."""
    if request.method == "POST":
        if limited(request, "staff-save", 60, 3600):
            return fail("Too many attempts. Please wait a few minutes.", 429, request=request)
        person = team.person(request.user, text(request, "id", 40)) if text(request, "id", 40) else None
        if text(request, "id", 40) and person is None:
            return fail("This person does not work in your shops.", 404, request=request)
        shops = request.data.get("shops") if isinstance(request.data.get("shops"), list) else []
        rights = request.data.get("rights") if isinstance(request.data.get("rights"), list) else []
        try:
            user, invited = team.save(request.user, name=text(request, "name", 120), contact=text(request, "contact", 254), shop_ids=[str(s) for s in shops],
                                      role=text(request, "role", 8), rights=[str(r) for r in rights], user=person, lang=lang(request))
        except team.TeamError as error:
            return fail(str(error), request=request)
        log(request._request, "changed", f"Staff: {user}", f"{len(shops)} shops", platform=False)
        return ok({"invited": invited}, "Saved. We sent them a temporary password and the sign in link." if invited else "Saved.", request=request)
    q = (request.query_params.get("q") or "")[:60]
    rows, paging = _page(request, team.people(request.user, q), 15)
    lg = lang(request)
    return ok({
        "staff": [_person(r) for r in rows], "paging": paging,
        "shops": [{"id": str(s.pk), "name": s.name, "area": s.area} for s in request.owned],
        "roles": [{"key": k, "label": tr(v, lg)} for k, v in team.STAFF_ROLES],
        "menus": [{"key": k, "label": tr(v, lg)} for k, v in MENUS], "actions": [{"key": k, "label": tr(v, lg)} for k, v in ACTIONS],
        "defaults": ROLE_DEFAULTS,
    })


@api_view(["POST"])
@owner_only
def staff_remove(request, public_id):
    person = team.person(request.user, public_id)
    if person is None:
        return fail("This person does not work in your shops.", 404, request=request)
    team.remove(request.user, person)
    log(request._request, "changed", f"Staff: {person}", "Removed from every shop", platform=False)
    return ok(message="Removed from your shops.", request=request)


@api_view(["POST"])
@owner_only
def staff_invite(request, public_id):
    person = team.person(request.user, public_id)
    if person is None:
        return fail("This person does not work in your shops.", 404, request=request)
    if not team.invite(request.user, person, request.owned, lang(request)):
        return fail("Wait a moment before asking for a new code.", 429, request=request)
    return ok(message="We sent them a new temporary password.", request=request)
