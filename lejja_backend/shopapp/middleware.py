from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect, render
from django.urls import reverse

from lejja.i18n import tr

PUBLIC = ("signin/", "signup/", "code/")
# What a shop whose plan ran out can still do on the computer.
READ_ONLY_POSTS = ("plan/", "help/", "switch/", "signout/", "ops/", "account/")


class ShopAreaMiddleware:
    """
    Server side wall around the shop app at /app/. Every page needs a signed in
    shop person with an active place in a shop. Platform admins use their own
    area and are sent there.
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
        from billing.services import plan_of
        from shops.services import member_of, memberships

        user = request.user
        if not user.is_authenticated:
            return redirect(f"{reverse('shopapp:signin')}?next={request.path}")
        if user.is_staff or not user.is_active or request.session.get("mark") != user.session_mark:
            logout(request)
            return redirect(reverse("shopapp:signin"))
        member = member_of(user, request.session.get("shop")) if request.session.get("shop") else None
        if member is None or member.shop.state != "active":
            member = memberships(user).first()
            if member is None:
                logout(request)
                return render(request, "shop/no_shop.html", status=403)
            request.session["shop"] = str(member.shop_id)
        request.member, request.shop = member, member.shop
        request.plan = plan_of(member.shop)
        if request.method == "POST" and request.plan.read_only and not rest.startswith(READ_ONLY_POSTS):
            messages.error(request, tr("Your plan has ended, so the shop is read only. Pay for the plan to keep recording sales.", request.lang))
            return redirect("shopapp:plan")
        return None
