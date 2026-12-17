from decimal import Decimal
from datetime import timedelta

from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django.views.decorators.http import require_GET
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import MultiPartParser

from accounts.models import User
from audit.utils import log
from billing import services as billing
from billing.models import PlanPayment
from cashbook.services import expected
from credit import services as credit
from credit.models import Customer, Payment
from expenses.models import Category, Expense, SavedExpense
from lejja.validators import validate_image
from lejja.ratelimit import over_limit
from reports import excel, figures, pdf, periods
from sales.models import Quotation, Sale
from shops.models import RIGHTS, ROLE_DEFAULTS, Member
from shops.phones import is_email, normalise
from siteconfig.models import PlatformSettings
from stock.models import Delivery, Product, StockMove
from support.models import Ticket, TicketMessage

from . import ops, serial
from .auth import IsOwner
from .base import fail, flag, lang, limited, number, ok, page_of, text
from .models import DownloadTicket

FIRST_SYNC_DAYS = 31


def _since(request):
    value = request.query_params.get("since", "")
    moment = parse_datetime(value) if value else None
    if moment is not None and timezone.is_naive(moment):
        moment = timezone.make_aware(moment)
    return moment


@api_view(["GET"])
def pull(request):
    """Everything that changed in the shop since the last pull. The first pull brings the last month of records."""
    shop, member = request.shop, request.member
    since = _since(request)
    now = timezone.now()
    records_from = since or now - timedelta(days=FIRST_SYNC_DAYS)
    products = Product.objects.filter(shop=shop)
    customers = Customer.objects.filter(shop=shop)
    if since:
        products = products.filter(updated_at__gt=since)
    sales = Sale.objects.filter(shop=shop).filter(Q(received_at__gt=records_from) | Q(voided_at__gt=records_from)).prefetch_related("lines").select_related("by")
    expenses = Expense.objects.filter(shop=shop).filter(Q(received_at__gt=records_from) | Q(voided_at__gt=records_from)).select_related("category", "by")
    payments = Payment.objects.filter(shop=shop).filter(Q(created_at__gt=records_from) | Q(voided_at__gt=records_from))
    deliveries = Delivery.objects.filter(shop=shop, created_at__gt=records_from).prefetch_related("lines")
    quotes = Quotation.objects.filter(shop=shop, changed_at__gt=records_from).prefetch_related("lines").select_related("by")
    # A staff member only receives the records of the menus they may open.
    if not member.may("customers"):
        payments = payments.none()
    if not (member.may("customers") or member.may("credit")):
        customers = customers.none()
    if not member.may("expenses"):
        expenses = expenses.none()
    if not member.may("stock"):
        deliveries = deliveries.none()
    if not member.may("invoices"):
        quotes = quotes.none()
    if not any(member.may(r) for r in ("sell", "close", "profit", "invoices")):
        sales = sales.none()
    info = dict((c.pk, i) for c, i in credit.balances(shop))
    price = PlatformSettings.load().monthly_price
    shop.last_sync_at = now
    shop.save(update_fields=["last_sync_at"])
    from siteconfig.releases import latest

    return ok({
        "app": latest() if request.headers.get("X-App-Platform", "android") != "ios" else {},
        "server_time": now.isoformat(),
        "shop": serial.shop(shop, member), "plan": serial.plan(billing.plan_of(shop), price),
        "products": [serial.product(p) for p in products],
        "customers": [serial.customer(c, info.get(c.pk, {"owed": c.opening_balance, "days": 0, "overdue": False, "over_limit": False})) for c in customers],
        "categories": [serial.category(c) for c in Category.objects.filter(shop=shop)] if member.may("expenses") else [],
        "saved_expenses": [serial.saved(s) for s in SavedExpense.objects.filter(shop=shop)] if member.may("expenses") else [],
        "members": [serial.member(m) for m in Member.objects.filter(shop=shop).select_related("user")] if member.is_owner else [],
        "sales": [serial.sale(s) for s in sales[:2000]],
        "expenses": [serial.expense(e) for e in expenses[:1000]],
        "payments": [serial.payment(p) for p in payments[:1000]],
        "deliveries": [serial.delivery(d) for d in deliveries[:300]],
        "quotations": [serial.quotation(q) for q in quotes[:500]],
        "full": since is None,
    })


@api_view(["POST"])
def push(request):
    """Records saved on the phone while it was offline, oldest first. Each gets its own answer."""
    items = request.data.get("ops")
    if not isinstance(items, list) or len(items) > 300:
        return fail("Send between 1 and 300 records at a time.", request=request)
    results = []
    for op in items:
        if not isinstance(op, dict):
            results.append({"id": None, "ok": False, "error": "This record could not be read."})
            continue
        done, error, extra = ops.apply(request.member, op)
        results.append({"id": str(op.get("id")), "ok": done, "error": error, **extra})
    request.shop.last_sync_at = timezone.now()
    request.shop.save(update_fields=["last_sync_at"])
    return ok({"results": results, "server_time": timezone.now().isoformat()})


@api_view(["GET", "POST"])
@parser_classes([MultiPartParser])
def expense_receipt(request, pk):
    """GET shows the receipt photo to people of the shop who see expenses; POST adds one."""
    expense = get_object_or_404(Expense, pk=pk, shop=request.shop)
    if not request.member.may("expenses"):
        return fail("You do not have access to this.", 403, request=request)
    if request.method == "GET":
        if not expense.receipt:
            return fail("No photo.", 404, request=request)
        response = FileResponse(expense.receipt.open("rb"))
        response["Cache-Control"] = "private, no-store"
        return response
    photo = request.FILES.get("photo")
    if photo is None:
        return fail("Choose a photo of the receipt.", request=request)
    try:
        validate_image(photo)
    except Exception as error:  # noqa: BLE001 - the validator explains what is wrong
        return fail(str(getattr(error, "message", error)), request=request)
    expense.receipt = photo
    expense.save(update_fields=["receipt"])
    return ok(message="Receipt saved.", request=request)


@api_view(["GET", "POST"])
def product_photo(request, pk):
    """GET the product's photo; POST a new one (people who may change stock or prices)."""
    product = get_object_or_404(Product, pk=pk, shop=request.shop)
    if request.method == "GET":
        if not product.photo:
            return fail("No photo.", 404, request=request)
        response = FileResponse(product.photo.open("rb"))
        response["Cache-Control"] = "private, max-age=3600"
        return response
    member = request.member
    if not (member.is_owner or member.may("stock") or member.may("prices")):
        return fail("You do not have this menu in this shop. Ask the owner.", 403, request=request)
    photo = request.FILES.get("photo")
    if photo is None:
        return fail("Choose a photo.", request=request)
    try:
        validate_image(photo)
    except Exception as error:  # noqa: BLE001 - the validator explains what is wrong
        return fail(str(getattr(error, "message", error)), request=request)
    product.photo = photo
    product.save(update_fields=["photo", "updated_at"])
    return ok(message="Photo saved.", request=request)


@api_view(["POST"])
def move_void(request, pk):
    try:
        ops.void_move(request.member, pk, text(request, "reason", 200))
    except ops.OpError as error:
        return fail(str(error), request=request)
    return ok(message="Voided.", request=request)


@api_view(["GET"])
def stock_card(request, pk):
    from stock.services import FILTERS, card_figures

    product = get_object_or_404(Product, pk=pk, shop=request.shop)
    moves = StockMove.objects.filter(product=product).select_related("by")
    show = request.query_params.get("show", "all")
    if show in FILTERS:
        moves = moves.filter(kind__in=FILTERS[show])
    page, meta = page_of(request, moves)
    rows = [{"id": str(m.pk), "kind": m.kind, "change": m.change_label(product), "balance": m.balance_label(product), "reason": m.reason, "ref": m.ref,
             "by": str(m.by) if m.by_id else "", "at": serial.when(m.created_at), "voided": m.voided} for m in page]
    fig = card_figures(product)
    figures = {k: (str(v) if isinstance(v, Decimal) else v) for k, v in fig.items()}
    return ok({"product": serial.product(product), "moves": rows, "figures": figures, **meta})


@api_view(["GET"])
def sales_find(request):
    """Every receipt of the shop, found by number, item or customer, twenty to a page, for the Receipts and invoices screen."""
    if not request.member.may("sell"):
        return fail("You do not have access to this.", 403, request=request)
    qs = Sale.objects.filter(shop=request.shop).select_related("by", "customer").prefetch_related("lines")
    method = request.query_params.get("method", "")
    if method in ("cash", "mpesa", "bank", "credit"):
        qs = qs.filter(method=method)
    find = str(request.query_params.get("q", "")).strip()[:60]
    if find:
        match = Q(customer__name__icontains=find) | Q(lines__name__icontains=find)
        if find.isdigit():
            match |= Q(number=int(find))
        qs = qs.filter(match).distinct()
    page, info = page_of(request, qs, 20)
    rows = []
    for s in page:
        row = serial.sale(s)
        row["customer_name"] = s.customer.name if s.customer_id else ""
        rows.append(row)
    return ok({"sales": rows, **info, "pages": page.paginator.num_pages})


@api_view(["GET"])
def statement(request, pk):
    customer = get_object_or_404(Customer, pk=pk, shop=request.shop)
    rows = credit.statement(customer, lang=lang(request))
    return ok({"customer": serial.customer(customer, credit.summary(customer)),
               "rows": [{**r, "when": serial.when(r["when"])} for r in rows[-200:]]})


@api_view(["POST"])
def remind(request, pk):
    customer = get_object_or_404(Customer, pk=pk, shop=request.shop)
    if limited(request, f"remind-{pk}", 3, 3600):
        return fail("A reminder went to this customer a moment ago.", 429, request=request)
    try:
        sent = credit.remind(customer)
    except credit.CreditError as error:
        return fail(str(error), request=request)
    return ok({"sent": sent}, "Reminder sent." if sent else "The SMS could not be sent. It is written in the message log.", request=request)


@api_view(["GET"])
def close_figures(request):
    day = parse_date(request.query_params.get("day", "")) or timezone.localdate()
    return ok({"day": day.isoformat(), **expected(request.shop, day)})


def _period(request, key="all"):
    today = timezone.localdate()
    start = parse_date(request.query_params.get("from", "") or str(request.data.get("from", "") if hasattr(request, "data") else "")) or today
    end = parse_date(request.query_params.get("to", "") or str(request.data.get("to", "") if hasattr(request, "data") else "")) or today
    return periods.fit(start, end, key)


@api_view(["GET"])
def report_summary(request):
    if not request.member.may("profit"):
        return fail("You may not see profit and reports. Ask the owner.", 403, request=request)
    channel = request.query_params.get("channel", "all")
    channel = channel if channel in figures.CHANNELS else "all"
    start, end = _period(request, channel)
    data = figures.summary(request.shop, start, end, channel)
    data["from"], data["to"] = start.isoformat(), end.isoformat()
    daily = [{**{k: v for k, v in d.items() if k != "close"}, "day": d["day"].isoformat()} for d in figures.daily(request.shop, start, end, channel)]
    top_raw = figures.top_products(request.shop, start, end, channel)
    top = [{**p, "qty": str(p["qty"])} for p in top_raw]
    p_start, p_end = figures.previous(start, end)
    before = figures.summary(request.shop, p_start, p_end, channel)
    owing = figures.customers(request.shop)
    stock_rows = figures.stock_position(request.shop) if request.member.may("stock") else []
    points = figures.key_points(data, before, top_raw, owing if request.member.may("customers") else [], stock_rows, lang(request))
    trend = [{"label": t["label"], "net": t["net"], "net_profit": t["net_profit"]} for t in figures.six_months(request.shop, end)]
    compare = {k: figures.change(data[k], before[k]) for k in ("net", "gross_profit", "expenses", "net_profit")}
    stock = [{**r, "sold": str(r["sold"])} for r in stock_rows]
    return ok({"summary": data, "daily": daily, "top": top, "owing": owing[:20], "points": points, "trend": trend, "compare": compare,
               "costs": figures.cost_split(data), "stock": stock})


@api_view(["GET"])
def report_estimates(request):
    """Trends, next month's estimate and advice, in the app's language."""
    from siteconfig.models import EstimateSettings

    from reports import estimates

    if not EstimateSettings.load().enabled:
        return fail("Estimates are not available right now.", 404, request=request)
    if over_limit(f"estimates:{request.user.pk}", 20, 600):
        return fail("Too many requests at once. Please wait a moment.", 429, request=request)
    e = estimates.build(request.shop, request.query_params.get("months"), lang(request))
    e["from"], e["to"] = e["from"].isoformat(), e["to"].isoformat()
    return ok(e)


@api_view(["POST"])
def download_ticket(request):
    """A single use link the phone opens in the browser for a PDF or Excel report, a quotation or a receipt."""
    kind = text(request, "kind", 10)
    if kind in ("quote", "receipt"):
        from sales.models import Quotation, Sale

        if not (request.member.may("invoices") if kind == "quote" else (request.member.may("sell") or request.member.may("invoices"))):
            return fail("You do not have this menu in this shop. Ask the owner.", 403, request=request)
        model = Quotation if kind == "quote" else Sale
        item = model.objects.filter(shop=request.shop, pk=request.data.get("id")).first() if _is_uuid(request.data.get("id")) else None
        if item is None:
            return fail("It has not reached the server yet. Try again in a moment.", 404, request=request)
        ticket = DownloadTicket.objects.create(user=request.user, shop=request.shop, params={"kind": kind, "id": str(item.pk), "lang": lang(request)})
        from django.urls import reverse

        return ok({"url": request.build_absolute_uri(reverse("api:download", args=[ticket.pk]))})
    kind = text(request, "kind", 10)
    if not request.member.may("estimates" if kind == "estimates" else "profit"):
        return fail("You do not have this menu in this shop. Ask the owner.", 403, request=request)
    fmt = text(request, "format", 5)
    if kind not in ("summary", "retail", "wholesale", "combined", "estimates") or fmt not in ("pdf", "xlsx"):
        return fail("Choose a report and a file type.", request=request)
    start, end = _period(request, "summary" if kind == "estimates" else kind)
    params = {"kind": kind, "format": fmt, "from": start.isoformat(), "to": end.isoformat(), "lang": lang(request)}
    if kind == "estimates":
        from reports.estimates import months_or_default

        params["months"] = months_or_default(request.data.get("months"))
    ticket = DownloadTicket.objects.create(user=request.user, shop=request.shop, params=params)
    from django.urls import reverse

    return ok({"url": request.build_absolute_uri(reverse("api:download", args=[ticket.pk]))})


@require_GET
def download(request, pk):
    """Opened in the phone's browser. Works once, within five minutes."""
    ticket = DownloadTicket.objects.select_related("shop").filter(pk=pk, used_at__isnull=True, created_at__gte=timezone.now() - timedelta(minutes=5)).first()
    if ticket is None:
        raise Http404()
    DownloadTicket.objects.filter(pk=ticket.pk).update(used_at=timezone.now())
    p = ticket.params
    if p.get("kind") == "owner":
        from shops import overview
        from shops.team import owned

        shops = list(owned(ticket.user).filter(state="active"))
        if not shops:
            raise Http404()
        data = pdf.owner_report(ticket.user, overview.build(shops, p.get("span", "month")), p.get("lang", "sw"))
        response = HttpResponse(data, content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="Lejja all shops {timezone.localdate():%Y-%m-%d}.pdf"'
        return response
    if p.get("kind") in ("quote", "receipt"):
        from sales import pdf as rolls
        from sales.models import Quotation, Sale

        if p["kind"] == "quote":
            item = Quotation.objects.select_related("shop", "by").prefetch_related("lines").filter(shop=ticket.shop, pk=p["id"]).first()
            data, name = (rolls.quote_pdf(item, p["lang"]), rolls.filename("invoice", item.number)) if item else (None, "")
        else:
            item = Sale.objects.select_related("shop", "by", "customer").prefetch_related("lines").filter(shop=ticket.shop, pk=p["id"]).first()
            data, name = (rolls.sale_pdf(item, p["lang"]), rolls.filename("receipt", item.number)) if item else (None, "")
        if data is None:
            raise Http404()
        response = HttpResponse(data, content_type="application/pdf")
        response["Content-Disposition"] = f'{"attachment" if request.GET.get("dl") == "1" else "inline"}; filename="{name}"'
        return response
    start, end = parse_date(p["from"]), parse_date(p["to"])
    if p["kind"] == "estimates":
        from reports import estimate_files

        data, mime, name = estimate_files.build(ticket.shop, p.get("months"), p["lang"], p["format"])
        response = HttpResponse(data, content_type=mime)
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        log(request, "exported", f"Report: {name}", "From the app", actor=ticket.user, shop=ticket.shop, platform=False)
        return response
    if p["format"] == "pdf":
        data, mime = pdf.build(ticket.shop, p["kind"], start, end, p["lang"]), "application/pdf"
    else:
        data, mime = excel.build(ticket.shop, p["kind"], start, end, p["lang"]), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    name = pdf.filename(ticket.shop, p["kind"], start, end, p["lang"], p["format"])
    response = HttpResponse(data, content_type=mime)
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    log(request, "exported", f"Report: {name}", "From the app", actor=ticket.user, shop=ticket.shop, platform=False)
    return response


@api_view(["GET", "POST"])
@permission_classes([IsOwner])
def starter(request):
    """The first screen of a new shop: products to pick with one tap, then added without prices."""
    from stock.starter import groups, product_records

    if request.method == "GET":
        return ok({"groups": groups(lang(request))})
    keys = request.data.get("items") if isinstance(request.data.get("items"), list) else []
    import uuid

    made = 0
    for record in product_records([str(k) for k in keys], lang(request)):
        done, _, _ = ops.apply(request.member, {"id": str(uuid.uuid4()), "kind": "product", "data": record})
        made += 1 if done else 0
    return ok({"added": made})


def _is_uuid(value):
    import uuid

    try:
        uuid.UUID(str(value))
        return True
    except (TypeError, ValueError, AttributeError):
        return False


@api_view(["POST"])
@permission_classes([IsOwner])
def shop_settings(request):
    shop = request.shop
    for field, length in (("name", 120), ("area", 120), ("tin", 20), ("receipt_footer", 120)):
        if field in request.data:
            value = text(request, field, length)
            if field != "name" or value:
                setattr(shop, field, value)
    if "phone" in request.data:
        shop.phone = normalise(text(request, "phone", 20)) or ""
    if "email" in request.data:
        value = text(request, "email", 254)
        shop.email = value if is_email(value) else ""
    if request.data.get("sells") in ("retail", "wholesale", "both"):
        shop.sells = request.data["sells"]
    if request.data.get("receipt_paper") in ("58", "80", "a4"):
        shop.receipt_paper = request.data["receipt_paper"]
    if request.data.get("lang") in ("en", "sw"):
        shop.lang = request.data["lang"]
    if "opening_cash" in request.data:
        shop.opening_cash = max(0, number(request, "opening_cash"))
    for field in ("low_alerts", "day_end_reminder", "print_after_sale", "receipt_name", "sms_receipt", "setup_done"):
        if field in request.data:
            setattr(shop, field, flag(request, field))
    shop.save()
    log(request._request, "changed", f"Shop settings: {shop.name}", "From the app", shop=shop, platform=False)
    return ok({"shop": serial.shop(shop, request.member)}, "Saved.", request=request)


@api_view(["POST"])
@permission_classes([IsOwner])
def staff_save(request):
    """Adds a person by phone or email, or changes their role and rights. They sign in with a code."""
    shop = request.shop
    role = text(request, "role", 8)
    if role not in ("cashier", "clerk", "helper"):
        return fail("Choose a role.", request=request)
    rights = [r for r in (request.data.get("rights") or []) if r in dict(RIGHTS)] if isinstance(request.data.get("rights"), list) else ROLE_DEFAULTS[role]
    member_id = number(request, "id")
    if member_id:
        member = get_object_or_404(Member, pk=member_id, shop=shop)
        if member.is_owner:
            return fail("The owner's role cannot change.", request=request)
        if "active" in request.data and not flag(request, "active"):
            member.remove()
            log(request._request, "changed", f"Staff: {member.user}", "Removed from the shop", shop=shop, platform=False)
            return ok(message="Removed.", request=request)
        member.role, member.rights = role, rights
        member.active, member.removed_at = True, None
        member.save()
    else:
        target = text(request, "contact", 254)
        name = text(request, "name", 120)
        target = target.lower() if is_email(target) else normalise(target)
        if not target or not name:
            return fail("Type the person's name and phone number or email.", request=request)
        field = "email" if is_email(target) else "phone"
        user = User.objects.filter(**{field: target}).first()
        if user is not None and user.is_staff:
            return fail("This number or email cannot be added.", request=request)
        if user is None:
            user = User.objects.create_user(name=name, lang=shop.lang, **{field: target})
        member, created = Member.objects.get_or_create(shop=shop, user=user, defaults={"role": role, "rights": rights})
        if not user.has_usable_password():
            from shops.team import invite

            invite(request.user, user, [shop], lang(request))
        if not created:
            member.role, member.rights, member.active, member.removed_at = role, rights, True, None
            member.save()
    log(request._request, "changed", f"Staff: {member.user}", f"Role {member.get_role_display()}", shop=shop, platform=False)
    return ok({"members": [serial.member(m) for m in Member.objects.filter(shop=shop).select_related("user")]}, "Saved.", request=request)


@api_view(["GET"])
def plan(request):
    price = PlatformSettings.load().monthly_price
    payments = PlanPayment.objects.filter(shop=request.shop)[:12]
    return ok({"plan": serial.plan(billing.plan_of(request.shop), price),
               "shop_count": request.shop.owner.owned_shops.exclude(state="closing").count(),
               "payments": [{"id": str(p.pk), "amount": p.amount, "months": p.months, "tier": p.tier, "method": p.get_method_display(), "state": p.state,
                             "at": serial.when(p.created_at)} for p in payments]})


@api_view(["POST"])
@permission_classes([IsOwner])
def plan_pay(request):
    if limited(request, "pay", 6, 900):
        return fail("Too many attempts. Please wait a few minutes.", 429, request=request)
    try:
        payment = billing.start_mobile(request.shop, text(request, "phone", 20), text(request, "method", 9), number(request, "months", 1),
                                       text(request, "tier", 6) or None)
    except billing.BillingError as error:
        return fail(str(error), request=request)
    log(request._request, "payment", f"Plan payment {payment.external_id}", f"TSh {payment.amount:,} started", shop=request.shop, platform=False)
    return ok({"payment": str(payment.pk)}, "Check your phone and enter your PIN to pay.", request=request)


@api_view(["GET"])
def plan_payment(request, pk):
    payment = get_object_or_404(PlanPayment, pk=pk, shop=request.shop)
    return ok({"state": payment.state, "plan": serial.plan(billing.plan_of(request.shop), PlatformSettings.load().monthly_price)})


@api_view(["GET"])
def support_list(request):
    tickets = Ticket.objects.filter(shop=request.shop).prefetch_related("messages")[:30]
    return ok({"tickets": [{"id": t.pk, "subject": t.subject, "state": t.state, "updated_at": serial.when(t.updated_at),
                            "messages": [{"text": m.text, "team": m.from_team, "at": serial.when(m.created_at)} for m in t.messages.all()]} for t in tickets]})


@api_view(["POST"])
def support_new(request):
    subject, body = text(request, "subject", 120), text(request, "text", 3000)
    if not subject or not body:
        return fail("Write what you need help with.", request=request)
    if limited(request, "support", 6, 3600):
        return fail("Too many messages. Please wait a little.", 429, request=request)
    ticket = Ticket.objects.create(shop=request.shop, subject=subject, opened_by=request.user)
    TicketMessage.objects.create(ticket=ticket, author=request.user, text=body)
    return ok({"id": ticket.pk}, "Sent. The Lejja team will answer here.", 201, request=request)


@api_view(["POST"])
def support_reply(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk, shop=request.shop)
    body = text(request, "text", 3000)
    if not body:
        return fail("Write your message.", request=request)
    TicketMessage.objects.create(ticket=ticket, author=request.user, text=body)
    ticket.state = "open"
    ticket.save(update_fields=["state", "updated_at"])
    return ok(message="Sent.", request=request)
