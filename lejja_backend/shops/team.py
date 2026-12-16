"""
The owner's people across all their shops. An owner adds a staff member once
with a name and a phone number or email, picks the shops they work in and the
menus they may open. Every check here is limited to shops the owner owns, so an
owner can never reach another owner's shop or staff.
"""
from django.conf import settings
from django.db import transaction
from django.urls import reverse

from accounts import codes
from accounts.models import INVITE_HOURS, User
from shops.phones import is_email, normalise

from .models import RIGHTS, ROLE_DEFAULTS, ROLES, Member, Shop

STAFF_ROLES = [r for r in ROLES if r[0] != "owner"]


class TeamError(Exception):
    pass


def owned(owner):
    """The owner's shops that are open or paused, newest last."""
    return Shop.objects.filter(owner=owner).exclude(state="closing").order_by("created_at")


def owns(owner):
    return Shop.objects.filter(owner=owner, state="active").exists()


def people(owner, query=""):
    """Staff of the owner's shops, each with the shops they work in."""
    shops = list(owned(owner))
    rows = {}
    members = (Member.objects.filter(shop__in=shops, active=True).exclude(role="owner").exclude(user=owner)
               .select_related("user", "shop").order_by("user__name"))
    for m in members:
        row = rows.setdefault(m.user_id, {"user": m.user, "role": m.role, "rights": m.allowed, "shops": [], "members": []})
        row["shops"].append(m.shop)
        row["members"].append(m)
    out = list(rows.values())
    query = (query or "").strip().lower()
    if query:
        out = [r for r in out if query in (r["user"].name or "").lower() or query in (r["user"].email or "") or query in (r["user"].phone or "")
               or any(query in s.name.lower() for s in r["shops"])]
    for r in out:
        r["role_label"] = dict(ROLES).get(r["role"], r["role"])
        r["ready"] = r["user"].has_usable_password()
    return out


def person(owner, public_id):
    """One staff member of the owner's shops, or None. Never someone who only works for another owner."""
    shops = owned(owner)
    member = Member.objects.filter(shop__in=shops, user__public_id=public_id).exclude(role="owner").exclude(user=owner).select_related("user").first()
    return member.user if member else None


def clean_rights(rights, role):
    names = dict(RIGHTS)
    picked = [r for r in (rights or []) if r in names]
    return picked if picked else list(ROLE_DEFAULTS.get(role, ["sell"]))


def _target(contact):
    contact = (contact or "").strip()
    return contact.lower() if is_email(contact) else normalise(contact)


def invite(owner, user, shops, lang="sw"):
    """Sends the staff member a temporary password and the sign in link. Signing in with it asks them to choose their own."""
    target = user.email or user.phone
    names = ", ".join(s.name for s in shops[:3]) + ("" if len(shops) <= 3 else "...")
    link = settings.SITE_URL.rstrip("/") + reverse("shopapp:signin") + "?tab=signin"
    try:
        codes.send(target, "invite", user=user, lang=user.lang or lang,
                   extra={"owner": owner.name, "shops": names, "link": link, "hours": INVITE_HOURS})
    except codes.CodeError:
        return False
    return True


@transaction.atomic
def save(owner, *, name="", contact="", shop_ids=(), role="cashier", rights=(), user=None, lang="sw"):
    """
    Adds or changes a staff member. Returns (user, invited). The shops must all
    belong to the owner; any shop of the owner not picked loses the person.
    """
    if role not in dict(STAFF_ROLES):
        raise TeamError("Choose a role.")
    mine = {str(s.pk): s for s in owned(owner)}
    picked = [mine[str(i)] for i in shop_ids if str(i) in mine]
    if not picked:
        raise TeamError("Pick at least one of your shops.")
    rights = clean_rights(rights, role)
    invited = False
    if user is None:
        target = _target(contact)
        name = (name or "").strip()[:120]
        if not target or not name:
            raise TeamError("Type the person's name and phone number or email.")
        field = "email" if is_email(target) else "phone"
        user = User.objects.filter(**{field: target}).first()
        if user is not None and (user.is_staff or user.pk == owner.pk):
            raise TeamError("This number or email cannot be added.")
        if user is None:
            user = User.objects.create_user(name=name, lang=lang, **{field: target})
    elif name:
        user.name = name.strip()[:120]
        user.save(update_fields=["name"])
    for shop in mine.values():
        member = Member.objects.filter(shop=shop, user=user).first()
        if member is not None and member.is_owner:
            continue
        if shop in picked:
            if member is None:
                Member.objects.create(shop=shop, user=user, role=role, rights=rights)
            else:
                member.role, member.rights, member.active, member.removed_at = role, rights, True, None
                member.save()
        elif member is not None and member.active:
            member.remove()
    if not user.has_usable_password():
        invited = invite(owner, user, picked, lang)
    return user, invited


def remove(owner, user):
    """Takes the person out of every shop of this owner. Their work stays in the books."""
    for member in Member.objects.filter(shop__in=owned(owner), user=user, active=True).exclude(role="owner"):
        member.remove()
