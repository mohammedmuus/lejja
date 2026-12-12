"""The numbers behind every report, for one shop and one period. Voided records never count."""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Sum
from django.utils import timezone

from cashbook.models import DayClose
from cashbook.services import bounds
from credit.models import Payment
from credit.services import balances
from expenses.models import Expense
from sales.models import Sale, SaleLine

CHANNELS = ("all", "retail", "wholesale")


def period(start, end):
    """Aware start and end moments for whole days, end included."""
    return bounds(start)[0], bounds(end)[1]


def days(start, end):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


def _sales(shop, start, end, channel):
    qs = Sale.objects.filter(shop=shop, voided_at__isnull=True, created_at__gte=start, created_at__lt=end)
    return qs.filter(channel=channel) if channel in ("retail", "wholesale") else qs


def summary(shop, day_from, day_to, channel="all"):
    start, end = period(day_from, day_to)
    sales = _sales(shop, start, end, channel)
    totals = sales.aggregate(n=Count("id"), gross=Sum("subtotal"), disc=Sum("discount"), net=Sum("total"), cost=Sum("cost"))
    by_method = {row["method"]: row["s"] or 0 for row in sales.values("method").annotate(s=Sum("total"))}
    by_channel = {row["channel"]: {"net": row["s"] or 0, "cost": row["c"] or 0, "n": row["n"]} for row in sales.values("channel").annotate(s=Sum("total"), c=Sum("cost"), n=Count("id"))}
    expense_qs = Expense.objects.filter(shop=shop, voided_at__isnull=True, created_at__gte=start, created_at__lt=end)
    expense_total = expense_qs.aggregate(s=Sum("amount"))["s"] or 0
    by_category = list(expense_qs.values("category__name").annotate(s=Sum("amount")).order_by("-s"))
    collected = Payment.objects.filter(shop=shop, voided_at__isnull=True, created_at__gte=start, created_at__lt=end).aggregate(s=Sum("amount"))["s"] or 0
    net = totals["net"] or 0
    cost = totals["cost"] or 0
    gross_profit = net - cost
    # Expenses belong to the whole shop. A channel report shows them only when it covers everything.
    expenses_shown = expense_total if channel == "all" else 0
    return {
        "from": day_from, "to": day_to, "channel": channel,
        "count": totals["n"] or 0, "gross": totals["gross"] or 0, "discount": totals["disc"] or 0, "net": net, "cost": cost,
        "gross_profit": gross_profit, "margin": (gross_profit / net) if net else 0, "average": (net // totals["n"]) if totals["n"] else 0,
        "cash": by_method.get("cash", 0), "mpesa": by_method.get("mpesa", 0), "bank": by_method.get("bank", 0), "credit": by_method.get("credit", 0),
        "retail": by_channel.get("retail", {"net": 0, "cost": 0, "n": 0}), "wholesale": by_channel.get("wholesale", {"net": 0, "cost": 0, "n": 0}),
        "expenses": expenses_shown, "expense_categories": by_category if channel == "all" else [], "net_profit": gross_profit - expenses_shown,
        "collected": collected,
    }


def daily(shop, day_from, day_to, channel="all"):
    start, end = period(day_from, day_to)
    rows = defaultdict(lambda: {"n": 0, "gross": 0, "disc": 0, "net": 0, "cost": 0, "cash": 0, "mpesa": 0, "bank": 0, "credit": 0})
    for s in _sales(shop, start, end, channel).only("created_at", "subtotal", "discount", "total", "cost", "method"):
        r = rows[timezone.localtime(s.created_at).date()]
        r["n"] += 1
        r["gross"] += s.subtotal
        r["disc"] += s.discount
        r["net"] += s.total
        r["cost"] += s.cost
        r[s.method] += s.total
    closes = {c.day: c for c in DayClose.objects.filter(shop=shop, day__gte=day_from, day__lte=day_to)}
    out = []
    for d in days(day_from, day_to):
        r = dict(rows[d])
        r["day"] = d
        r["close"] = closes.get(d)
        out.append(r)
    return out


def products_sold(shop, day_from, day_to, channel="all"):
    start, end = period(day_from, day_to)
    qs = SaleLine.objects.filter(sale__shop=shop, sale__voided_at__isnull=True, sale__created_at__gte=start, sale__created_at__lt=end)
    if channel in ("retail", "wholesale"):
        qs = qs.filter(sale__channel=channel)
    rows = defaultdict(lambda: {"qty": Decimal(0), "amount": 0, "cost": 0})
    names = {}
    for line in qs.select_related("sale", "product").only("qty", "amount", "cost", "mode", "name", "product__unit_name", "product__pack_name",
                                                             "sale__created_at"):
        key = (timezone.localtime(line.sale.created_at).date(), line.product_id, line.mode)
        rows[key]["qty"] += line.qty
        rows[key]["amount"] += line.amount
        rows[key]["cost"] += line.cost
        unit = line.product.pack_name if line.mode == "pack" and line.product.pack_name else line.product.unit_name
        names[key] = (line.name, unit)
    out = []
    for key in sorted(rows, key=lambda k: (k[0], -rows[k]["amount"])):
        r = rows[key]
        name, unit = names[key]
        out.append({"day": key[0], "name": name, "unit": unit, "qty": r["qty"], "price": int(r["amount"] / r["qty"]) if r["qty"] else 0,
                    "amount": r["amount"], "cost": r["cost"], "profit": r["amount"] - r["cost"]})
    return out


def top_products(shop, day_from, day_to, channel="all", limit=8):
    totals = defaultdict(lambda: {"qty": Decimal(0), "amount": 0, "profit": 0, "unit": ""})
    for row in products_sold(shop, day_from, day_to, channel):
        t = totals[row["name"]]
        t["qty"] += row["qty"]
        t["amount"] += row["amount"]
        t["profit"] += row["profit"]
        t["unit"] = row["unit"]
    ranked = sorted(totals.items(), key=lambda kv: -kv[1]["amount"])[:limit]
    return [{"name": name, **vals} for name, vals in ranked]


def customers(shop):
    rows = []
    for c, info in balances(shop):
        if info["owed"] > 0:
            rows.append({"name": c.name, "phone": c.phone, "owed": info["owed"], "days": info["days"], "overdue": info["overdue"], "limit": c.limit})
    rows.sort(key=lambda r: -r["owed"])
    return rows


def today_cards(shop, channel="all"):
    """The figures at the top of the sell and reports screens."""
    today = timezone.localdate()
    data = summary(shop, today, today, channel)
    yesterday = summary(shop, today - timedelta(days=1), today - timedelta(days=1), channel)
    data["vs_yesterday"] = data["net"] - yesterday["net"]
    return data
