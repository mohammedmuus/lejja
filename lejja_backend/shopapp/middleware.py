from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect, render
from django.urls import reverse

from lejja.i18n import tr

PUBLIC = ("signin/", "signup/", "code/", "password/")
# What a shop whose plan ran out can still do on the computer.
READ_ONLY_POSTS = ("plan/", "help/", "switch/", "signout/", "ops/", "account/", "owner/")
# Pages that do not belong to one shop: the owner's dashboard and choosing a shop.
NO_SHOP = ("owner/", "choose/", "switch/", "signout/", "account/delete/")
# Each menu's pages. A staff member without the menu is refused here, whatever the address typed.
PAGE_RIGHTS = (
    ("sell/", "sell"), ("receipt/", ("sell", "invoices")), ("invoices/", "invoices"), ("expenses/", "expenses"), ("stock/", "stock"),
    ("products/", "stock"), ("customers/", "customers"), ("close/", "close"), ("reports/", "profit"), ("estimates/", "estimates"),
    ("staff/", "owner"),
)


def right_for(rest):
    for prefix, right in PAGE_RIGHTS:
        if rest.startswith(prefix):
            return right
    return None


def allowed(member, right):
    if right is None:
        return True
    if right == "owner":
        return member.is_owner
    if isinstance(right, tuple):
        return any(member.may(r) for r in right)
    return member.may(right)


class ShopAreaMiddleware:
    """
    Server side wall around the shop app at /app/. Every page needs a signed in
    shop person. Shop pages need a shop the person works in, chosen by them, and
    the menu the page belongs to. Platform admins use their own area and are
    sent there.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/app/"):
            rest = request.path[len("/app/"):]
            if not rest.startswith(PUBLIC):
                response = self.check(request, rest)
                if response is not None:
                    return response
        return self.get_response(request)

    def check(self, request, rest):
        from billing.services import plan_for, plan_of
        from shops.services import member_of, memberships
        from shops.team import owned

        user = request.user
        if not user.is_authenticated:
            return redirect(f"{reverse('shopapp:signin')}?next={request.path}")
        if user.is_staff or not user.is_active or request.session.get("mark") != user.session_mark:
            logout(request)
            return redirect(reverse("shopapp:signin") + "?tab=signin")
        request.owned_shops = list(owned(user).filter(state="active"))
        if rest.startswith("owner/"):
            if not request.owned_shops:
                return render(request, "shop/denied.html", status=403)
            request.member, request.shop = None, None
            request.plan = plan_for(user)
            if request.method == "POST" and request.plan.read_only and not rest.startswith(("owner/plan/", "owner/report")):
                messages.error(request, tr("Your plan has ended, so the shop is read only. Pay for the plan to keep recording sales.", request.lang))
                return redirect("shopapp:owner_plan")
            return None
        if rest.startswith(NO_SHOP):
            request.member, request.shop, request.plan = None, None, None
            return None
        member = member_of(user, request.session.get("shop")) if request.session.get("shop") else None
        if member is None or member.shop.state != "active":
            request.session.pop("shop", None)
            places = list(memberships(user))
            if not places:
                logout(request)
                return render(request, "shop/no_shop.html", status=403)
            if len(places) > 1:
                return redirect("shopapp:owner" if request.owned_shops else "shopapp:choose")
            if request.owned_shops and rest == "":
                return redirect("shopapp:owner")
            member = places[0]
            request.session["shop"] = str(member.shop_id)
        request.member, request.shop = member, member.shop
        request.plan = plan_of(member.shop)
        if not allowed(member, right_for(rest)):
            return render(request, "shop/denied.html", status=403)
        if request.method == "POST" and request.plan.read_only and not rest.startswith(READ_ONLY_POSTS):
            messages.error(request, tr("Your plan has ended, so the shop is read only. Pay for the plan to keep recording sales.", request.lang))
            return redirect("shopapp:plan")
        return None
