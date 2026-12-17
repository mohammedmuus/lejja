import secrets
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from audit.utils import log
from shops.phones import normalise

from . import azampay
from .models import PROVIDERS, TIERS, PlanPayment, Subscription


class BillingError(Exception):
    pass


def settings_():
    from siteconfig.models import PlatformSettings

    return PlatformSettings.load()


def tiers():
    """Bronze, Silver and Gold as set in the super admin settings. shops is None for no limit."""
    s = settings_()
    return [
        {"key": "bronze", "name": "Bronze", "price": s.monthly_price, "shops": s.bronze_shops},
        {"key": "silver", "name": "Silver", "price": s.silver_price, "shops": s.silver_shops},
        {"key": "gold", "name": "Gold", "price": s.gold_price, "shops": None},
    ]


def tier(key):
    return next((t for t in tiers() if t["key"] == key), tiers()[0])


def price_of(plan):
    return tier(plan.tier)["price"]


def shop_limit(owner):
    """How many open shops the owner's plan allows. None means no limit."""
    return tier(plan_for(owner).tier)["shops"]


def can_add_shop(owner):
    """(True, "") or (False, why). Counts the owner's shops that are open or waiting."""
    limit = shop_limit(owner)
    if limit is None:
        return True, ""
    count = owner.owned_shops.exclude(state="closing").count()
    if count < limit:
        return True, ""
    return False, "Your plan has reached its number of shops. Move to a bigger plan to add more."


def start_trial(owner):
    """The owner's trial starts with their first shop. More shops share the same plan."""
    days = settings_().trial_days
    return Subscription.objects.get_or_create(owner=owner, defaults={"trial": True, "ends_on": timezone.localdate() + timedelta(days=days)})[0]


def plan_for(owner):
    """The owner's plan, read fresh, so a payment that just landed counts at once."""
    return Subscription.objects.filter(owner_id=owner.pk).first() or start_trial(owner)


def plan_of(shop):
    """A shop runs on its owner's plan."""
    return plan_for(shop.owner)


@transaction.atomic
def extend(owner, months, by=None, note="", tier_key=None):
    plan_for(owner)
    plan = Subscription.objects.select_for_update().get(owner=owner)
    start = max(plan.ends_on, timezone.localdate())
    plan.ends_on = start + timedelta(days=30 * months)
    plan.trial = False
    if tier_key in dict(TIERS):
        plan.tier = tier_key
    plan.save(update_fields=["ends_on", "trial", "tier", "updated_at"])
    return plan


def start_mobile(shop, phone, method, months=1, tier_key=None):
    """Starts an AzamPay push to the owner's phone and records a waiting payment."""
    digits = normalise(phone)
    if not digits or not digits.startswith("255"):
        raise BillingError("Type a Tanzanian mobile money number.")
    if method not in PROVIDERS:
        raise BillingError("Pick the mobile money network.")
    if not azampay.is_on():
        raise BillingError("Mobile payments are off right now. Pay at the office or call us.")
    months = max(1, min(int(months or 1), 12))
    chosen = tier(tier_key or plan_for(shop.owner).tier)
    count = shop.owner.owned_shops.exclude(state="closing").count()
    if chosen["shops"] is not None and count > chosen["shops"]:
        raise BillingError("You have more shops than this plan covers. Pick a bigger plan.")
    payment = PlanPayment.objects.create(owner=shop.owner, shop=shop, months=months, tier=chosen["key"], amount=chosen["price"] * months, method=method, phone=digits,
                                         external_id=f"LJ{secrets.token_hex(8).upper()}")
    try:
        payment.transaction_id = azampay.mno_checkout(payment, PROVIDERS[method])
        payment.save(update_fields=["transaction_id"])
    except azampay.AzamPayError as error:
        payment.state, payment.note = "failed", str(error)[:200]
        payment.save(update_fields=["state", "note"])
        raise BillingError(str(error)) from error
    return payment


@transaction.atomic
def confirm(payment, reference="", by=None):
    """Marks a payment paid and moves the owner's end date on by the months paid."""
    payment = PlanPayment.objects.select_for_update().get(pk=payment.pk)
    if payment.state == "paid":
        return payment
    if payment.owner is None and payment.shop is not None:
        payment.owner = payment.shop.owner
        payment.save(update_fields=["owner"])
    if payment.owner is None:
        payment.state = "unmatched"
        payment.reference = reference or payment.reference
        payment.save(update_fields=["state", "reference"])
        return payment
    payment.state, payment.paid_at, payment.matched_by = "paid", timezone.now(), by
    if reference:
        payment.reference = reference[:60]
    payment.save(update_fields=["state", "paid_at", "matched_by", "reference"])
    extend(payment.owner, payment.months, tier_key=payment.tier)
    return payment


def match(payment, shop, by, request=None):
    """An admin links a payment that came in without a shop. It pays the plan of the shop's owner."""
    payment.shop, payment.owner = shop, shop.owner
    payment.save(update_fields=["shop", "owner"])
    confirm(payment, by=by)
    log(request, "payment", f"Matched payment {payment.reference or payment.external_id}", shop.name, shop=shop)


def due_reminders():
    """Owners whose plan ends in the reminder window or today, with an open shop, not yet reminded today."""
    today = timezone.localdate()
    window = today + timedelta(days=settings_().reminder_days)
    return Subscription.objects.select_related("owner").filter(
        reminders=True, owner__is_active=True, owner__owned_shops__state="active", ends_on__in=[window, today]).exclude(last_reminder_on=today).distinct()


def send_reminders():
    from outbox.send import text

    sent = 0
    for plan in due_reminders():
        price = price_of(plan)
        owner = plan.owner
        shop = owner.owned_shops.filter(state="active").order_by("created_at").first()
        phone = owner.phone or (shop.phone if shop else "")
        count = owner.owned_shops.filter(state="active").count()
        sw = (owner.lang or (shop.lang if shop else "sw")) != "en"
        when = ("leo" if sw else "today") if plan.days_left <= 0 else (f"tarehe {plan.ends_on:%d/%m/%Y}" if sw else plan.ends_on.strftime("%d %b %Y"))
        what = (f"maduka yako {count}" if count > 1 else (shop.name if shop else "duka lako")) if sw else (f"your {count} shops" if count > 1 else (shop.name if shop else "your shop"))
        body = (f"Lejja: kifurushi cha {what} kinaisha {when}. Lipia TSh {price:,} ili kuendelea kutumia Lejja." if sw else
                f"Lejja: the plan for {what} ends {when}. Pay TSh {price:,} to keep using Lejja.")
        if phone:
            text(phone, body, kind="plan_reminder", shop=shop)
            sent += 1
        plan.last_reminder_on = timezone.localdate()
        plan.save(update_fields=["last_reminder_on"])
    return sent
