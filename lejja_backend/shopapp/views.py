import json
import uuid
from datetime import timedelta

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.urls import reverse
from django.utils.dateparse import parse_date
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from api import ops, serial
from audit.utils import log
from billing import services as billing
from billing.models import METHODS as PAY_METHODS, PlanPayment
from cashbook.models import NOTES, DayClose
from cashbook.services import expected
from credit import services as credit
from credit.models import KINDS as CUSTOMER_KINDS, Customer, Payment
from expenses.models import PAID_FROM, Category, Expense, SavedExpense
from lejja.i18n import tr
from lejja.ratelimit import over_limit
from lejja.validators import validate_image
from reports import excel, figures, pdf, periods
from sales import pdf as rolls
from sales.models import Quotation, Sale
from shops.models import RIGHTS, ROLES, Member
from shops.phones import display as display_phone, is_email, normalise
from siteconfig.models import PlatformSettings
from stock.models import Delivery, Product, StockMove
from support.models import Ticket, TicketMessage


def _t(request, text):
    return tr(text, request.lang)


def paginate(request, queryset, per_page=20):
    page = Paginator(queryset, per_page).get_page(request.GET.get("page"))
    query = request.GET.copy()
    query.pop("page", None)
    page.query = query.urlencode()
    start = max(page.number - 2, 1)
    page.window = range(start, min(start + 5, page.paginator.num_pages + 1))
    return page


def run(request, kind, data, done="Saved."):
    """Saves one record through the same path the phone uses. True when it worked."""
    ok, error, extra = ops.apply(request.member, {"id": str(uuid.uuid4()), "kind": kind, "data": data})
    if ok:
        messages.success(request, _t(request, done))
    else:
        messages.error(request, _t(request, error))
    return ok, extra


def owner_only(view):
    def wrapper(request, *args, **kwargs):
        if not request.member.is_owner:
            return render(request, "shop/denied.html", status=403)
        return view(request, *args, **kwargs)
    wrapper.__name__ = view.__name__
    return wrapper


def needs(right):
    def decorator(view):
        def wrapper(request, *args, **kwargs):
            if not request.member.may(right):
                return render(request, "shop/denied.html", status=403)
            return view(request, *args, **kwargs)
        wrapper.__name__ = view.__name__
        return wrapper
    return decorator


@require_POST
def ops_view(request):
    """The computer screens send records here as JSON, the same records the phone sends."""
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"ok": False, "error": _t(request, "This record could not be read.")}, status=400)
    items = body.get("ops") if isinstance(body, dict) else None
    if not isinstance(items, list) or not 1 <= len(items) <= 300:
        return JsonResponse({"ok": False, "error": _t(request, "This record could not be read.")}, status=400)
    if request.plan.read_only:
        return JsonResponse({"ok": False, "error": _t(request, "Your plan has ended, so the shop is read only. Pay for the plan to keep recording sales.")}, status=403)
    results = []
    for op in items:
        done, error, extra = ops.apply(request.member, op if isinstance(op, dict) else {})
        results.append({"id": str(op.get("id")) if isinstance(op, dict) else None, "ok": done, "error": _t(request, error) if error else "", **extra})
    request.shop.last_sync_at = timezone.now()
    request.shop.save(update_fields=["last_sync_at"])
    return JsonResponse({"ok": True, "results": results})


def home(request):
    return redirect("shopapp:sell")


# Sell
def sell(request):
    shop, member = request.shop, request.member
    products = list(Product.objects.filter(shop=shop, active=True).order_by("-sold_count", "name"))
    categories = sorted({p.category for p in products if p.category})
    customers = Customer.objects.filter(shop=shop, active=True) if member.may("credit") else Customer.objects.none()
    today = timezone.localdate()
    start = timezone.now() - timedelta(days=1)
    recent = Sale.objects.filter(shop=shop, created_at__gte=start).select_related("by", "customer").prefetch_related("lines")[:12]
    cards = figures.today_cards(shop)
    if request.GET.get("sold"):
        messages.success(request, f"{_t(request, 'Sale saved. Stock and profit updated.')} #{request.GET['sold'][:8]}")
        return redirect("shopapp:sell")
    channel = "wholesale" if shop.sells == "wholesale" else "retail"
    return render(request, "shop/sell.html", {
        "products": products, "products_json": json.dumps([serial.product(p) for p in products]), "categories": categories,
        "customers": customers, "recent": recent, "cards": cards, "channel": channel, "today": today, "can_profit": member.may("profit"), "can_credit": member.may("credit"),
        "open_quotes": Quotation.objects.filter(shop=shop, state="open").count(),
    })


@require_POST
def sale_void(request, pk):
    sale = get_object_or_404(Sale, pk=pk, shop=request.shop)
    run(request, "sale_void", {"sale": str(sale.pk), "reason": request.POST.get("reason", "")}, "Sale voided. Stock went back.")
    return redirect(request.POST.get("next") or "shopapp:sell")


def receipt(request, pk):
    sale = get_object_or_404(Sale.objects.select_related("by", "customer").prefetch_related("lines"), pk=pk, shop=request.shop)
    return render(request, "shop/receipt.html", {"sale": sale})


def _pdf(data, name, inline):
    response = HttpResponse(data, content_type="application/pdf")
    response["Content-Disposition"] = f'{"inline" if inline else "attachment"}; filename="{name}"'
    response.private_cache = True
    response["Cache-Control"] = "private, no-store"
    return response


def receipt_pdf(request, pk):
    sale = get_object_or_404(Sale.objects.select_related("shop", "by", "customer").prefetch_related("lines"), pk=pk, shop=request.shop)
    return _pdf(rolls.sale_pdf(sale, request.lang), rolls.filename("receipt", sale.number), request.GET.get("view") == "1")


QUOTE_STATES = ("open", "sold", "cancelled")


def quotations(request):
    qs = Quotation.objects.filter(shop=request.shop).select_related("by", "sale")
    state = request.GET.get("state", "open")
    if state in QUOTE_STATES:
        qs = qs.filter(state=state)
    find = request.GET.get("q", "").strip()[:60]
    if find:
        qs = qs.filter(Q(customer_name__icontains=find) | Q(customer_phone__icontains=find) | Q(number__iexact=find if find.isdigit() else -1))
    return render(request, "shop/quotations.html", {"page": paginate(request, qs, 20), "state": state, "find": find})


def quotation(request, pk):
    q = get_object_or_404(Quotation.objects.select_related("by", "sale").prefetch_related("lines"), pk=pk, shop=request.shop)
    member = request.member
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "sell" and q.state == "open":
            method = request.POST.get("method", "cash")
            data = {"quote": str(q.pk), "method": method if method in ("cash", "mpesa", "bank", "credit") else "cash", "customer": request.POST.get("customer") or None}
            ok, extra = run(request, "quote_sell", data, "Sale recorded. Stock and profit updated.")
            if ok and extra.get("sale"):
                return redirect("shopapp:receipt", extra["sale"])
        elif action == "cancel" and q.state == "open":
            run(request, "quote_cancel", {"quote": str(q.pk)}, "Invoice cancelled.")
        return redirect("shopapp:quotation", q.pk)
    customers = Customer.objects.filter(shop=request.shop, active=True) if member.may("credit") else Customer.objects.none()
    return render(request, "shop/quotation.html", {"q": q, "customers": customers, "can_credit": member.may("credit")})


def quotation_pdf(request, pk):
    q = get_object_or_404(Quotation.objects.select_related("shop", "by").prefetch_related("lines"), pk=pk, shop=request.shop)
    return _pdf(rolls.quote_pdf(q, request.lang), rolls.filename("invoice", q.number), request.GET.get("view") == "1")


def sales_list(request):
    qs = Sale.objects.filter(shop=request.shop).select_related("by", "customer")
    day = parse_date(request.GET.get("day", ""))
    if day:
        from cashbook.services import bounds

        a, b = bounds(day)
        qs = qs.filter(created_at__gte=a, created_at__lt=b)
    if request.GET.get("channel") in ("retail", "wholesale"):
        qs = qs.filter(channel=request.GET["channel"])
    return render(request, "shop/sales.html", {"page": paginate(request, qs, 25), "day": day})


# Expenses
def expenses(request):
    shop = request.shop
    categories = Category.objects.filter(shop=shop)
    if request.method == "POST":
        amount = request.POST.get("amount", "").replace(",", "")
        ok, _ = run(request, "expense", {"category": request.POST.get("category"), "amount": amount, "paid_from": request.POST.get("paid_from"),
                                         "note": request.POST.get("note", "")}, "Expense saved to the books.")
        if ok and request.FILES.get("receipt"):
            expense = Expense.objects.filter(shop=shop).order_by("-received_at").first()
            try:
                validate_image(request.FILES["receipt"])
                expense.receipt = request.FILES["receipt"]
                expense.save(update_fields=["receipt"])
            except Exception as error:  # noqa: BLE001 - shown to the person
                messages.error(request, _t(request, str(getattr(error, "message", error))))
        if ok and request.POST.get("save_item") == "on" and request.POST.get("note"):
            run(request, "saved_expense", {"name": request.POST.get("note", "")[:60], "category": request.POST.get("category"), "amount": amount,
                                           "paid_from": request.POST.get("paid_from")}, "Saved for one tap next time.")
        return redirect("shopapp:expenses")
    qs = Expense.objects.filter(shop=shop).select_related("category", "by")
    if request.GET.get("category"):
        qs = qs.filter(category_id=request.GET["category"])
    today = timezone.localdate()
    from cashbook.services import bounds

    a, b = bounds(today)
    month_start = today.replace(day=1)
    total_today = Expense.objects.filter(shop=shop, voided_at__isnull=True, created_at__gte=a, created_at__lt=b).aggregate(s=Sum("amount"))["s"] or 0
    total_month = Expense.objects.filter(shop=shop, voided_at__isnull=True, created_at__gte=bounds(month_start)[0]).aggregate(s=Sum("amount"))["s"] or 0
    return render(request, "shop/expenses.html", {
        "categories": categories, "saved": SavedExpense.objects.filter(shop=shop).select_related("category"), "page": paginate(request, qs),
        "paid_from": PAID_FROM, "total_today": total_today, "total_month": total_month,
    })


@require_POST
def expense_void(request, pk):
    expense = get_object_or_404(Expense, pk=pk, shop=request.shop)
    run(request, "expense_void", {"expense": str(expense.pk), "reason": request.POST.get("reason", "")}, "Expense voided.")
    return redirect("shopapp:expenses")


@require_POST
def saved_remove(request, pk):
    run(request, "saved_expense", {"id": str(pk), "delete": True}, "Removed.")
    return redirect("shopapp:expenses")


@owner_only
@require_POST
def category_add(request):
    run(request, "category", {"name": request.POST.get("name", "")}, "Category added.")
    return redirect("shopapp:expenses")


def expense_receipt(request, pk):
    """The receipt photo, only for people of the shop."""
    expense = get_object_or_404(Expense, pk=pk, shop=request.shop)
    if not expense.receipt:
        raise Http404()
    response = FileResponse(expense.receipt.open("rb"))
    response["Cache-Control"] = "private, no-store"
    response["Content-Disposition"] = "inline"
    return response


# Stock
def stock(request):
    shop = request.shop
    qs = Product.objects.filter(shop=shop)
    q = request.GET.get("q", "").strip()[:60]
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(barcode=q) | Q(category__icontains=q))
    show = request.GET.get("show", "active")
    if show == "low":
        qs = [p for p in qs.filter(active=True) if p.low]
    elif show == "hidden":
        qs = qs.filter(active=False)
    else:
        qs = qs.filter(active=True)
    products = Product.objects.filter(shop=shop, active=True)
    value = sum(p.stock_value for p in products)
    low = sum(1 for p in products if p.low)
    deliveries = Delivery.objects.filter(shop=shop).select_related("by")[:6]
    return render(request, "shop/stock.html", {"page": paginate(request, qs, 24), "q": q, "show": show, "value": value, "low": low,
                                               "count": products.count(), "deliveries": deliveries})


def stock_in(request):
    products = Product.objects.filter(shop=request.shop, active=True).order_by("name")
    if request.GET.get("received"):
        messages.success(request, f"{_t(request, 'Stock received.')} {request.GET['received'][:20]}")
        return redirect("shopapp:stock")
    return render(request, "shop/stock_in.html", {"products": products, "paid_by": [("cash", "Cash"), ("mpesa", "M-Pesa"), ("bank", "Bank"), ("owe", "Owe the supplier")]})


def product_form(request, pk=None):
    product = get_object_or_404(Product, pk=pk, shop=request.shop) if pk else None
    member = request.member
    if not (member.is_owner or member.may("prices") or member.may("adjust")):
        return render(request, "shop/denied.html", status=403)
    if request.method == "POST":
        data = {k: request.POST.get(k, "") for k in ("name", "category", "kind", "unit_name", "pack_name", "pack_size", "buy_price", "retail_price",
                                                     "wholesale_price", "barcode", "alert_level", "sealed", "loose")}
        for key in ("buy_price", "retail_price", "wholesale_price"):
            data[key] = data[key].replace(",", "")
        data["sells_retail"] = request.POST.get("sells_retail") == "on"
        data["sells_wholesale"] = request.POST.get("sells_wholesale") == "on"
        data["active"] = request.POST.get("active", "on") == "on"
        data["id"] = str(product.pk) if product else str(uuid.uuid4())
        ok, extra = run(request, "product", data, "Product saved.")
        if ok:
            return redirect("shopapp:product", pk=extra.get("product", data["id"]))
        product_data = data
    else:
        product_data = None
    categories = sorted(set(Product.objects.filter(shop=request.shop).exclude(category="").values_list("category", flat=True)))
    return render(request, "shop/product_form.html", {"product": product, "data": product_data, "categories": categories})


def product(request, pk):
    item = get_object_or_404(Product, pk=pk, shop=request.shop)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "adjust":
            run(request, "adjust", {"product": str(item.pk), "packs": request.POST.get("packs", "0"), "units": request.POST.get("units", "0"),
                                    "reason": request.POST.get("reason", "")}, "Stock changed. The stock card shows it.")
        elif action == "count":
            run(request, "count", {"product": str(item.pk), "sealed": request.POST.get("sealed", "0"), "loose": request.POST.get("loose", "0")},
                "Count saved.")
        elif action == "void":
            try:
                ops.void_move(request.member, request.POST.get("move"), request.POST.get("reason", ""))
                messages.success(request, _t(request, "Voided."))
            except ops.OpError as error:
                messages.error(request, _t(request, str(error)))
        return redirect("shopapp:product", pk=item.pk)
    moves = StockMove.objects.filter(product=item).select_related("by", "product")
    return render(request, "shop/product.html", {"product": item, "page": paginate(request, moves, 20)})


# Customers and credit
def customers(request):
    shop = request.shop
    rows = credit.balances(shop)
    q = request.GET.get("q", "").strip().lower()[:60]
    if q:
        rows = [(c, i) for c, i in rows if q in c.name.lower() or q in c.phone]
    show = request.GET.get("show", "owe")
    if show == "owe":
        rows = [(c, i) for c, i in rows if i["owed"] > 0]
    elif show == "overdue":
        rows = [(c, i) for c, i in rows if i["overdue"]]
    rows.sort(key=lambda r: -r[1]["owed"])
    all_rows = credit.balances(shop)
    owed = sum(i["owed"] for _, i in all_rows if i["owed"] > 0)
    overdue = sum(1 for _, i in all_rows if i["overdue"])
    return render(request, "shop/customers.html", {"page": paginate(request, rows, 20), "q": q, "show": show, "owed": owed, "overdue": overdue,
                                                   "count": len(all_rows)})


def customer_form(request, pk=None):
    customer = get_object_or_404(Customer, pk=pk, shop=request.shop) if pk else None
    if request.method == "POST":
        data = {k: request.POST.get(k, "") for k in ("name", "phone", "area", "kind", "price_list", "limit", "days", "opening_balance")}
        data["limit"] = data["limit"].replace(",", "")
        data["opening_balance"] = data["opening_balance"].replace(",", "")
        data["reminders"] = request.POST.get("reminders") == "on"
        data["id"] = str(customer.pk) if customer else str(uuid.uuid4())
        ok, extra = run(request, "customer", data, "Customer saved.")
        if ok:
            return redirect("shopapp:statement", pk=extra.get("customer", data["id"]))
        return render(request, "shop/customer_form.html", {"customer": customer, "data": data, "kinds": CUSTOMER_KINDS})
    return render(request, "shop/customer_form.html", {"customer": customer, "data": None, "kinds": CUSTOMER_KINDS})


def statement(request, pk):
    customer = get_object_or_404(Customer, pk=pk, shop=request.shop)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "pay":
            run(request, "credit_payment", {"customer": str(customer.pk), "amount": request.POST.get("amount", "").replace(",", ""),
                                            "method": request.POST.get("method", "cash")}, "Payment saved.")
        elif action == "remind":
            if over_limit(f"remind:{customer.pk}", 3, 3600):
                messages.error(request, _t(request, "A reminder went to this customer a moment ago."))
            else:
                try:
                    sent = credit.remind(customer)
                    messages.success(request, _t(request, "Reminder sent.") if sent else _t(request, "The SMS could not be sent. It is written in the message log."))
                except credit.CreditError as error:
                    messages.error(request, _t(request, str(error)))
        return redirect("shopapp:statement", pk=customer.pk)
    rows = list(reversed(credit.statement(customer, lang=request.lang)))
    return render(request, "shop/statement.html", {"customer": customer, "info": credit.summary(customer), "page": paginate(request, rows, 20),
                                                   "bought": credit.bought(customer), "paid": credit.paid(customer)})


# Close the day
def close(request):
    shop = request.shop
    day = parse_date(request.GET.get("day", "") or request.POST.get("day", "")) or timezone.localdate()
    if request.method == "POST":
        notes = {str(face): request.POST.get(f"n{face}", "0") for face in NOTES}
        ok, extra = run(request, "day_close", {"day": day.isoformat(), "notes": notes, "coins": request.POST.get("coins", "0"),
                                               "mpesa_statement": request.POST.get("mpesa_statement", "").replace(",", ""),
                                               "note": request.POST.get("note", "")}, "The day is closed.")
        return redirect(f"{request.path}?day={day.isoformat()}")
    done = DayClose.objects.filter(shop=shop, day=day).select_related("by").first()
    history = DayClose.objects.filter(shop=shop).select_related("by")
    return render(request, "shop/close.html", {"day": day, "figures": expected(shop, day), "done": done, "notes": NOTES,
                                               "page": paginate(request, history, 10), "today": timezone.localdate()})


# Reports
def _period(request, key="all"):
    """The dates a report covers. key is the channel on screen or the report being downloaded."""
    today = timezone.localdate()
    start = parse_date(request.GET.get("from", ""))
    end = parse_date(request.GET.get("to", ""))
    if start and end:
        start, end = periods.fit(start, end, key)
        return start, end, "custom"
    allowed = periods.SPANS.get(key, periods.SPANS["all"])
    span = request.GET.get("span")
    span = span if span in allowed else periods.DEFAULT_SPAN.get(key, "month")
    start, end = periods.fit(periods.span_start(span, today), today, key)
    return start, end, span


@needs("profit")
def reports(request):
    channel = request.GET.get("channel", "all")
    channel = channel if channel in figures.CHANNELS else "all"
    start, end, span = _period(request, channel)
    data = figures.summary(request.shop, start, end, channel)
    daily = figures.daily(request.shop, start, end, channel)
    top = figures.top_products(request.shop, start, end, channel)
    owing = figures.customers(request.shop)[:8]
    products = Product.objects.filter(shop=request.shop, active=True)
    low = [p for p in products if p.low][:6]
    peak = max([d["net"] for d in daily] or [0]) or 1
    for d in daily:
        d["bar"] = int(d["net"] * 100 / peak)
        d["profit"] = d["net"] - d["cost"]
    return render(request, "shop/reports.html", {"s": data, "daily": daily[-31:], "top": top, "owing": owing, "low": low, "start": start, "end": end,
                                                 "span": span, "channel": channel, "spans": [(k, periods.LABELS[k]) for k in periods.SPANS[channel]], "stock_value": sum(p.stock_value for p in products)})


@needs("profit")
def report_file(request):
    kind = request.GET.get("kind", "summary")
    kind = kind if kind in ("summary", "retail", "wholesale", "combined") else "summary"
    start, end, _ = _period(request, kind)
    fmt = "xlsx" if request.GET.get("format") == "xlsx" else "pdf"
    lang = request.GET.get("lang") if request.GET.get("lang") in ("en", "sw") else request.lang
    if over_limit(f"report:{request.user.pk}", 30, 600):
        messages.error(request, _t(request, "Too many downloads at once. Please wait a moment."))
        return redirect("shopapp:reports")
    data = excel.build(request.shop, kind, start, end, lang) if fmt == "xlsx" else pdf.build(request.shop, kind, start, end, lang)
    name = pdf.filename(request.shop, kind, start, end, lang, fmt)
    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if fmt == "xlsx" else "application/pdf"
    response = HttpResponse(data, content_type=mime)
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    log(request, "exported", f"Report: {name}", "From the computer", shop=request.shop, platform=False)
    return response


def find(request):
    """The sidebar search: pages, products, customers and receipts, only from this shop."""
    from .context import shop as menu

    q = request.GET.get("q", "").strip()[:60]
    if len(q) < 2 or over_limit(f"find:{request.user.pk}", 120, 60):
        return JsonResponse({"groups": []})
    low = q.lower()
    groups = []
    pages = [{"label": item["label"], "url": item["url"]} for group in menu(request)["shop_nav"] for item in group["items"] if low in item["label"].lower()]
    if pages:
        groups.append({"label": _t(request, "Pages"), "items": pages[:5]})
    products = Product.objects.filter(shop=request.shop, active=True).filter(Q(name__icontains=q) | Q(barcode=q) | Q(category__icontains=q))[:6]
    if products:
        groups.append({"label": _t(request, "Products"), "items": [{"label": p.name, "note": p.stock_label, "url": reverse("shopapp:product", args=[p.pk])}
                                                                   for p in products]})
    if request.member.may("credit"):
        digits = "".join(ch for ch in q if ch.isdigit())
        match = Q(name__icontains=q) | (Q(phone__contains=digits[-9:]) if len(digits) >= 4 else Q(pk__in=[]))
        people = Customer.objects.filter(shop=request.shop, active=True).filter(match)[:5]
        if people:
            groups.append({"label": _t(request, "Customers"), "items": [{"label": c.name, "note": display_phone(c.phone) if c.phone else "", "url": reverse("shopapp:statement", args=[c.pk])}
                                                                        for c in people]})
    number = q.lstrip("#")
    if number.isdigit():
        sales = Sale.objects.filter(shop=request.shop, number=int(number))[:3]
        if sales:
            groups.append({"label": _t(request, "Receipts"), "items": [{"label": f"#{s.number}", "note": f"TSh {s.total:,}", "url": reverse("shopapp:receipt", args=[s.pk])}
                                                                       for s in sales]})
    return JsonResponse({"groups": groups})


def _estimates_on():
    from siteconfig.models import EstimateSettings

    return EstimateSettings.load().enabled


@needs("profit")
def estimates_view(request):
    """Trends, next month's estimate and advice. Worked out only when the owner asks, as it reads many records."""
    if not _estimates_on():
        raise Http404()
    from reports import charts, estimates

    months = estimates.months_or_default(request.GET.get("months"))
    ctx = {"months": months, "choices": estimates.MONTHS, "lang": request.lang}
    if request.GET.get("run"):
        if over_limit(f"estimates:{request.user.pk}", 20, 600):
            messages.error(request, _t(request, "Too many requests at once. Please wait a moment."))
            return redirect(f"{request.path}?months={months}")
        e = estimates.build(request.shop, months, request.lang)
        s, a = e["series"], e["ahead"]
        ctx.update({
            "e": e,
            "chart_sales": charts.line_chart(e["labels"], [("c1", s["net"], a["net"]), ("c2", s["gross_profit"], a["gross_profit"]),
                                                            ("c3", s["net_profit"], a["net_profit"])], e["future"], _t(request, "Sales and profit")),
            "chart_costs": charts.line_chart(e["labels"], [("c2", s["gross_profit"], a["gross_profit"]), ("c4", s["expenses"], a["expenses"])],
                                             e["future"], _t(request, "Profit and expenses")),
            "chart_products": charts.line_chart(e["labels"], [(f"p{i + 1}", line["values"], None) for i, line in enumerate(e["lines"])],
                                                None, _t(request, "Profit from your best products")),
            "change_pct": round(e["change"] * 100),
        })
    return render(request, "shop/estimates.html", ctx)


@needs("profit")
def estimates_file(request):
    if not _estimates_on():
        raise Http404()
    from reports import estimate_files, estimates

    months = estimates.months_or_default(request.GET.get("months"))
    fmt = "xlsx" if request.GET.get("format") == "xlsx" else "pdf"
    lang = request.GET.get("lang") if request.GET.get("lang") in ("en", "sw") else request.lang
    if over_limit(f"report:{request.user.pk}", 30, 600):
        messages.error(request, _t(request, "Too many downloads at once. Please wait a moment."))
        return redirect("shopapp:estimates")
    data, mime, name = estimate_files.build(request.shop, months, lang, fmt)
    response = HttpResponse(data, content_type=mime)
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    log(request, "exported", f"Report: {name}", "From the computer", shop=request.shop, platform=False)
    return response


@needs("profit")
def downloads(request):
    start, end, span = _period(request, "summary")
    return render(request, "shop/downloads.html", {"start": start, "end": end, "span": span})


# Settings, staff, plan and help
def settings_view(request):
    shop, member = request.shop, request.member
    if request.method == "POST":
        if not member.is_owner:
            return render(request, "shop/denied.html", status=403)
        for field, length in (("name", 120), ("area", 120), ("tin", 20), ("receipt_footer", 120)):
            value = request.POST.get(field, "").strip()[:length]
            if field != "name" or value:
                setattr(shop, field, value)
        shop.phone = normalise(request.POST.get("phone", "")) or ""
        email = request.POST.get("email", "").strip()[:254]
        shop.email = email if is_email(email) else ""
        if request.POST.get("sells") in ("retail", "wholesale", "both"):
            shop.sells = request.POST["sells"]
        if request.POST.get("receipt_paper") in ("58", "80", "a4"):
            shop.receipt_paper = request.POST["receipt_paper"]
        if request.POST.get("shop_lang") in ("en", "sw"):
            shop.lang = request.POST["shop_lang"]
        try:
            shop.opening_cash = max(0, int(request.POST.get("opening_cash", "0").replace(",", "") or 0))
        except ValueError:
            pass
        for field in ("low_alerts", "day_end_reminder", "print_after_sale", "receipt_name", "sms_receipt"):
            setattr(shop, field, request.POST.get(field) == "on")
        shop.save()
        log(request, "changed", f"Shop settings: {shop.name}", "From the computer", shop=shop, platform=False)
        messages.success(request, _t(request, "Saved."))
        return redirect("shopapp:settings")
    members = Member.objects.filter(shop=shop).select_related("user")
    from shops.services import memberships

    return render(request, "shop/settings.html", {"members": members, "roles": [r for r in ROLES if r[0] != "owner"], "rights": RIGHTS,
                                                  "my_shops": memberships(request.user)})


@owner_only
@require_POST
def staff(request):
    shop = request.shop
    role = request.POST.get("role", "")
    if role not in ("cashier", "clerk", "helper"):
        messages.error(request, _t(request, "Choose a role."))
        return redirect("shopapp:settings")
    rights = [r for r in request.POST.getlist("rights") if r in dict(RIGHTS)]
    member_id = request.POST.get("id")
    from accounts.models import User

    if member_id:
        m = get_object_or_404(Member, pk=member_id, shop=shop)
        if m.is_owner:
            return redirect("shopapp:settings")
        if request.POST.get("remove") == "1":
            m.remove()
            log(request, "changed", f"Staff: {m.user}", "Removed from the shop", shop=shop, platform=False)
            messages.success(request, _t(request, "Removed."))
            return redirect("shopapp:settings")
        m.role, m.rights, m.active, m.removed_at = role, rights, True, None
        m.save()
    else:
        contact, name = request.POST.get("contact", "").strip(), request.POST.get("name", "").strip()[:120]
        target = contact.lower() if is_email(contact) else normalise(contact)
        if not target or not name:
            messages.error(request, _t(request, "Type the person's name and phone number or email."))
            return redirect("shopapp:settings")
        field = "email" if is_email(target) else "phone"
        user = User.objects.filter(**{field: target}).first()
        if user is not None and user.is_staff:
            messages.error(request, _t(request, "This number or email cannot be added."))
            return redirect("shopapp:settings")
        if user is None:
            user = User.objects.create_user(name=name, lang=shop.lang, **{field: target})
        m, created = Member.objects.get_or_create(shop=shop, user=user, defaults={"role": role, "rights": rights})
        if not created:
            m.role, m.rights, m.active, m.removed_at = role, rights, True, None
            m.save()
    log(request, "changed", f"Staff: {m.user}", f"Role {m.get_role_display()}", shop=shop, platform=False)
    messages.success(request, _t(request, "Saved. They sign in with their phone number or email and a code."))
    return redirect("shopapp:settings")


def _picker_due(request):
    shop = request.shop
    return (request.member.is_owner and not shop.setup_done and not request.session.get("lj_picked")
            and not Product.objects.filter(shop=shop).exists())


def welcome(request):
    shop = request.shop
    if request.method == "POST":
        action = request.POST.get("action", "")
        if action in ("pick", "skip"):
            request.session["lj_picked"] = True
            if action == "pick" and request.member.is_owner:
                from stock.starter import product_records

                made = 0
                for record in product_records(request.POST.getlist("item"), request.lang):
                    ok, _, _ = ops.apply(request.member, {"id": str(uuid.uuid4()), "kind": "product", "data": record})
                    made += 1 if ok else 0
                if made:
                    messages.success(request, f"{made} {_t(request, 'products added. Set their prices and stock in Stock.')}")
            return redirect("shopapp:welcome")
        shop.setup_done = True
        shop.save(update_fields=["setup_done"])
        return redirect("shopapp:sell")
    if _picker_due(request) and request.GET.get("step") != "list":
        from stock.starter import groups

        return render(request, "shop/welcome_pick.html", {"groups": groups(request.lang)})
    steps = [
        {"done": Product.objects.filter(shop=shop).exists(), "title": "Add your products", "text": "Name, how you buy and sell it, prices and the stock you have now.", "url": "shopapp:product_new"},
        {"done": Member.objects.filter(shop=shop).count() > 1, "title": "Add your staff", "text": "They sign in with their own phone number. You choose what each one may do.", "url": "shopapp:settings"},
        {"done": Customer.objects.filter(shop=shop).exists(), "title": "Add customers who buy on credit", "text": "Set a credit limit and how many days they have to pay.", "url": "shopapp:customer_new"},
        {"done": DayClose.objects.filter(shop=shop).exists(), "title": "Close your first day", "text": "Count the cash in the drawer and Lejja shows any difference.", "url": "shopapp:close"},
    ]
    return render(request, "shop/welcome.html", {"steps": steps, "plan": request.plan})


@owner_only
def products_template(request):
    from stock.excel_import import template

    response = HttpResponse(template(request.lang), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = 'attachment; filename="lejja-products.xlsx"'
    return response


@owner_only
@require_POST
def products_upload(request):
    """Adds products from the Excel template. Each row goes through the same product record as the phone."""
    from stock.excel_import import read

    back = request.POST.get("next") or reverse("shopapp:stock")
    if not url_has_allowed_host_and_scheme(back, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        back = reverse("shopapp:stock")
    upload = request.FILES.get("file")
    if upload is None or not upload.name.lower().endswith(".xlsx") or upload.size > 2 * 1024 * 1024:
        messages.error(request, _t(request, "Choose an .xlsx file under 2 MB."))
        return redirect(back)
    if over_limit(f"upload:{request.shop.pk}", 10, 3600):
        messages.error(request, _t(request, "Too many attempts. Please wait a few minutes."))
        return redirect(back)
    request.session["lj_picked"] = True
    records, problems = read(upload)
    made = 0
    for record in records:
        ok, _, _ = ops.apply(request.member, {"id": str(uuid.uuid4()), "kind": "product", "data": record})
        made += 1 if ok else 0
    if made:
        messages.success(request, f"{made} {_t(request, 'products added from the file.')}")
        log(request, "created", "Products from Excel", f"{made} products", shop=request.shop, platform=False)
    if problems:
        messages.error(request, f"{_t(request, 'These rows were skipped. Check the numbers:')} {', '.join(problems[:8])}")
    if not made and not problems:
        messages.error(request, _t(request, "No products were found in the file."))
    return redirect(back)


def plan(request):
    shop = request.shop
    price = PlatformSettings.load().monthly_price
    if request.method == "POST":
        if not request.member.is_owner:
            return render(request, "shop/denied.html", status=403)
        if over_limit(f"pay:{shop.pk}", 6, 900):
            messages.error(request, _t(request, "Too many attempts. Please wait a few minutes."))
            return redirect("shopapp:plan")
        try:
            months = int(request.POST.get("months", "1") or 1)
        except ValueError:
            months = 1
        try:
            payment = billing.start_mobile(shop, request.POST.get("phone", ""), request.POST.get("method", ""), months)
            log(request, "payment", f"Plan payment {payment.external_id}", f"TSh {payment.amount:,} started", shop=shop, platform=False)
            messages.success(request, _t(request, "Check your phone and enter your PIN to pay."))
        except billing.BillingError as error:
            messages.error(request, _t(request, str(error)))
        return redirect("shopapp:plan")
    payments = PlanPayment.objects.filter(shop=shop)
    return render(request, "shop/plan.html", {"price": price, "page": paginate(request, payments, 10),
                                              "methods": [m for m in PAY_METHODS if m[0] in ("mpesa", "tigo", "airtel", "halopesa")], "months": [1, 2, 3, 6, 12]})


def help_view(request):
    shop = request.shop
    if request.method == "POST":
        if over_limit(f"support:{request.user.pk}", 6, 3600):
            messages.error(request, _t(request, "Too many messages. Please wait a little."))
            return redirect("shopapp:help")
        body = request.POST.get("text", "").strip()[:3000]
        pk = request.POST.get("ticket")
        if not body:
            messages.error(request, _t(request, "Write your message."))
        elif pk:
            ticket = get_object_or_404(Ticket, pk=pk, shop=shop)
            TicketMessage.objects.create(ticket=ticket, author=request.user, text=body)
            ticket.state = "open"
            ticket.save(update_fields=["state", "updated_at"])
            messages.success(request, _t(request, "Sent."))
        else:
            subject = request.POST.get("subject", "").strip()[:120] or body[:60]
            ticket = Ticket.objects.create(shop=shop, subject=subject, opened_by=request.user)
            TicketMessage.objects.create(ticket=ticket, author=request.user, text=body)
            messages.success(request, _t(request, "Sent. The Lejja team will answer here."))
        return redirect("shopapp:help")
    tickets = Ticket.objects.filter(shop=shop).prefetch_related("messages")
    return render(request, "shop/help.html", {"page": paginate(request, tickets, 8)})
