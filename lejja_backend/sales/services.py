from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from audit.utils import log
from stock import services as stock
from stock.models import Product

from .models import Quotation, QuotationLine, Sale, SaleLine


class SaleError(Exception):
    pass


@transaction.atomic
def record(shop, member, lines, channel="retail", method="cash", customer=None, discount=0, sale_id=None, when=None):
    """
    Saves a sale and takes its stock. lines: [{"product": id, "mode": "unit"|"pack", "qty": n, "price": p}].
    A sale already received with the same id is returned as it is.
    """
    if sale_id:
        found = Sale.objects.filter(pk=sale_id, shop=shop).first()
        if found:
            return found
    if not lines:
        raise SaleError("Add at least one product.")
    if method == "credit":
        if customer is None:
            raise SaleError("Pick the customer for a sale on credit.")
        if not member.may("credit"):
            raise SaleError("You may not sell on credit. Ask the owner.")
    when = when or timezone.now()
    if when > timezone.now() + timedelta(minutes=10):
        when = timezone.now()
    number = shop.next_number("sale_counter")
    sale = Sale(shop=shop, number=number, channel=channel if channel in ("retail", "wholesale") else "retail", method=method,
                customer=customer, by=member.user, created_at=when)
    if sale_id:
        sale.id = sale_id
    sale.save()
    subtotal, cost = 0, Decimal(0)
    ids = {str(line.get("product")) for line in lines}
    products = {str(p.pk): p for p in Product.objects.filter(shop=shop, pk__in=ids)}
    for line in lines:
        product = products.get(str(line.get("product")))
        if product is None:
            raise SaleError("A product in this sale is not in the shop's list.")
        mode = "pack" if line.get("mode") == "pack" else "unit"
        qty = stock.D(line.get("qty", 0))
        if qty <= 0:
            continue
        price = int(line.get("price") if line.get("price") not in (None, "") else (product.wholesale_price if mode == "pack" else product.retail_price))
        if price != (product.wholesale_price if mode == "pack" else product.retail_price) and not member.may("prices"):
            price = product.wholesale_price if mode == "pack" else product.retail_price
        amount = int((qty * price).to_integral_value())
        if mode == "pack":
            _, line_cost = stock.take_packs(product, int(qty), by=member.user, ref=f"Sale {number}", when=when)
        else:
            _, line_cost = stock.take_units(product, qty, by=member.user, ref=f"Sale {number}", when=when)
        SaleLine.objects.create(sale=sale, product=product, name=product.name, mode=mode, qty=qty, price=price, amount=amount, cost=int(line_cost))
        Product.objects.filter(pk=product.pk).update(sold_count=F("sold_count") + 1)
        subtotal += amount
        cost += line_cost
    discount = max(0, min(int(discount or 0), subtotal))
    sale.subtotal, sale.discount, sale.total, sale.cost = subtotal, discount, subtotal - discount, int(cost)
    if customer is not None and method == "credit":
        from credit.services import balance

        if balance(customer) + sale.total > customer.limit and customer.limit and not member.is_owner:
            raise SaleError("This sale goes over the customer's credit limit. The owner can allow more.")
    sale.save(update_fields=["subtotal", "discount", "total", "cost"])
    return sale


@transaction.atomic
def void(sale, member, reason):
    """Only the owner voids, with a reason. The stock goes back and the sale stays in the books as voided."""
    if not member.is_owner:
        raise SaleError("Only the owner can void a sale.")
    if sale.voided_at:
        return sale
    reason = (reason or "").strip()
    if len(reason) < 3:
        raise SaleError("Write the reason for voiding.")
    for line in sale.lines.select_related("product"):
        if line.mode == "pack" and line.product.packed:
            stock.give_back(line.product, packs=int(line.qty), by=member.user, ref=f"Sale {sale.number}", reason=reason)
        else:
            stock.give_back(line.product, units=line.qty, by=member.user, ref=f"Sale {sale.number}", reason=reason)
    sale.voided_at, sale.void_reason, sale.voided_by = timezone.now(), reason[:200], member.user
    sale.save(update_fields=["voided_at", "void_reason", "voided_by"])
    log(None, "voided", f"Sale {sale.number}", f"TSh {sale.total:,}", actor=member.user, shop=sale.shop, reason=reason, platform=False)
    return sale


def _price(product, mode, given, member):
    """The list price unless the person may change prices."""
    listed = product.wholesale_price if mode == "pack" else product.retail_price
    price = int(given) if given not in (None, "") else listed
    return price if price == listed or member.may("prices") else listed


@transaction.atomic
def quote(shop, member, lines, channel="retail", name="", phone="", discount=0, quote_id=None, when=None):
    """Writes down prices for a customer. Stock and the books stay as they are."""
    if quote_id:
        found = Quotation.objects.filter(pk=quote_id, shop=shop).first()
        if found:
            return found
    if not lines:
        raise SaleError("Add at least one product.")
    when = when or timezone.now()
    if when > timezone.now() + timedelta(minutes=10):
        when = timezone.now()
    q = Quotation(shop=shop, number=shop.next_number("quote_counter"), channel=channel if channel in ("retail", "wholesale") else "retail",
                  customer_name=(name or "").strip()[:80], customer_phone=(phone or "").strip()[:20], by=member.user, created_at=when)
    if quote_id:
        q.id = quote_id
    q.save()
    ids = {str(line.get("product")) for line in lines}
    products = {str(p.pk): p for p in Product.objects.filter(shop=shop, pk__in=ids)}
    subtotal = 0
    for line in lines:
        product = products.get(str(line.get("product")))
        if product is None:
            raise SaleError("A product in this sale is not in the shop's list.")
        mode = "pack" if line.get("mode") == "pack" else "unit"
        qty = stock.D(line.get("qty", 0))
        if qty <= 0:
            continue
        price = _price(product, mode, line.get("price"), member)
        amount = int((qty * price).to_integral_value())
        QuotationLine.objects.create(quotation=q, product=product, name=product.name, mode=mode, qty=qty, price=price, amount=amount)
        subtotal += amount
    if not subtotal:
        raise SaleError("These products have no price yet. Set their prices in Stock first.")
    q.subtotal = subtotal
    q.discount = max(0, min(int(discount or 0), subtotal))
    q.total = subtotal - q.discount
    q.save(update_fields=["subtotal", "discount", "total"])
    log(None, "created", f"Invoice {q.number}", f"TSh {q.total:,}", actor=member.user, shop=shop, platform=False)
    return q


@transaction.atomic
def sell_quote(q, member, method="cash", customer=None, sale_id=None, when=None):
    """The customer paid: the quotation becomes a sale with the same lines and prices, and the stock goes out."""
    q = Quotation.objects.select_for_update().get(pk=q.pk)
    if q.state == "sold" and q.sale_id:
        return q.sale
    if q.state != "open":
        raise SaleError("This invoice was cancelled.")
    lines = [{"product": str(l.product_id), "mode": l.mode, "qty": str(l.qty), "price": l.price} for l in q.lines.all()]
    sale = record(q.shop, member, lines, channel=q.channel, method=method, customer=customer, discount=q.discount, sale_id=sale_id, when=when)
    q.state, q.sale = "sold", sale
    q.save(update_fields=["state", "sale", "changed_at"])
    return sale


def cancel_quote(q, member):
    if q.state == "open":
        q.state = "cancelled"
        q.save(update_fields=["state", "changed_at"])
        log(None, "voided", f"Invoice {q.number}", f"TSh {q.total:,}", actor=member.user, shop=q.shop, platform=False)
    return q
