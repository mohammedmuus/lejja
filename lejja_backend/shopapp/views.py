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
from cashbook.services import bounds, expected
from credit import services as credit
from credit.models import KINDS as CUSTOMER_KINDS, Customer, Payment
from expenses.models import PAID_FROM, Category, Expense, SavedExpense
from lejja.i18n import tr
from lejja.ratelimit import over_limit
from lejja.validators import validate_image
from reports import excel, figures, pdf, periods
from sales import pdf as rolls
from sales.models import Quotation, Sale
from shops.models import Member
from shops.phones import display as display_phone, is_email, normalise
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


LANDING = (("sell", "shopapp:sell"), ("invoices", "shopapp:quotations"), ("stock", "shopapp:stock"), ("expenses", "shopapp:expenses"),
           ("customers", "shopapp:customers"), ("profit", "shopapp:reports"), ("close", "shopapp:close"))


def first_page(member):
    """The first menu this person may open, so nobody lands on a page they cannot use."""
    for right, name in LANDING:
        if member.may(right):
            return reverse(name)
    return reverse("shopapp:settings")


def home(request):
    if request.member is None:
        return redirect("shopapp:owner")
    return redirect(first_page(request.member))


# Sell
def sell(request):
    shop, member = request.shop, request.member
    products = list(Product.objects.filter(shop=shop, active=True).order_by("-sold_count", "name"))
    categories = sorted({p.category for p in products if p.category})
    customers = Customer.objects.filter(shop=shop, active=True) if (member.may("credit") or member.may("customers")) else Customer.objects.none()
    today = timezone.localdate()
    start = timezone.now() - timedelta(days=1)
    recent = Sale.objects.filter(shop=shop, created_at__gte=start).select_related("by", "customer").prefetch_related("lines")[:60]
    cards = figures.today_cards(shop)
    if request.GET.get("sold"):
        messages.success(request, f"{_t(request, 'Sale saved. Stock and profit updated.')} #{request.GET['sold'][:8]}")
        return redirect("shopapp:sell")
    channel = "wholesale" if shop.sells == "wholesale" else "retail"
    from reports.charts import spark
    from voice.services import as_data

    hours = figures.hourly_today(shop)
    return render(request, "shop/sell.html", {
        "spark": spark(hours["values"], hours["labels"], _t(request, "Sales today"), _t(request, "No sales yet today.")), "low_count": sum(1 for p in products if p.low),
        "voice_json": json.dumps(as_data()), "can_expense": member.may("expenses"), "can_stock": member.may("stock"), "can_customers": member.may("customers"),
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


def papers(request):
    """Every receipt, found by number, item, customer or day; invoices sit on the next tab."""
    member = request.member
    if not member.may("sell"):
        return redirect("shopapp:quotations")
    qs = Sale.objects.filter(shop=request.shop).select_related("by", "customer")
    day = parse_date(request.GET.get("day", ""))
    if day:
        a, b = bounds(day)
        qs = qs.filter(created_at__gte=a, created_at__lt=b)
    if request.GET.get("method") in dict(SALE_METHODS):
        qs = qs.filter(method=request.GET["method"])
    find = request.GET.get("q", "").strip()[:60]
    if find:
        match = Q(customer__name__icontains=find) | Q(lines__name__icontains=find)
        if find.isdigit():
            match |= Q(number=int(find))
        qs = qs.filter(match).distinct()
    return render(request, "shop/papers.html", {"page": paginate(request, qs, 20), "day": day, "find": find, "methods": SALE_METHODS,
                                                "can_invoices": member.may("invoices"), "can_receipts": True})


QUOTE_STATES = ("open", "sold", "cancelled")


def quotations(request):
    qs = Quotation.objects.filter(shop=request.shop).select_related("by", "sale")
    state = request.GET.get("state", "open")
    if state in QUOTE_STATES:
        qs = qs.filter(state=state)
    find = request.GET.get("q", "").strip()[:60]
    if find:
        qs = qs.filter(Q(customer_name__icontains=find) | Q(customer_phone__icontains=find) | Q(number__iexact=find if find.isdigit() else -1))
    return render(request, "shop/quotations.html", {"page": paginate(request, qs, 20), "state": state, "find": find, "can_receipts": request.member.may("sell")})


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

        a, b = bounds(day)
        qs = qs.filter(created_at__gte=a, created_at__lt=b)
    if request.GET.get("channel") in ("retail", "wholesale"):
        qs = qs.filter(channel=request.GET["channel"])
    if request.GET.get("method") in ("cash", "mpesa", "bank", "credit"):
        qs = qs.filter(method=request.GET["method"])
    find = request.GET.get("q", "").strip()[:60]
    if find:
        match = Q(customer__name__icontains=find) | Q(lines__name__icontains=find)
        if find.isdigit():
            match |= Q(number=int(find))
        qs = qs.filter(match).distinct()
    return render(request, "shop/sales.html", {"page": paginate(request, qs, 25), "day": day, "find": find, "methods": SALE_METHODS})


SALE_METHODS = (("cash", "Cash"), ("mpesa", "M-Pesa"), ("bank", "Bank"), ("credit", "Credit"))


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
    month_qs = Expense.objects.filter(shop=shop, voided_at__isnull=True, created_at__gte=bounds(month_start)[0])
    total_month = month_qs.aggregate(s=Sum("amount"))["s"] or 0
    month_entries = month_qs.count()
    month_split = list(month_qs.values("category__name").annotate(s=Sum("amount")).order_by("-s")[:6])
    top = month_split[0]["s"] if month_split else 0
    for row in month_split:
        row["pct"] = round(row["s"] * 100 / top) if top else 0
    return render(request, "shop/expenses.html", {
        "month_split": month_split, "month_entries": month_entries, "month_start": month_start,
        "categories": categories, "saved": SavedExpense.objects.filter(shop=shop).select_related("category"), "recorded": qs[:200],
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


def product_photo(request, pk):
    """A product's photo, only for people of the shop."""
    item = get_object_or_404(Product, pk=pk, shop=request.shop)
    if not item.photo:
        raise Http404()
    response = FileResponse(item.photo.open("rb"))
    response["Cache-Control"] = "private, max-age=3600"
    response["Content-Disposition"] = "inline"
    return response


def _save_photo(request, product_id):
    """Keeps the photo sent with the product form, after checking it is a real image."""
    upload = request.FILES.get("photo")
    if not upload:
        return
    item = Product.objects.filter(shop=request.shop, pk=product_id).first()
    if item is None:
        return
    try:
        validate_image(upload)
    except Exception as error:  # noqa: BLE001 - the validator explains what is wrong
        messages.error(request, _t(request, str(getattr(error, "message", error))))
        return
    item.photo = upload
    item.save(update_fields=["photo", "updated_at"])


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
    """Deliveries go in the way products are sold: tap, scan or speak, then check the lines and pay the supplier."""
    from voice.services import as_data

    products = list(Product.objects.filter(shop=request.shop, active=True).order_by("-sold_count", "name"))
    if request.GET.get("received"):
        messages.success(request, f"{_t(request, 'Stock received.')} {request.GET['received'][:20]}")
        return redirect("shopapp:stock")
    return render(request, "shop/stock_in.html", {
        "products": products, "products_json": json.dumps([serial.product(p) for p in products]),
        "voice_json": json.dumps(as_data()), "categories": sorted({p.category for p in products if p.category}),
        "paid_by": [("cash", "Cash"), ("mpesa", "M-Pesa"), ("bank", "Bank"), ("owe", "Owe the supplier")],
    })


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
            _save_photo(request, extra.get("product", data["id"]))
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
    from stock.services import FILTERS, card_figures

    moves = StockMove.objects.filter(product=item).select_related("by", "product")
    show = request.GET.get("show", "all")
    if show in FILTERS:
        moves = moves.filter(kind__in=FILTERS[show])
    return render(request, "shop/product.html", {"product": item, "page": paginate(request, moves, 20), "fig": card_figures(item), "show": show,
                                                 "filters": [("all", "All"), ("sales", "Sales"), ("in", "Stock in"), ("adjust", "Adjustments")]})


# Customers and credit
def _send_reminder(request, customer):
    """One SMS with the amount owed, at most three an hour for the same customer. Returns True when it went."""
    if over_limit(f"remind:{customer.pk}", 3, 3600):
        return False
    try:
        return credit.remind(customer)
    except credit.CreditError:
        return False


def customers(request):
    shop = request.shop
    member = request.member
    if request.method == "POST":
        action = request.POST.get("action")
        target = Customer.objects.filter(shop=shop, pk=request.POST.get("customer") or None).first() if action in ("pay", "remind") else None
        back = reverse("shopapp:customers") + (f"?c={target.pk}" if target else "")
        if action == "pay" and target:
            run(request, "credit_payment", {"customer": str(target.pk), "amount": request.POST.get("amount", "").replace(",", ""),
                                            "method": request.POST.get("method", "cash")}, "Payment saved.")
        elif action == "remind" and target:
            if _send_reminder(request, target):
                messages.success(request, _t(request, "Reminder sent."))
            else:
                messages.error(request, _t(request, "The SMS could not be sent. It is written in the message log."))
        elif action == "remind_all" and (member.is_owner or member.may("customers")):
            if over_limit(f"remind-all:{shop.pk}", 2, 3600):
                messages.error(request, _t(request, "Reminders went out a moment ago. Try again later."))
            else:
                sent = sum(1 for c, i in credit.balances(shop) if i["overdue"] and c.phone and _send_reminder(request, c))
                messages.success(request, f"{_t(request, 'Reminders sent')}: {sent}")
        return redirect(back)
    all_rows = credit.balances(shop)
    rows = list(all_rows)
    q = request.GET.get("q", "").strip().lower()[:60]
    if q:
        rows = [(c, i) for c, i in rows if q in c.name.lower() or q in c.phone]
    show = request.GET.get("show", "all")
    if show == "owe":
        rows = [(c, i) for c, i in rows if i["owed"] > 0]
    elif show == "overdue":
        rows = [(c, i) for c, i in rows if i["overdue"]]
    elif show == "paid":
        rows = [(c, i) for c, i in rows if i["owed"] <= 0]
    rows.sort(key=lambda r: -r[1]["owed"])
    owed = sum(i["owed"] for _, i in all_rows if i["owed"] > 0)
    over_30 = sum(i["owed"] for _, i in all_rows if i["owed"] > 0 and i["days"] > 30)
    with_balance = sum(1 for _, i in all_rows if i["owed"] > 0)
    overdue = sum(1 for _, i in all_rows if i["overdue"])
    month_start = timezone.localdate().replace(day=1)
    paid_month = Payment.objects.filter(shop=shop, voided_at__isnull=True, created_at__gte=bounds(month_start)[0]).aggregate(s=Sum("amount"))["s"] or 0
    picked = None
    pick_id = request.GET.get("c", "")
    if pick_id:
        found = Customer.objects.filter(shop=shop, pk=pick_id).first() if len(pick_id) == 36 else None
        if found:
            info = credit.summary(found)
            lines = list(reversed(credit.statement(found, lang=request.lang)))[:4]
            used = min(100, round(info["owed"] * 100 / found.limit)) if found.limit else 0
            quick = [x for x in [info["owed"], 100000, 50000] if 0 < x <= info["owed"]]
            picked = {"c": found, "info": info, "lines": lines, "used": used, "quick": list(dict.fromkeys(quick))}
    return render(request, "shop/customers.html", {"page": paginate(request, rows, 20), "q": q, "show": show, "owed": owed, "overdue": overdue,
                                                   "count": len(all_rows), "over_30": over_30, "with_balance": with_balance, "paid_month": paid_month,
                                                   "picked": picked, "can_pay": member.is_owner or member.may("customers")})


CREDIT_CHIPS = {"limit_chips": [100000, 250000, 500000, 1000000], "day_chips": [7, 14, 30]}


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
        return render(request, "shop/customer_form.html", {"customer": customer, "data": data, "kinds": CUSTOMER_KINDS, **CREDIT_CHIPS})
    return render(request, "shop/customer_form.html", {"customer": customer, "data": None, "kinds": CUSTOMER_KINDS, **CREDIT_CHIPS})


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
        return redirect(f"{request.path}?day={day.isoformat()}{'&closed=1' if ok else ''}")
    done = DayClose.objects.filter(shop=shop, day=day).select_related("by").first()
    history = DayClose.objects.filter(shop=shop).select_related("by")
    closed = done if (done and request.GET.get("closed") == "1") else None
    return render(request, "shop/close.html", {"day": day, "figures": expected(shop, day), "done": done, "notes": NOTES, "closed": closed,
                                               "put_away": (closed.counted - shop.opening_cash) if closed else 0, "opening": shop.opening_cash,
                                               "can_profit": request.member.may("profit"),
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
    owing = figures.customers(request.shop)[:8] if request.member.may("customers") else []
    products = Product.objects.filter(shop=request.shop, active=True)
    low = [p for p in products if p.low][:6] if request.member.may("stock") else []
    peak = max([d["net"] for d in daily] or [0]) or 1
    for d in daily:
        d["bar"] = int(d["net"] * 100 / peak)
        d["profit"] = d["net"] - d["cost"]
    from reports.charts import line_chart

    p_start, p_end = figures.previous(start, end)
    before = figures.summary(request.shop, p_start, p_end, channel)
    trend = figures.six_months(request.shop, end)
    stock_rows = figures.stock_position(request.shop) if request.member.may("stock") else []
    points = figures.key_points(data, before, top, figures.customers(request.shop) if request.member.may("customers") else [], stock_rows, request.lang)
    lines = [("Net sales", data["net"], before["net"]), ("Cost of goods sold", data["cost"], before["cost"]), ("Gross profit", data["gross_profit"], before["gross_profit"])]
    if channel == "all":
        lines += [("Running expenses", data["expenses"], before["expenses"]), ("Net profit", data["net_profit"], before["net_profit"])]
    compare = [{"name": n, "now": a, "before": b, **figures.change(a, b), "share": round(a * 100 / data["net"], 1) if data["net"] else 0} for n, a, b in lines]
    chart = line_chart([t["label"] for t in trend], [("c1", [t["net"] for t in trend], None), ("c3", [t["net_profit"] for t in trend], None)],
                       title=_t(request, "Last six months"))
    return render(request, "shop/reports.html", {"s": data, "daily": daily[-31:], "top": top, "owing": owing, "low": low, "start": start, "end": end,
                                                 "points": points, "trend_chart": chart, "compare": compare, "before": before, "costs": figures.cost_split(data),
                                                 "stock_rows": stock_rows, "p_start": p_start, "p_end": p_end,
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
    from reports.models import ReportDownload

    ReportDownload.objects.create(shop=request.shop, kind=kind, start=start, end=end, lang=lang, fmt=fmt, by=request.user)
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
    products = (Product.objects.filter(shop=request.shop, active=True).filter(Q(name__icontains=q) | Q(barcode=q) | Q(category__icontains=q))[:6]
                if request.member.may("stock") else [])
    if products:
        groups.append({"label": _t(request, "Products"), "items": [{"label": p.name, "note": p.stock_label, "url": reverse("shopapp:product", args=[p.pk])}
                                                                   for p in products]})
    if request.member.may("customers"):
        digits = "".join(ch for ch in q if ch.isdigit())
        match = Q(name__icontains=q) | (Q(phone__contains=digits[-9:]) if len(digits) >= 4 else Q(pk__in=[]))
        people = Customer.objects.filter(shop=request.shop, active=True).filter(match)[:5]
        if people:
            groups.append({"label": _t(request, "Customers"), "items": [{"label": c.name, "note": display_phone(c.phone) if c.phone else "", "url": reverse("shopapp:statement", args=[c.pk])}
                                                                        for c in people]})
    number = q.lstrip("#")
    if number.isdigit() and request.member.may("sell"):
        sales = Sale.objects.filter(shop=request.shop, number=int(number))[:3]
        if sales:
            groups.append({"label": _t(request, "Receipts"), "items": [{"label": f"#{s.number}", "note": f"TSh {s.total:,}", "url": reverse("shopapp:receipt", args=[s.pk])}
                                                                       for s in sales]})
    return JsonResponse({"groups": groups})


def _estimates_on():
    from siteconfig.models import EstimateSettings

    return EstimateSettings.load().enabled


@needs("estimates")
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


@needs("estimates")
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
    from reports.models import ReportDownload

    start, end, span = _period(request, "summary")
    recent = paginate(request, ReportDownload.objects.filter(shop=request.shop).select_related("by"), 8)
    kinds = [
        ("summary", "Summary report", "Ripoti ya muhtasari", "Profit and loss, expenses, stock and credit for the owner"),
        ("retail", "Retail report", "Ripoti ya rejareja", "What sold each day by the piece or kilo, and how each day closed"),
        ("wholesale", "Wholesale report", "Ripoti ya jumla", "Packs sold each day, how each day closed, and wholesale customers"),
        ("combined", "Combined report", "Ripoti kamili", "Summary first, then the full retail and wholesale detail. Up to one month"),
    ]
    return render(request, "shop/downloads.html", {"start": start, "end": end, "span": span, "recent": recent, "kinds": kinds})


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
    from shops.services import memberships

    return render(request, "shop/settings.html", {"my_shops": memberships(request.user)})


@owner_only
def staff(request):
    """Staff are managed for all shops at once from the owner's pages."""
    return redirect("shopapp:owner_staff")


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
        {"done": Member.objects.filter(shop=shop).count() > 1, "title": "Add your staff", "text": "They sign in with their phone number or email and a password. You choose the shops and menus each one may open.", "url": "shopapp:owner_staff"},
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


def plan(request, layout="shop/base.html", extra=None):
    shop = request.shop
    current = billing.plan_of(shop)
    price = billing.price_of(current)
    if request.method == "POST":
        if not request.member.is_owner:
            return render(request, "shop/denied.html", status=403)
        if over_limit(f"pay:{shop.pk}", 6, 900):
            messages.error(request, _t(request, "Too many attempts. Please wait a few minutes."))
            return redirect(request.path)
        try:
            months = int(request.POST.get("months", "1") or 1)
        except ValueError:
            months = 1
        try:
            payment = billing.start_mobile(shop, request.POST.get("phone", ""), request.POST.get("method", ""), months, request.POST.get("tier") or None)
            log(request, "payment", f"Plan payment {payment.external_id}", f"TSh {payment.amount:,} started", shop=shop, platform=False)
            messages.success(request, _t(request, "Check your phone and enter your PIN to pay."))
        except billing.BillingError as error:
            messages.error(request, _t(request, str(error)))
        return redirect(request.path)
    payments = PlanPayment.objects.filter(owner_id=shop.owner_id)
    shops = shop.owner.owned_shops.exclude(state="closing").count()
    tiers = [{**t, "fits": t["shops"] is None or shops <= t["shops"], "on": t["key"] == current.tier} for t in billing.tiers()]
    return render(request, "shop/plan.html", {"layout": layout, **(extra or {}), "price": price, "page": paginate(request, payments, 10),
                                              "tiers": tiers, "tier": billing.tier(current.tier), "shop_count": shops,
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
