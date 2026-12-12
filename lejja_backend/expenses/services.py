from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from audit.utils import log

from .models import DEFAULT_CATEGORIES, Category, Expense


class ExpenseError(Exception):
    pass


def seed_categories(shop):
    for i, name in enumerate(DEFAULT_CATEGORIES):
        Category.objects.get_or_create(shop=shop, name=name, defaults={"order": i})


@transaction.atomic
def record(shop, member, category, amount, paid_from="cash", note="", receipt=None, expense_id=None, when=None):
    if expense_id:
        found = Expense.objects.filter(pk=expense_id, shop=shop).first()
        if found:
            return found
    try:
        amount = int(amount)
    except (TypeError, ValueError):
        amount = 0
    if amount <= 0:
        raise ExpenseError("Type the amount.")
    if category is None or category.shop_id != shop.pk:
        raise ExpenseError("Pick a category.")
    when = when or timezone.now()
    if when > timezone.now() + timedelta(minutes=10):
        when = timezone.now()
    expense = Expense(shop=shop, category=category, amount=amount, paid_from=paid_from if paid_from in ("cash", "mpesa", "bank") else "cash",
                      note=(note or "")[:160], by=member.user, created_at=when)
    if expense_id:
        expense.id = expense_id
    if receipt is not None:
        expense.receipt = receipt
    expense.save()
    return expense


@transaction.atomic
def void(expense, member, reason):
    if not member.is_owner:
        raise ExpenseError("Only the owner can void an expense.")
    reason = (reason or "").strip()
    if len(reason) < 3:
        raise ExpenseError("Write the reason for voiding.")
    if expense.voided_at:
        return expense
    expense.voided_at, expense.void_reason, expense.voided_by = timezone.now(), reason[:200], member.user
    expense.save(update_fields=["voided_at", "void_reason", "voided_by"])
    log(None, "voided", f"Expense {expense.category.name}", f"TSh {expense.amount:,}", actor=member.user, shop=expense.shop, reason=reason, platform=False)
    return expense
