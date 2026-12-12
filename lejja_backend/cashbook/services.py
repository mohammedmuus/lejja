from datetime import datetime, time, timedelta

from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone

from credit.models import Payment
from expenses.models import Expense
from sales.models import Sale

from .models import NOTES, DayClose


def bounds(day):
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(day, time.min), tz)
    return start, start + timedelta(days=1)


def opening_for(shop, day):
    """Cash at the start of the day: the shop's float, carried as set in Settings."""
    return shop.opening_cash


def expected(shop, day):
    start, end = bounds(day)
    sales = Sale.objects.filter(shop=shop, created_at__gte=start, created_at__lt=end, voided_at__isnull=True)
    by_method = {row["method"]: row for row in sales.values("method").annotate(s=Sum("total"), n=Count("id"))}
    cash = by_method.get("cash", {}).get("s") or 0
    collected = Payment.objects.filter(shop=shop, method="cash", created_at__gte=start, created_at__lt=end, voided_at__isnull=True).aggregate(s=Sum("amount"))["s"] or 0
    paid_out = Expense.objects.filter(shop=shop, paid_from="cash", created_at__gte=start, created_at__lt=end, voided_at__isnull=True).aggregate(s=Sum("amount"))["s"] or 0
    opening = opening_for(shop, day)
    return {
        "opening": opening,
        "cash_sales": cash,
        "cash_count": by_method.get("cash", {}).get("n") or 0,
        "collected": collected,
        "paid_out": paid_out,
        "expected": opening + cash + collected - paid_out,
        "mpesa": by_method.get("mpesa", {}).get("s") or 0,
        "bank": by_method.get("bank", {}).get("s") or 0,
        "credit": by_method.get("credit", {}).get("s") or 0,
    }


@transaction.atomic
def close(shop, member, day, notes, coins=0, mpesa_statement=None, note=""):
    figures = expected(shop, day)
    clean = {}
    for face in NOTES:
        try:
            clean[str(face)] = max(0, int(notes.get(str(face), 0) or 0))
        except (TypeError, ValueError):
            clean[str(face)] = 0
    counted = sum(int(k) * v for k, v in clean.items()) + max(0, int(coins or 0))
    record, _ = DayClose.objects.update_or_create(shop=shop, day=day, defaults={
        "opening": figures["opening"], "cash_sales": figures["cash_sales"], "collected": figures["collected"], "paid_out": figures["paid_out"],
        "expected": figures["expected"], "counted": counted, "notes": clean, "coins": max(0, int(coins or 0)),
        "difference": counted - figures["expected"], "mpesa_expected": figures["mpesa"],
        "mpesa_statement": mpesa_statement, "note": (note or "")[:200], "by": member.user,
    })
    return record
