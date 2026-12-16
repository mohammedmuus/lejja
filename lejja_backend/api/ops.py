"""
Records sent by the phone app and by the computer app's screens. Each one has
its own id made on the device, so a record sent twice is saved once. The same
code serves both, so the books never depend on which screen was used.
"""
import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from cashbook import services as cashbook
from credit import services as credit
from credit.models import Customer, KINDS as CUSTOMER_KINDS
from expenses import services as expenses
from expenses.models import Category, Expense, SavedExpense
from sales import services as sales
from sales.models import Quotation, Sale
from stock import services as stock
from stock.models import KINDS as PRODUCT_KINDS, Product, StockMove

from .models import SyncOp

KINDS = {"sale", "sale_void", "quote", "quote_sell", "quote_cancel", "expense", "expense_void", "delivery", "product", "adjust", "count", "customer", "credit_payment",
         "credit_payment_void", "day_close", "saved_expense", "category"}


class OpError(Exception):
    pass


# The menu each kind of record belongs to. A staff member whose menu is off cannot send it,
# from the app or the computer, however the request is made.
OP_RIGHTS = {
    "sale": "sell", "sale_void": "sell", "quote": "invoices", "quote_sell": "invoices", "quote_cancel": "invoices",
    "expense": "expenses", "expense_void": "expenses", "saved_expense": "expenses", "category": "expenses",
    "delivery": "stock", "product": "stock", "adjust": "stock", "count": "stock",
    "customer": ("customers", "credit"), "credit_payment": "customers", "credit_payment_void": "customers", "day_close": "close",
}


def may_send(member, kind):
    right = OP_RIGHTS.get(kind)
    if right is None:
        return True
    if isinstance(right, tuple):
        return any(member.may(r) for r in right)
    return member.may(right)


def _uuid(value):
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        return None


def _when(value):
    if not value:
        return timezone.now()
    moment = parse_datetime(str(value)) if isinstance(value, str) else value if isinstance(value, datetime) else None
    if moment is None:
        return timezone.now()
    if timezone.is_naive(moment):
        moment = timezone.make_aware(moment)
    return min(moment, timezone.now())


def _dec(value, default="0"):
    try:
        return Decimal(str(value if value not in (None, "") else default))
    except (InvalidOperation, ValueError):
        return Decimal(default)


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _text(data, name, length):
    return str(data.get(name, "") or "").strip()[:length]


def _product(shop, pid):
    product = Product.objects.filter(shop=shop, pk=_uuid(pid)).first() if _uuid(pid) else None
    if product is None:
        raise OpError("A product in this record is not in the shop's list.")
    return product


def _customer(shop, cid):
    return Customer.objects.filter(shop=shop, pk=_uuid(cid)).first() if _uuid(cid) else None


def apply(member, op):
    """Applies one record. Returns (ok, error, extra)."""
    shop = member.shop
    op_id = _uuid(op.get("id"))
    kind = op.get("kind")
    data = op.get("data") or {}
    if op_id is None or kind not in KINDS or not isinstance(data, dict):
        return False, "This record could not be read.", {}
    done = SyncOp.objects.filter(pk=op_id).first()
    if done is not None:
        if done.shop_id != shop.pk:
            return False, "This record could not be read.", {}
        return done.ok, done.error, {"repeat": True}
    try:
        with transaction.atomic():
            if not may_send(member, kind):
                raise OpError("You do not have this menu in this shop. Ask the owner.")
            extra = HANDLERS[kind](member, op_id, data) or {}
            SyncOp.objects.create(pk=op_id, shop=shop, kind=kind, ok=True)
        return True, "", extra
    except (OpError, sales.SaleError, expenses.ExpenseError, credit.CreditError) as error:
        SyncOp.objects.create(pk=op_id, shop=shop, kind=kind, ok=False, error=str(error)[:200])
        return False, str(error), {}


def _sale(member, op_id, data):
    shop = member.shop
    customer = _customer(shop, data.get("customer"))
    lines = data.get("lines") if isinstance(data.get("lines"), list) else []
    sale = sales.record(shop, member, lines, channel=data.get("channel", "retail"), method=data.get("method", "cash"), customer=customer,
                        discount=_int(data.get("discount")), sale_id=op_id, when=_when(data.get("at")))
    _sms_receipt(shop, sale, customer)
    return {"number": sale.number, "total": sale.total}


def _sms_receipt(shop, sale, customer):
    """When the shop turned it on, the customer who gave a number gets a short receipt by SMS once the sale is saved."""
    if not (shop.sms_receipt and customer and customer.phone):
        return
    from django.db import transaction

    from outbox.send import text

    if shop.lang == "en":
        body = f"{shop.name}: receipt {sale.number}, TSh {sale.total:,}. Thank you."
    else:
        body = f"{shop.name}: risiti {sale.number}, TSh {sale.total:,}. Asante."
    transaction.on_commit(lambda: text(customer.phone, body, kind="receipt", shop=shop))


def _quote(member, op_id, data):
    lines = data.get("lines") if isinstance(data.get("lines"), list) else []
    q = sales.quote(member.shop, member, lines, channel=data.get("channel", "retail"), name=_text(data, "name", 80), phone=_text(data, "phone", 20),
                    discount=_int(data.get("discount")), quote_id=op_id, when=_when(data.get("at")))
    return {"number": q.number, "total": q.total}


def _the_quote(member, data):
    q = Quotation.objects.filter(shop=member.shop, pk=_uuid(data.get("quote"))).first()
    if q is None:
        raise OpError("That invoice is not in the shop's books.")
    return q


def _quote_sell(member, op_id, data):
    """The record id becomes the sale id, so sending it twice makes one sale."""
    sale = sales.sell_quote(_the_quote(member, data), member, method=data.get("method", "cash"), customer=_customer(member.shop, data.get("customer")),
                            sale_id=op_id, when=_when(data.get("at")))
    return {"number": sale.number, "total": sale.total, "sale": str(sale.pk)}


def _quote_cancel(member, op_id, data):
    sales.cancel_quote(_the_quote(member, data), member)


def _sale_void(member, op_id, data):
    sale = Sale.objects.filter(shop=member.shop, pk=_uuid(data.get("sale"))).first()
    if sale is None:
        raise OpError("That sale is not in the shop's books.")
    sales.void(sale, member, data.get("reason", ""))


def _expense(member, op_id, data):
    shop = member.shop
    category = Category.objects.filter(shop=shop, pk=_int(data.get("category"))).first()
    expenses.record(shop, member, category, data.get("amount"), data.get("paid_from", "cash"), _text(data, "note", 160), expense_id=op_id,
                    when=_when(data.get("at")))


def _expense_void(member, op_id, data):
    expense = Expense.objects.filter(shop=member.shop, pk=_uuid(data.get("expense"))).first()
    if expense is None:
        raise OpError("That expense is not in the shop's books.")
    expenses.void(expense, member, data.get("reason", ""))


def _delivery(member, op_id, data):
    shop = member.shop
    lines = []
    for line in data.get("lines") or []:
        if not isinstance(line, dict):
            continue
        lines.append((_product(shop, line.get("product")), _int(line.get("packs")), _dec(line.get("units")), _int(line.get("cost_pack"))))
    if not lines:
        raise OpError("Add at least one product.")
    paid_by = data.get("paid_by") if data.get("paid_by") in ("cash", "mpesa", "bank", "owe") else "cash"
    delivery = stock.receive(shop, lines, by=member.user, supplier=_text(data, "supplier", 120), paid_by=paid_by, note=_text(data, "note", 200),
                             when=_when(data.get("at")), delivery_id=op_id)
    return {"label": delivery.label, "total": delivery.total}


def _product_save(member, op_id, data):
    shop = member.shop
    if not (member.is_owner or member.may("prices") or member.may("adjust")):
        raise OpError("Only the owner can add or change products.")
    pid = _uuid(data.get("id")) or op_id
    product = Product.objects.filter(shop=shop, pk=pid).first()
    name = _text(data, "name", 120)
    if not name:
        raise OpError("Type the product name.")
    created = product is None
    if created:
        product = Product(id=pid, shop=shop)
    elif product.retail_price != _int(data.get("retail_price", product.retail_price)) and not member.may("prices"):
        raise OpError("You may not change prices. Ask the owner.")
    product.name = name
    product.category = _text(data, "category", 60)
    product.kind = data.get("kind") if data.get("kind") in dict(PRODUCT_KINDS) else "piece"
    product.unit_name = _text(data, "unit_name", 20) or "piece"
    product.pack_name = _text(data, "pack_name", 20) if product.kind == "pack" else ""
    size = _dec(data.get("pack_size"), "1")
    product.pack_size = size if product.kind == "pack" and size > 0 else Decimal(1)
    for field in ("buy_price", "retail_price", "wholesale_price"):
        setattr(product, field, max(0, _int(data.get(field), getattr(product, field))))
    product.sells_retail = bool(data.get("sells_retail", True))
    product.sells_wholesale = bool(data.get("sells_wholesale", True))
    product.barcode = _text(data, "barcode", 40)
    product.alert_level = max(Decimal(0), _dec(data.get("alert_level")))
    if "active" in data:
        product.active = bool(data.get("active"))
    product.save()
    if created:
        sealed, loose = _int(data.get("sealed")), _dec(data.get("loose"))
        if sealed or loose:
            cost = product.buy_price
            lines = [(product, sealed, loose, cost)]
            stock.receive(shop, lines, by=member.user, supplier="Opening stock", note="Stock at the start")
    return {"product": str(product.pk)}


def _adjust(member, op_id, data):
    if not member.may("adjust"):
        raise OpError("You may not adjust stock. Ask the owner.")
    reason = _text(data, "reason", 200)
    if len(reason) < 3:
        raise OpError("Write the reason for the change.")
    stock.adjust(_product(member.shop, data.get("product")), _int(data.get("packs")), _dec(data.get("units")), reason, by=member.user)


def _count(member, op_id, data):
    if not member.may("adjust"):
        raise OpError("You may not adjust stock. Ask the owner.")
    stock.count(member.shop, _product(member.shop, data.get("product")), _int(data.get("sealed")), _dec(data.get("loose")), by=member.user)


def _customer_save(member, op_id, data):
    shop = member.shop
    cid = _uuid(data.get("id")) or op_id
    customer = Customer.objects.filter(shop=shop, pk=cid).first()
    name = _text(data, "name", 120)
    if not name:
        raise OpError("Type the customer's name.")
    if customer is None:
        if not member.may("credit"):
            raise OpError("You may not sell on credit. Ask the owner.")
        customer = Customer(id=cid, shop=shop)
        customer.opening_balance = max(0, _int(data.get("opening_balance")))
    limit = max(0, _int(data.get("limit"), customer.limit))
    if customer.pk and limit != customer.limit and not member.is_owner and Customer.objects.filter(pk=customer.pk).exists():
        raise OpError("Only the owner can change a credit limit.")
    from shops.phones import normalise

    customer.name = name
    customer.phone = normalise(_text(data, "phone", 20)) or ""
    customer.area = _text(data, "area", 120)
    customer.kind = data.get("kind") if data.get("kind") in dict(CUSTOMER_KINDS) else "kiosk"
    customer.price_list = "wholesale" if data.get("price_list") == "wholesale" else "retail"
    customer.limit = limit
    customer.days = min(max(_int(data.get("days"), 14), 1), 365)
    customer.reminders = bool(data.get("reminders", True))
    if "active" in data and member.is_owner:
        customer.active = bool(data.get("active"))
    customer.save()
    return {"customer": str(customer.pk)}


def _credit_payment(member, op_id, data):
    customer = _customer(member.shop, data.get("customer"))
    if customer is None:
        raise OpError("That customer is not in the shop's list.")
    credit.pay(customer, member, data.get("amount"), data.get("method", "cash"), payment_id=op_id, when=_when(data.get("at")))


def _credit_payment_void(member, op_id, data):
    from credit.models import Payment

    payment = Payment.objects.filter(shop=member.shop, pk=_uuid(data.get("payment"))).first()
    if payment is None:
        raise OpError("That payment is not in the shop's books.")
    credit.void_payment(payment, member, data.get("reason", ""))


def _day_close(member, op_id, data):
    day = parse_date(str(data.get("day", ""))) or timezone.localdate()
    notes = data.get("notes") if isinstance(data.get("notes"), dict) else {}
    statement = data.get("mpesa_statement")
    record = cashbook.close(member.shop, member, day, notes, _int(data.get("coins")), _int(statement) if statement not in (None, "") else None,
                            _text(data, "note", 200))
    return {"difference": record.difference, "expected": record.expected, "counted": record.counted}


def _saved_expense(member, op_id, data):
    shop = member.shop
    sid = _uuid(data.get("id")) or op_id
    if data.get("delete"):
        SavedExpense.objects.filter(shop=shop, pk=sid).delete()
        return {}
    category = Category.objects.filter(shop=shop, pk=_int(data.get("category"))).first()
    name = _text(data, "name", 60)
    amount = _int(data.get("amount"))
    if category is None or not name or amount <= 0:
        raise OpError("Type the name, category and amount.")
    SavedExpense.objects.update_or_create(pk=sid, shop=shop, defaults={"name": name, "category": category, "amount": amount,
                                                                     "paid_from": data.get("paid_from") if data.get("paid_from") in ("cash", "mpesa", "bank") else "cash"})


def _category(member, op_id, data):
    if not member.is_owner:
        raise OpError("Only the owner can change expense categories.")
    name = _text(data, "name", 60)
    if not name:
        raise OpError("Type the category name.")
    Category.objects.get_or_create(shop=member.shop, name=name, defaults={"order": Category.objects.filter(shop=member.shop).count()})


HANDLERS = {
    "sale": _sale, "sale_void": _sale_void, "quote": _quote, "quote_sell": _quote_sell, "quote_cancel": _quote_cancel, "expense": _expense, "expense_void": _expense_void, "delivery": _delivery, "product": _product_save,
    "adjust": _adjust, "count": _count, "customer": _customer_save, "credit_payment": _credit_payment, "credit_payment_void": _credit_payment_void,
    "day_close": _day_close, "saved_expense": _saved_expense, "category": _category,
}


def void_move(member, move_id, reason):
    if not member.is_owner:
        raise OpError("Only the owner can void.")
    move = StockMove.objects.filter(shop=member.shop, pk=_uuid(move_id)).first()
    if move is None or stock.void_move(move, reason, by=member.user) is None:
        raise OpError("This change cannot be voided.")
