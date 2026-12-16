from rest_framework import exceptions
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, BasePermission

from .tokens import read_access


class BearerAuthentication(BaseAuthentication):
    """
    Bearer tokens only. No cookies and no session, so the app never needs a
    CSRF token and a stolen browser cookie never opens the API.
    """

    keyword = "Bearer"

    def authenticate(self, request):
        header = request.headers.get("Authorization", "")
        if not header.startswith(self.keyword + " "):
            return None
        session = read_access(header[len(self.keyword) + 1:].strip())
        if session is None:
            raise exceptions.AuthenticationFailed("Please sign in again.")
        request.app_session = session
        return session.user, session

    def authenticate_header(self, request):
        return self.keyword


class IsSignedIn(BasePermission):
    message = "Please sign in again."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_active)


# What a shop whose plan ran out may still do from the apps: read, pay and sign out.
READ_ONLY_ALLOWED = {"api:plan_pay", "api:signout", "api:support_new", "api:support_reply", "api:download_ticket"}
READ_ONLY_NOTE = "Your plan has ended, so the shop is read only. Pay for the plan to keep recording sales."


# The menu each shop call belongs to. A staff member without the menu is refused, whatever the app sends.
VIEW_RIGHTS = {
    "api:expense_receipt": "expenses", "api:move_void": "stock", "api:stock_card": "stock", "api:statement": "customers", "api:remind": "customers",
    "api:close_figures": "close", "api:report_summary": "profit", "api:report_estimates": "estimates",
}
NO_RIGHT = "You do not have this menu in this shop. Ask the owner."


class IsShopMember(BasePermission):
    """
    The shop comes from the X-Shop header and must be one the account works in.
    The member is put on the request for the views.
    """

    message = "You do not work in this shop."

    def has_permission(self, request, view):
        from billing.services import plan_of
        from shops.services import member_of

        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        shop_id = request.headers.get("X-Shop", "")
        try:
            member = member_of(user, shop_id) if shop_id else None
        except Exception:  # noqa: BLE001 - a malformed id is simply not a shop
            member = None
        if member is None or member.shop.state != "active":
            return False
        request.member, request.shop = member, member.shop
        match = getattr(request, "resolver_match", None)
        right = VIEW_RIGHTS.get(match.view_name) if match else None
        if right and not member.may(right):
            raise PermissionDenied(NO_RIGHT)
        if request.method not in SAFE_METHODS and plan_of(member.shop).read_only:
            match = getattr(request, "resolver_match", None)
            if not (match and match.view_name in READ_ONLY_ALLOWED):
                raise PermissionDenied(READ_ONLY_NOTE)
        return True


class IsOwner(IsShopMember):
    message = "Only the shop owner can do this."

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if not request.member.is_owner:
            raise PermissionDenied(self.message)
        return True
