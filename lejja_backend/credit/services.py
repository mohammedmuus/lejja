from datetime import timedelta

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from audit.utils import log
from sales.models import Sale

from .models import Customer, Payment, Reminder


class CreditError(Exception):
    pass


def _sales(customer):
    return Sale.objects.filter(customer=customer, method="credit", voided_at__isnull=True)


def _payments(customer):
    return Payment.objects.filter(customer=customer, voided_at__isnull=True)


def bought(customer):
    return (_sales(customer).aggregate(s=Sum("total"))["s"] or 0) + customer.opening_balance


def paid(customer):
    return _payments(customer).aggregate(s=Sum("amount"))["s"] or 0


def balance(customer):
    return bought(customer) - paid(customer)


def oldest_unpaid(customer):
    """The date of the oldest sale not yet covered by payments, paying the oldest first."""
    left = paid(customer) - customer.opening_balance
    if left < 0:
        return timezone.localtime(customer.created_at).date()
    for sale in _sales(customer).order_by("created_at").only("total", "created_at"):
        left -= sale.total
        if left < 0:
            return timezone.localtime(sale.created_at).date()
    return None


def summary(customer):
    owed = balance(customer)
    oldest = oldest_unpaid(customer) if owed > 0 else None
    days = (timezone.localdate() - oldest).days if oldest else 0
    return {"owed": owed, "days": days, "overdue": owed > 0 and days > customer.days, "over_limit": bool(customer.limit and owed > customer.limit)}


def balances(shop):
    """Owed amount and age for every customer of a shop, with three queries."""
    customers = list(Customer.objects.filter(shop=shop, active=True))
    sold = dict(Sale.objects.filter(shop=shop, method="credit", voided_at__isnull=True).values_list("customer").annotate(s=Sum("total")))
    back = dict(Payment.objects.filter(shop=shop, voided_at__isnull=True).values_list("customer").annotate(s=Sum("amount")))
    rows = []
    for c in customers:
        owed = c.opening_balance + (sold.get(c.pk) or 0) - (back.get(c.pk) or 0)
        info = summary(c) if owed > 0 else {"owed": owed, "days": 0, "overdue": False, "over_limit": False}
        rows.append((c, info))
    return rows


@transaction.atomic
def pay(customer, member, amount, method="cash", payment_id=None, when=None):
    if payment_id:
        found = Payment.objects.filter(pk=payment_id, customer=customer).first()
        if found:
            return found
    try:
        amount = int(amount)
    except (TypeError, ValueError):
        amount = 0
    if amount <= 0:
        raise CreditError("Type the amount paid.")
    when = when or timezone.now()
    if when > timezone.now() + timedelta(minutes=10):
        when = timezone.now()
    payment = Payment(shop=customer.shop, customer=customer, amount=amount, method=method if method in ("cash", "mpesa", "bank") else "cash",
                      by=member.user, created_at=when)
    if payment_id:
        payment.id = payment_id
    payment.save()
    return payment


@transaction.atomic
def void_payment(payment, member, reason):
    if not member.is_owner:
        raise CreditError("Only the owner can void a payment.")
    reason = (reason or "").strip()
    if len(reason) < 3:
        raise CreditError("Write the reason for voiding.")
    payment.voided_at, payment.void_reason = timezone.now(), reason[:200]
    payment.save(update_fields=["voided_at", "void_reason"])
    log(None, "voided", f"Credit payment from {payment.customer}", f"TSh {payment.amount:,}", actor=member.user, shop=payment.shop, reason=reason, platform=False)


def reminder_text(customer, amount):
    shop = customer.shop
    if shop.lang == "en":
        return f"Hello {customer.name}, you owe {shop.name} TSh {amount:,}. Thank you."
    return f"Habari {customer.name}, deni lako kwa {shop.name} ni TSh {amount:,}. Asante."


def remind(customer):
    """Sends one SMS reminder with the amount owed."""
    from outbox.send import text

    owed = balance(customer)
    if owed <= 0:
        raise CreditError("This customer owes nothing.")
    if not customer.phone:
        raise CreditError("This customer has no phone number.")
    sent = text(customer.phone, reminder_text(customer, owed), kind="credit_reminder", shop=customer.shop)
    Reminder.objects.create(customer=customer, amount=owed, sent=sent)
    return sent


def statement(customer, since=None, lang="en"):
    from lejja.i18n import tr

    """Every credit sale, payment and reminder in order, with the balance after each."""
    events = []
    for s in _sales(customer).order_by("created_at"):
        events.append((s.created_at, "sale", s))
    for p in _payments(customer).order_by("created_at"):
        events.append((p.created_at, "payment", p))
    for r in customer.reminders_sent.all():
        events.append((r.created_at, "reminder", r))
    events.sort(key=lambda e: e[0])
    balance_now = customer.opening_balance
    rows = [{"when": customer.created_at, "what": tr("Opening balance", lang), "by": "", "bought": customer.opening_balance, "paid": 0, "balance": balance_now, "kind": "open"}]
    for when, kind, obj in events:
        if kind == "sale":
            balance_now += obj.total
            rows.append({"when": when, "what": f"{tr('Sale', lang)} {obj.number}, {tr(obj.get_channel_display(), lang).lower()}", "by": str(obj.by or ""), "bought": obj.total, "paid": 0, "balance": balance_now, "kind": kind})
        elif kind == "payment":
            balance_now -= obj.amount
            rows.append({"when": when, "what": f"{tr('Paid by', lang)} {obj.get_method_display()}" if obj.method != "cash" else tr("Paid in cash", lang), "by": str(obj.by or ""), "bought": 0, "paid": obj.amount, "balance": balance_now, "kind": kind})
        else:
            rows.append({"when": when, "what": tr("SMS reminder sent", lang), "by": "Lejja", "bought": 0, "paid": 0, "balance": balance_now, "kind": kind})
    if since:
        rows = [r for r in rows if r["kind"] == "open" or timezone.localtime(r["when"]).date() >= since]
    return rows
