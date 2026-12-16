from django.db import transaction

from .models import ROLE_DEFAULTS, Member, Shop


def memberships(user):
    return Member.objects.filter(user=user, active=True, shop__state="active").select_related("shop")


def member_of(user, shop_id):
    return Member.objects.filter(user=user, shop_id=shop_id, active=True).select_related("shop").first()


@transaction.atomic
def open_shop(user, name, area, sells, phone="", email=""):
    """Creates a shop with its owner and the default expense list. The owner's plan covers it."""
    from billing.services import start_trial
    from expenses.services import seed_categories

    shop = Shop.objects.create(name=name, owner=user, area=area, sells=sells, phone=phone or "", email=email or "")
    Member.objects.create(shop=shop, user=user, role="owner", rights=ROLE_DEFAULTS["owner"])
    start_trial(user)
    seed_categories(shop)
    return shop
