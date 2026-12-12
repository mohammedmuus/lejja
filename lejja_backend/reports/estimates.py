"""
Estimates: trends from the shop's own records, an estimate for the next month and plain advice.

Everything is worked out from recorded sales, expenses, stock and debts with simple, explainable
arithmetic: a straight-line trend over the chosen months, softened toward the recent average so one
odd week does not swing the estimate. Voided records never count.
"""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from statistics import mean, pstdev

from django.db.models import Sum
from django.utils import timezone

from expenses.models import Expense
from sales.models import Sale, SaleLine
from siteconfig.models import EstimateSettings
from stock.models import Product

from lejja.i18n import tr, tr_date

from .figures import customers, period

MONTHS = (3, 6, 12)
# The 3 month view is read week by week, the longer views month by month (30 day steps ending today).
STEP = {3: 7, 6: 30, 12: 30}
STEPS = {3: 13, 6: 6, 12: 12}
AHEAD = {3: 4, 6: 3, 12: 3}
MIN_STEPS = 3
TOP_LINES = 4


def months_or_default(value):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return 6
    return value if value in MONTHS else 6


def money(value):
    return f"{int(round(value)):,}"


def _join(names, lang):
    names = list(names)
    if len(names) < 2:
        return "".join(names)
    return f"{', '.join(names[:-1])} {tr('and', lang)} {names[-1]}"


def _say(lang, text, **values):
    return tr(text, lang).format(**values)


def _fit(values):
    """Slope and intercept of the straight line through the values, by least squares."""
    n = len(values)
    if n < 2:
        return 0.0, float(values[0]) if values else 0.0
    xs = range(n)
    mx, my = (n - 1) / 2, mean(values)
    var = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, values)) / var if var else 0.0
    return slope, my - slope * mx


def _ahead(values, steps):
    """The next values: the trend, softened toward the average of the last three steps."""
    slope, base = _fit(values)
    n = len(values)
    recent = mean(values[-3:]) if values else 0
    out = []
    for h in range(1, steps + 1):
        line = base + slope * (n - 1 + h)
        out.append(max(0.0, 0.6 * line + 0.4 * (recent + slope * h * 0.5)))
    spread = pstdev([v - (base + slope * i) for i, v in enumerate(values)]) if n > 2 else 0.0
    return out, spread


def _units(line):
    """A sale line in the product's smallest unit, so packs and loose units add up."""
    size = line.product.pack_size if line.mode == "pack" and line.product.packed else Decimal(1)
    return line.qty * (size or Decimal(1))


def build(shop, months=6, lang="en", today=None):
    months = months_or_default(months)
    today = today or timezone.localdate()
    step, count = STEP[months], STEPS[months]
    first = today - timedelta(days=step * count - 1)
    edges = [(first + timedelta(days=step * i), first + timedelta(days=step * (i + 1) - 1)) for i in range(count)]
    start, end = period(first, today)

    def slot(moment):
        i = (timezone.localtime(moment).date() - first).days // step
        return i if 0 <= i < count else None

    net, cost, spend = [0] * count, [0] * count, [0] * count
    for s in Sale.objects.filter(shop=shop, voided_at__isnull=True, created_at__gte=start, created_at__lt=end).only("created_at", "total", "cost"):
        i = slot(s.created_at)
        if i is not None:
            net[i] += s.total
            cost[i] += s.cost
    for e in Expense.objects.filter(shop=shop, voided_at__isnull=True, created_at__gte=start, created_at__lt=end).only("created_at", "amount"):
        i = slot(e.created_at)
        if i is not None:
            spend[i] += e.amount
    gross = [n - c for n, c in zip(net, cost)]
    profit = [g - x for g, x in zip(gross, spend)]

    # Steps before the shop's first sale are left out, so a new shop is not read as growing from nothing.
    opened = next((i for i, v in enumerate(net) if v), count)
    used = count - opened
    enough = used >= MIN_STEPS

    fmt = "%d %b" if step == 7 else "%b %Y"
    labels = [tr_date(b.strftime(fmt), lang) for _, b in edges]
    future = [tr_date((today + timedelta(days=step * h)).strftime(fmt), lang) for h in range(1, AHEAD[months] + 1)]

    ahead = {}
    if enough:
        for key, values in (("net", net), ("gross_profit", gross), ("net_profit", profit), ("expenses", spend)):
            ahead[key], spread = _ahead(values[opened:], AHEAD[months])
            ahead[key + "_spread"] = spread
    per_month = 30 / step

    def next_month(key):
        if not enough:
            return 0
        values = ahead[key][: max(1, round(per_month))]
        return int(sum(values) * (per_month / len(values)) if step == 7 else values[0])

    slope, _ = _fit([float(v) for v in net[opened:]]) if enough else (0.0, 0.0)
    level = mean(net[opened:]) if used else 0
    change = (slope / level) * per_month if level else 0  # share of a month's sales gained or lost each month
    estimate = next_month("net_profit")
    spread = int(ahead.get("net_profit_spread", 0) * (per_month ** 0.5)) if enough else 0
    spread = max(spread, int(abs(estimate) * 0.1))

    products = _products(shop, start, end, first, today, step, count, slot)
    owing = sum(c["owed"] for c in customers(shop))
    data = {
        "months": months, "from": first, "to": today, "step": "week" if step == 7 else "month", "enough": enough,
        "labels": labels, "future": future,
        "series": {"net": net, "gross_profit": gross, "expenses": spend, "net_profit": profit},
        "ahead": {k: [int(v) for v in ahead.get(k, [])] for k in ("net", "gross_profit", "net_profit", "expenses")},
        "next": {"net": next_month("net"), "net_profit": estimate, "low": estimate - spread, "high": estimate + spread,
                 "gross_profit": next_month("gross_profit"), "expenses": next_month("expenses")},
        "change": change,
        "totals": {"net": sum(net), "gross_profit": sum(gross), "expenses": sum(spend), "net_profit": sum(profit),
                   "margin": (sum(gross) / sum(net)) if sum(net) else 0},
        "owing": owing,
        "products": products["rows"],
        "lines": products["lines"],
    }
    data["advice"] = _advice(data, products, lang)
    return data


def _products(shop, start, end, first, today, step, count, slot):
    lines = (SaleLine.objects.filter(sale__shop=shop, sale__voided_at__isnull=True, sale__created_at__gte=start, sale__created_at__lt=end)
             .select_related("sale", "product").only("qty", "mode", "amount", "cost", "name", "product__id", "product__kind", "product__pack_size",
                                                     "product__unit_name", "sale__created_at"))
    rows = defaultdict(lambda: {"amount": 0, "cost": 0, "units": Decimal(0), "first": None, "steps": None})
    for line in lines:
        r = rows[line.product_id]
        r["amount"] += line.amount
        r["cost"] += line.cost
        r["units"] += _units(line)
        day = timezone.localtime(line.sale.created_at).date()
        r["first"] = day if r["first"] is None or day < r["first"] else r["first"]
        if r["steps"] is None:
            r["steps"] = [0] * count
        i = slot(line.sale.created_at)
        if i is not None:
            r["steps"][i] += line.amount - line.cost
    stock = {p.pk: p for p in Product.objects.filter(shop=shop)}
    total_profit = sum(r["amount"] - r["cost"] for r in rows.values()) or 0
    total_amount = sum(r["amount"] for r in rows.values()) or 0
    out = []
    for pk, r in rows.items():
        p = stock.get(pk)
        if p is None:
            continue
        days = max((today - r["first"]).days + 1, 7)
        per_day = r["units"] / days
        half = len(r["steps"]) // 2
        before, after = sum(r["steps"][:half]), sum(r["steps"][half:])
        out.append({
            "id": str(pk), "name": p.name, "unit": p.unit_name, "amount": r["amount"], "profit": r["amount"] - r["cost"],
            "margin": ((r["amount"] - r["cost"]) / r["amount"]) if r["amount"] else 0,
            "share": ((r["amount"] - r["cost"]) / total_profit) if total_profit > 0 else 0,
            "sales_share": (r["amount"] / total_amount) if total_amount else 0,
            "per_week": float(per_day * 7), "stock": float(p.units_total), "stock_label": p.stock_label,
            "cover": int(p.units_total / per_day) if per_day > 0 and p.units_total > 0 else (0 if p.units_total <= 0 else None),
            "growth": ((after - before) / before) if before > 0 else (1.0 if after > 0 and days > step * 2 else 0),
            "stock_value": p.stock_value, "active": p.active, "steps": r["steps"],
        })
    out.sort(key=lambda x: -x["profit"])
    # Products in stock that sold nothing in the whole period.
    sold = set(rows)
    idle = [p for p in stock.values() if p.active and p.pk not in sold and p.stock_value > 0]
    lines = [{"name": x["name"], "values": x["steps"]} for x in out[:TOP_LINES]]
    for x in out:
        x.pop("steps", None)
    return {"rows": out, "lines": lines, "idle": idle}


def _advice(data, products, lang):
    """Short, plain steps for the next month, the most useful first. Each item: kind, text.
    When each point speaks up is set on the Estimates tab of Admin settings in management."""
    rules = EstimateSettings.load()
    items = []
    rows = products["rows"]
    margin = data["totals"]["margin"]
    if not data["enough"]:
        text = ("There is not enough history yet. Estimates start after about 3 weeks of sales." if data["step"] == "week"
                else "There is not enough history yet. Estimates start after about 3 months of sales.")
        items.append((100, "info", tr(text, lang)))

    change = data["change"]
    if data["enough"] and abs(change) >= rules.trend_share / 100:
        if change > 0:
            items.append((60, "up", _say(lang, "Sales are growing about {p}% a month. Keep the best sellers well stocked so the growth is not lost.", p=round(change * 100))))
        else:
            items.append((90, "down", _say(lang, "Sales are falling about {p}% a month. Check prices, stock gaps and customers who stopped coming.", p=round(-change * 100))))

    earners = [r for r in rows if r["profit"] > 0][:3]
    if earners:
        share = sum(r["share"] for r in earners)
        items.append((70, "top", _say(lang, "{names} bring {p}% of your profit. Never let them run out.", names=_join([r["name"] for r in earners], lang), p=round(share * 100))))

    soon = [r for r in rows[:15] if r["profit"] > 0 and r["cover"] is not None and r["cover"] < rules.restock_days and r["per_week"] > 0]
    for r in soon[:2]:
        if r["cover"] <= 0:
            text = _say(lang, "{name} has run out. It sells about {q} {unit} a week, so every day without it loses sales. Buy more now.",
                        name=r["name"], q=_qty(r["per_week"]), unit=tr(r["unit"], lang))
        else:
            text = _say(lang, "Buy more {name} soon. It sells about {q} {unit} a week and what is left lasts about {d} days.",
                        name=r["name"], q=_qty(r["per_week"]), unit=tr(r["unit"], lang), d=r["cover"])
        items.append((85 - soon.index(r), "restock", text))

    thin = [r for r in rows if r["sales_share"] >= 0.05 and margin > 0 and r["margin"] < margin / 2]
    if thin:
        r = thin[0]
        items.append((75, "margin", _say(lang, "{name} sells a lot but keeps only {p}% as profit. Look for a cheaper supplier or raise the price a little.",
                                         name=r["name"], p=round(r["margin"] * 100))))

    rising = [r for r in rows if r["growth"] >= 0.3 and r["profit"] > 0 and r["share"] >= 0.02]
    if rising:
        r = max(rising, key=lambda x: x["growth"])
        items.append((55, "rising", _say(lang, "{name} is selling more and more (up {p}%). Keep a little more of it in stock.", name=r["name"], p=min(round(r["growth"] * 100), 999))))

    slow = [r for r in rows if r["cover"] is not None and r["cover"] > rules.slow_days and r["stock_value"] > 0]
    slow_value = sum(r["stock_value"] for r in slow) + sum(p.stock_value for p in products["idle"])
    slow_names = [r["name"] for r in sorted(slow, key=lambda x: -x["stock_value"])][:2] + [p.name for p in sorted(products["idle"], key=lambda p: -p.stock_value)][:2]
    if slow_value > 0 and slow_names:
        items.append((65, "slow", _say(lang, "TSh {v} is held in slow stock, such as {names}. Sell it with a small discount and buy less of it next time.",
                                       v=money(slow_value), names=_join(slow_names[:3], lang))))

    gp, spend = data["totals"]["gross_profit"], data["totals"]["expenses"]
    if gp > 0 and spend / gp >= rules.expense_share / 100:
        items.append((80, "costs", _say(lang, "Running expenses take {p}% of your gross profit. Cutting them is the quickest way to keep more.", p=round(spend / gp * 100))))

    monthly_sales = data["totals"]["net"] / max(data["months"], 1)
    if data["owing"] > 0 and monthly_sales and data["owing"] / monthly_sales >= rules.credit_share / 100:
        items.append((78, "credit", _say(lang, "Customers owe TSh {v}, about {p}% of a month's sales. Collect it before giving more credit.",
                                         v=money(data["owing"]), p=round(data["owing"] / monthly_sales * 100))))

    if data["enough"] and data["next"]["net_profit"] < 0:
        items.append((95, "loss", _say(lang, "At this pace next month may end in a loss. Cut spending and push the products with the best margin.")))

    items.sort(key=lambda x: -x[0])
    return [{"kind": kind, "text": text} for _, kind, text in items[:rules.advice_count]]


def _qty(value):
    if value >= 10:
        return f"{int(round(value)):,}"
    return f"{value:.1f}".rstrip("0").rstrip(".")
