"""
Deleting an account. The person confirms, every sign in ends and the shops they own close at once.
Signing in again within GRACE_DAYS keeps everything. After that, `python manage.py sweep` erases the
account, the shops it owns and everything recorded in them. Plan payments stay for the tax records,
with the phone number removed.
"""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

GRACE_DAYS = 30


def request_delete(user):
    from api.tokens import end_all
    from shops.models import Shop

    with transaction.atomic():
        user.delete_after = timezone.now() + timedelta(days=GRACE_DAYS)
        user.save(update_fields=["delete_after"])
        Shop.objects.filter(owner=user, state="active").update(state="closing")
    end_all(user, "account deleted")
    return user.delete_after


def keep(user):
    """Called when the person signs in during the grace period."""
    from shops.models import Shop

    if user.delete_after is None:
        return False
    with transaction.atomic():
        user.delete_after = None
        user.save(update_fields=["delete_after"])
        Shop.objects.filter(owner=user, state="closing").update(state="active")
    return True


def erase_due(now=None):
    from accounts.models import User
    from audit.models import AuditLog
    from billing.models import PlanPayment
    from outbox.models import MessageLog

    now = now or timezone.now()
    erased = 0
    for user in User.objects.filter(delete_after__lt=now, is_staff=False):
        with transaction.atomic():
            for shop in user.owned_shops.all():
                PlanPayment.objects.filter(shop=shop).update(phone="")
                MessageLog.objects.filter(shop=shop).delete()
                AuditLog.objects.filter(shop=shop).delete()
                shop.delete()
            AuditLog.objects.filter(actor=user).update(actor_label="Deleted account")
            user.delete()
        erased += 1
    return erased
