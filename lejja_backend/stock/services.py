"""Every change to stock goes through here, so the balance and the stock card always agree."""
import math
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from .models import Delivery, DeliveryLine, Product, StockMove

ZERO = Decimal("0")


def D(value):
    try:
        return Decimal(str(value))
    except Exception:
        return ZERO


def _locked(product):
    return Product.objects.select_for_update().get(pk=product.pk)


def _move(product, kind, packs=0, units=ZERO, by=None, reason="", ref="", cost=0, channel="", when=None):
    return StockMove.objects.create(
        shop_id=product.shop_id, product=product, kind=kind, packs=packs, units=units, sealed_after=product.sealed,
        loose_after=product.loose, cost=int(cost), channel=channel, reason=reason[:200], ref=ref[:40], by=by,
        created_at=when or timezone.now(),
    )


def _save(product):
    product.save(update_fields=["sealed", "loose", "avg_cost", "sold_count", "updated_at"])


@transaction.atomic
def take_units(product, qty, by=None, ref="", when=None):
    """Retail: takes units from loose stock, opening packs first when loose runs short."""
    p = _locked(product)
    qty = D(qty)
    if not p.packed:
        p.loose -= qty
        cost = qty * p.avg_cost
        _save(p)
        _move(p, "sale", units=-qty, by=by, ref=ref, cost=cost, channel="retail", when=when)
        return p, cost
    size = p.pack_size or Decimal(1)
    if p.loose < qty and p.sealed > 0:
        need = math.ceil((qty - p.loose) / size)
        opened = min(need, p.sealed)
        p.sealed -= opened
        p.loose += size * opened
        _save(p)
        _move(p, "open", packs=-opened, units=size * opened, by=by, ref=ref, reason="Opened for retail", when=when)
    p.loose -= qty
    cost = qty * p.avg_cost
    _save(p)
    _move(p, "sale", units=-qty, by=by, ref=ref, cost=cost, channel="retail", when=when)
    return p, cost


@transaction.atomic
def take_packs(product, packs, by=None, ref="", when=None):
    """Wholesale: takes whole sealed packs. Products counted one by one take pieces."""
    p = _locked(product)
    if not p.packed:
        return take_units(p, packs, by=by, ref=ref, when=when)
    packs = int(packs)
    size = p.pack_size or Decimal(1)
    from_sealed = min(packs, max(p.sealed, 0))
    short = packs - from_sealed
    # Short of sealed packs: loose units make up whole packs where they can. What is still missing shows as negative stock.
    from_loose = min(short, int(max(p.loose, 0) // size))
    rest = short - from_loose
    p.sealed -= from_sealed + rest
    p.loose -= Decimal(from_loose) * size
    cost = Decimal(packs) * size * p.avg_cost
    _save(p)
    _move(p, "sale", packs=-(from_sealed + rest), units=-(Decimal(from_loose) * size), by=by, ref=ref, cost=cost, channel="wholesale", when=when)
    return p, cost


@transaction.atomic
def give_back(product, packs=0, units=ZERO, by=None, ref="", reason=""):
    """A voided sale puts its stock back: packs stay sealed, units go to loose."""
    p = _locked(product)
    if p.packed:
        p.sealed += int(packs)
        p.loose += D(units)
    else:
        p.loose += D(units) + Decimal(int(packs))
    _save(p)
    return _move(p, "return", packs=int(packs) if p.packed else 0, units=D(units) if p.packed else D(units) + int(packs), by=by, ref=ref, reason=reason)


@transaction.atomic
def receive(shop, lines, by=None, supplier="", paid_by="cash", note="", when=None, delivery_id=None):
    """
    Stock in. Each line is (product, packs, units, cost_pack). The average cost
    of a unit is updated with what this delivery cost.
    """
    if delivery_id and Delivery.objects.filter(pk=delivery_id).exists():
        return Delivery.objects.get(pk=delivery_id)
    when = when or timezone.now()
    number = shop.next_number("delivery_counter")
    delivery = Delivery(shop=shop, number=number, supplier=supplier[:120], paid_by=paid_by, note=note[:200], by=by, created_at=when)
    if delivery_id:
        delivery.id = delivery_id
    delivery.save()
    total = 0
    for product, packs, units, cost_pack in lines:
        p = _locked(product)
        packs, units, cost_pack = int(packs or 0), D(units or 0), int(cost_pack or p.buy_price or 0)
        size = p.pack_size if p.packed else Decimal(1)
        added_units = Decimal(packs) * size + units
        if added_units <= 0:
            continue
        amount = int(Decimal(cost_pack) * (Decimal(packs) + (units / size if size else ZERO)))
        old_units = max(p.units_total, ZERO)
        unit_cost = Decimal(cost_pack) / size if size else ZERO
        p.avg_cost = ((old_units * p.avg_cost) + (added_units * unit_cost)) / (old_units + added_units)
        if p.packed:
            p.sealed += packs
            p.loose += units
        else:
            p.loose += added_units
        if cost_pack and cost_pack != p.buy_price:
            p.buy_price = cost_pack
            p.save(update_fields=["buy_price"])
        _save(p)
        _move(p, "in", packs=packs if p.packed else 0, units=units if p.packed else added_units, by=by, ref=delivery.label, cost=amount, when=when)
        DeliveryLine.objects.create(delivery=delivery, product=p, packs=packs, units=units, cost_pack=cost_pack, amount=amount)
        total += amount
    delivery.total = total
    delivery.save(update_fields=["total"])
    return delivery


@transaction.atomic
def adjust(product, packs=0, units=ZERO, reason="", by=None, when=None):
    """A change with a reason, such as a broken bottle. Needs the adjust right."""
    p = _locked(product)
    packs, units = int(packs or 0), D(units or 0)
    if p.packed:
        p.sealed += packs
        p.loose += units
    else:
        p.loose += units + packs
        units, packs = units + packs, 0
    _save(p)
    cost = (Decimal(packs) * (p.pack_size if p.packed else 1) + units) * p.avg_cost
    return _move(p, "adjust", packs=packs, units=units, by=by, reason=reason, cost=cost, when=when)


@transaction.atomic
def count(shop, product, sealed, loose, by=None, when=None):
    """Sets stock to what was counted on the shelf and records the difference."""
    p = _locked(product)
    sealed, loose = int(sealed or 0), D(loose or 0)
    if not p.packed:
        sealed = 0
    packs, units = sealed - p.sealed, loose - p.loose
    p.sealed, p.loose = sealed, loose
    _save(p)
    number = shop.next_number("count_counter")
    reason = "Count matched" if not packs and not units else "Count difference"
    return _move(p, "count", packs=packs, units=units, by=by, ref=f"Count {number:04d}", reason=reason, when=when)


@transaction.atomic
def void_move(move, reason, by=None):
    """The owner voids an adjustment. A reverse move is added; nothing is deleted."""
    if move.voided or move.kind not in ("adjust", "count"):
        return None
    p = _locked(move.product)
    p.sealed -= move.packs
    p.loose -= move.units
    _save(p)
    move.voided = True
    move.save(update_fields=["voided"])
    return _move(p, "void", packs=-move.packs, units=-move.units, by=by, ref=move.ref, reason=reason)


FILTERS = {"sales": ("sale", "return", "open"), "in": ("in",), "adjust": ("adjust", "count", "void")}


def card_figures(product, days=30):
    """The numbers at the top of a stock card: what is on the shelf, what it is worth, how fast it sells and how long it lasts."""
    from datetime import timedelta

    from django.db.models import Sum

    from sales.models import SaleLine

    size = product.pack_size if product.packed and product.pack_size else Decimal(1)
    units = product.units_total
    since = timezone.now() - timedelta(days=days)
    sold_units = Decimal(0)
    for row in (SaleLine.objects.filter(product=product, sale__voided_at__isnull=True, sale__created_at__gte=since)
                .values("mode").annotate(q=Sum("qty"))):
        sold_units += (row["q"] or 0) * (size if row["mode"] == "pack" else 1)
    per_day = sold_units / days
    days_left = int(units / per_day) if per_day > 0 and units > 0 else None
    open_left = product.loose if product.packed else None
    return {
        "units": units, "unit_name": product.unit_name, "sealed": product.sealed, "loose": product.loose,
        "open_left": open_left, "open_pct": int(min(100, product.loose * 100 / size)) if product.packed and size else 0,
        "value_cost": int(units * (product.avg_cost or 0)), "value_sale": int(units * product.retail_price),
        "sold_units": sold_units, "sold_packs": (sold_units / size) if product.packed else None, "days_left": days_left,
        "alert": product.alert_level, "low": product.low,
    }
