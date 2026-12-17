"""Plain dictionaries for the app. Money is whole shillings; quantities are strings so nothing is lost."""
from django.utils import timezone


def when(value):
    return timezone.localtime(value).isoformat() if value else None


def product(p):
    return {
        "id": str(p.pk), "name": p.name, "category": p.category, "kind": p.kind, "unit_name": p.unit_name, "pack_name": p.pack_name,
        "pack_size": str(p.pack_size), "buy_price": p.buy_price, "retail_price": p.retail_price, "wholesale_price": p.wholesale_price,
        "sells_retail": p.sells_retail, "sells_wholesale": p.sells_wholesale, "barcode": p.barcode, "alert_level": str(p.alert_level),
        "sealed": p.sealed, "loose": str(p.loose), "avg_cost": str(round(p.avg_cost, 2)), "sold_count": p.sold_count, "active": p.active,
        "stock_label": p.stock_label, "low": p.low, "photo": bool(p.photo), "updated_at": when(p.updated_at),
    }


def customer(c, info=None):
    data = {
        "id": str(c.pk), "name": c.name, "phone": c.phone, "area": c.area, "kind": c.kind, "price_list": c.price_list, "limit": c.limit,
        "days": c.days, "reminders": c.reminders, "opening_balance": c.opening_balance, "active": c.active, "updated_at": when(c.updated_at),
    }
    if info is not None:
        # "days" is the customer's pay back days; how long the debt has run is "owed_days".
        data.update({"owed": info.get("owed", 0), "owed_days": info.get("days", 0), "overdue": info.get("overdue", False),
                     "over_limit": info.get("over_limit", False)})
    return data


def category(c):
    return {"id": c.pk, "name": c.name, "order": c.order}


def saved(s):
    return {"id": str(s.pk), "name": s.name, "category": s.category_id, "amount": s.amount, "paid_from": s.paid_from}


def member(m):
    u = m.user
    return {"id": m.pk, "user": str(u.public_id), "name": u.name, "phone": u.phone or "", "email": u.email or "", "role": m.role,
            "rights": m.rights or [], "active": m.active}


def plan(p, price=None):
    """The owner's plan with its tier. The price is always the tier's, whatever older callers pass."""
    from billing.services import price_of, tier, tiers

    t = tier(p.tier)
    return {"status": p.status, "trial": p.trial, "ends_on": p.ends_on.isoformat(), "days_left": p.days_left, "read_only": p.read_only,
            "price": price_of(p), "tier": t["key"], "tier_name": t["name"], "tier_shops": t["shops"], "tiers": tiers()}


def shop(s, m=None):
    data = {
        "id": str(s.pk), "number": s.number, "name": s.name, "phone": s.phone, "email": s.email, "area": s.area, "sells": s.sells, "tin": s.tin,
        "opening_cash": s.opening_cash, "low_alerts": s.low_alerts, "day_end_reminder": s.day_end_reminder, "receipt_paper": s.receipt_paper,
        "receipt_footer": s.receipt_footer, "print_after_sale": s.print_after_sale, "receipt_name": s.receipt_name, "sms_receipt": s.sms_receipt,
        "lang": s.lang, "setup_done": s.setup_done,
    }
    if m is not None:
        data.update({"role": m.role, "rights": m.allowed, "owner": m.is_owner})
    return data


def sale(s):
    return {
        "id": str(s.pk), "number": s.number, "channel": s.channel, "method": s.method, "customer": str(s.customer_id) if s.customer_id else None,
        "subtotal": s.subtotal, "discount": s.discount, "total": s.total, "cost": s.cost, "by": str(s.by) if s.by_id else "",
        "at": when(s.created_at), "voided": bool(s.voided_at), "void_reason": s.void_reason,
        "lines": [{"product": str(l.product_id), "name": l.name, "mode": l.mode, "qty": str(l.qty), "price": l.price, "amount": l.amount} for l in s.lines.all()],
    }


def quotation(q):
    return {
        "id": str(q.pk), "number": q.number, "channel": q.channel, "name": q.customer_name, "phone": q.customer_phone, "subtotal": q.subtotal,
        "discount": q.discount, "total": q.total, "state": q.state, "sale": str(q.sale_id) if q.sale_id else None, "by": str(q.by) if q.by_id else "",
        "at": when(q.created_at),
        "lines": [{"product": str(l.product_id), "name": l.name, "mode": l.mode, "qty": str(l.qty), "price": l.price, "amount": l.amount} for l in q.lines.all()],
    }


def expense(e):
    return {"id": str(e.pk), "category": e.category_id, "category_name": e.category.name, "amount": e.amount, "paid_from": e.paid_from, "note": e.note,
            "has_receipt": bool(e.receipt), "by": str(e.by) if e.by_id else "", "at": when(e.created_at), "voided": bool(e.voided_at)}


def payment(p):
    return {"id": str(p.pk), "customer": str(p.customer_id), "amount": p.amount, "method": p.method, "at": when(p.created_at), "voided": bool(p.voided_at)}


def delivery(d):
    return {"id": str(d.pk), "label": d.label, "supplier": d.supplier, "paid_by": d.paid_by, "total": d.total, "at": when(d.created_at),
            "lines": [{"product": str(l.product_id), "packs": l.packs, "units": str(l.units), "cost_pack": l.cost_pack, "amount": l.amount} for l in d.lines.all()]}
