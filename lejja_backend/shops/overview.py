"""
The owner's view across all their shops: how each shop is doing over a period,
the totals, the sales trend, stock and expenses. Used by the owner dashboard on
the computer and in the app, and by its PDF. Only shops the owner owns are read.
"""
from collections import defaultdict
from datetime import timedelta

from django.utils import timezone

from credit.services import balances
from reports import figures
from stock.models import Product

SPANS = ("today", "week", "month", "3m", "6m", "year")
LABELS = {"today": "Today", "week": "Week", "month": "Month", "3m": "3 months", "6m": "6 months", "year": "12 months"}


def span_dates(span):
    today = timezone.localdate()
    start = {"today": today, "week": today - timedelta(days=6), "month": today.replace(day=1), "3m": today - timedelta(days=90),
             "6m": today - timedelta(days=182), "year": today - timedelta(days=365)}.get(span, today.replace(day=1))
    return start, today


def shop_row(shop, start, end):
    s = figures.summary(shop, start, end, "all")
    products = list(Product.objects.filter(shop=shop, active=True))
    owed = sum(info["owed"] for _, info in balances(shop) if info["owed"] > 0)
    low = [p for p in products if p.low]
    return {
        "shop": shop, "sales": s["net"], "count": s["count"], "profit": s["gross_profit"], "expenses": s["expenses"], "net_profit": s["net_profit"],
        "cash": s["cash"], "mpesa": s["mpesa"], "bank": s["bank"], "credit": s["credit"], "categories": s["expense_categories"],
        "stock_value": sum(p.stock_value for p in products), "products": len(products), "low": len(low),
        "low_items": [p.name for p in low[:5]], "owed": owed, "last_sync": shop.last_sync_at,
    }


def build(shops, span="month"):
    """Every figure the dashboard shows. shops must already be limited to the owner's own."""
    start, end = span_dates(span)
    rows = [shop_row(s, start, end) for s in shops]
    totals = {k: sum(r[k] for r in rows) for k in ("sales", "count", "profit", "expenses", "net_profit", "stock_value", "products", "low", "owed",
                                                   "cash", "mpesa", "bank", "credit")}
    categories = defaultdict(int)
    for r in rows:
        for c in r["categories"]:
            categories[c["category__name"]] += c["s"] or 0
    expense_split = sorted(({"name": k, "amount": v} for k, v in categories.items()), key=lambda x: -x["amount"])[:8]
    trend = defaultdict(int)
    days = (end - start).days + 1
    if days > 1:
        for s in shops:
            for d in figures.daily(s, start, end, "all"):
                trend[d["day"]] += d["net"]
    trend_rows = [{"day": start + timedelta(days=i), "net": trend.get(start + timedelta(days=i), 0)} for i in range(days)] if days > 1 else []
    if len(trend_rows) > 62:
        # Long periods are shown week by week so the chart fits the screen.
        weeks = {}
        for t in trend_rows:
            monday = t["day"] - timedelta(days=t["day"].weekday())
            weeks.setdefault(monday, 0)
            weeks[monday] += t["net"]
        trend_rows = [{"day": k, "net": v, "week": True} for k, v in sorted(weeks.items())]
    peak_sales = max([r["sales"] for r in rows] or [0]) or 1
    peak_trend = max([t["net"] for t in trend_rows] or [0]) or 1
    peak_expense = max([e["amount"] for e in expense_split] or [0]) or 1
    for r in rows:
        r["bar"] = int(r["sales"] * 100 / peak_sales)
        r["profit_bar"] = int(max(r["profit"], 0) * 100 / peak_sales)
    for t in trend_rows:
        t["bar"] = int(t["net"] * 100 / peak_trend)
    for e in expense_split:
        e["bar"] = int(e["amount"] * 100 / peak_expense)
    rows.sort(key=lambda r: -r["sales"])
    return {"span": span, "start": start, "end": end, "rows": rows, "totals": totals, "trend": trend_rows, "expense_split": expense_split}


def as_data(view):
    """The same figures for the app, as plain values."""
    def row(r):
        s = r["shop"]
        return {"id": str(s.pk), "name": s.name, "number": s.number, "area": s.area, "state": s.state,
                **{k: r[k] for k in ("sales", "count", "profit", "expenses", "net_profit", "stock_value", "products", "low", "owed")},
                "low_items": r["low_items"], "last_sync": r["last_sync"].isoformat() if r["last_sync"] else None}
    return {"span": view["span"], "from": view["start"].isoformat(), "to": view["end"].isoformat(), "totals": view["totals"],
            "shops": [row(r) for r in view["rows"]], "trend": [{"day": t["day"].isoformat(), "net": t["net"]} for t in view["trend"]],
            "expenses": [{"name": e["name"], "amount": e["amount"]} for e in view["expense_split"]]}
