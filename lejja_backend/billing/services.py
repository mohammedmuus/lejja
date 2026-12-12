import secrets
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from audit.utils import log
from shops.phones import normalise

from . import azampay
from .models import PROVIDERS, PlanPayment, Subscription


class BillingError(Exception):
    pass


def settings_():
    from siteconfig.models import PlatformSettings

    return PlatformSettings.load()


def start_trial(shop):
    days = settings_().trial_days
    return Subscription.objects.get_or_create(shop=shop, defaults={"trial": True, "ends_on": timezone.localdate() + timedelta(days=days)})[0]


def plan_of(shop):
    """The shop's plan, read fresh, so a payment that just landed counts at once."""
    return Subscription.objects.filter(shop_id=shop.pk).first() or start_trial(shop)


@transaction.atomic
def extend(shop, months, by=None, note=""):
    plan = Subscription.objects.select_for_update().get(shop=shop)
    start = max(plan.ends_on, timezone.localdate())
    plan.ends_on = start + timedelta(days=30 * months)
    plan.trial = False
    plan.save(update_fields=["ends_on", "trial", "updated_at"])
    return plan


def start_mobile(shop, phone, method, months=1):
    """Starts an AzamPay push to the owner's phone and records a waiting payment."""
    digits = normalise(phone)
    if not digits or not digits.startswith("255"):
        raise BillingError("Type a Tanzanian mobile money number.")
    if method not in PROVIDERS:
        raise BillingError("Pick the mobile money network.")
    if not azampay.is_on():
        raise BillingError("Mobile payments are off right now. Pay at the office or call us.")
    months = max(1, min(int(months or 1), 12))
    payment = PlanPayment.objects.create(shop=shop, months=months, amount=settings_().monthly_price * months, method=method, phone=digits,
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
    """Marks a payment paid and moves the shop's end date on by the months paid."""
    payment = PlanPayment.objects.select_for_update().get(pk=payment.pk)
    if payment.state == "paid":
        return payment
    if payment.shop is None:
        payment.state = "unmatched"
        payment.reference = reference or payment.reference
        payment.save(update_fields=["state", "reference"])
        return payment
    payment.state, payment.paid_at, payment.matched_by = "paid", timezone.now(), by
    if reference:
        payment.reference = reference[:60]
    payment.save(update_fields=["state", "paid_at", "matched_by", "reference"])
    extend(payment.shop, payment.months)
    return payment


def match(payment, shop, by, request=None):
    """An admin links a payment that came in without a shop."""
    payment.shop = shop
    payment.save(update_fields=["shop"])
    confirm(payment, by=by)
    log(request, "payment", f"Matched payment {payment.reference or payment.external_id}", shop.name, shop=shop)


def due_reminders():
    """Shops whose plan ends in the reminder window or today, not yet reminded today."""
    today = timezone.localdate()
    window = today + timedelta(days=settings_().reminder_days)
    return Subscription.objects.select_related("shop", "shop__owner").filter(
        reminders=True, shop__state="active", ends_on__in=[window, today]).exclude(last_reminder_on=today)


def send_reminders():
    from outbox.send import text

    sent = 0
    price = settings_().monthly_price
    for plan in due_reminders():
        owner = plan.shop.owner
        phone = owner.phone or plan.shop.phone
        when = "leo" if plan.days_left <= 0 else f"tarehe {plan.ends_on:%d/%m/%Y}"
        body = (f"Lejja: kifurushi cha {plan.shop.name} kinaisha {when}. Lipia TSh {price:,} ili kuendelea kutumia Lejja."
                if plan.shop.lang != "en" else
                f"Lejja: the plan for {plan.shop.name} ends {'today' if plan.days_left <= 0 else plan.ends_on.strftime('%d %b %Y')}. Pay TSh {price:,} to keep using Lejja.")
        if phone:
            text(phone, body, kind="plan_reminder", shop=plan.shop)
            sent += 1
        plan.last_reminder_on = timezone.localdate()
        plan.save(update_fields=["last_reminder_on"])
    return sent
