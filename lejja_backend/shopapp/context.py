from django.urls import reverse

from lejja.i18n import tr

SIDE = [
    ("Selling", [("sell", "Sell", "shopapp:sell", "sell"), ("stock", "Stock", "shopapp:stock", "stock")]),
    ("Money", [("expense", "Expenses", "shopapp:expenses", "expenses"), ("credit", "Customers and credit", "shopapp:customers", "customers")]),
    ("Reports", [("reports", "Reports", "shopapp:reports", "profit"), ("quote", "Receipts and invoices", "shopapp:papers", "papers"),
                 ("trend", "Estimates", "shopapp:estimates", "estimates"),
                 ("close", "Close the day", "shopapp:close", "close")]),
    ("Configuration", [("settings", "Settings", "shopapp:settings", None)]),
]
# The owner's own pages, across all their shops.
OWNER_SIDE = [
    ("All shops", [("home", "Dashboard", "shopapp:owner", None), ("people", "Staff", "shopapp:owner_staff", None),
                   ("plus", "Add a shop", "shopapp:owner_shop_new", None)]),
    ("Configuration", [("plan", "Plan", "shopapp:owner_plan", None)]),
]
OWNER_AREAS = {"home": ("/app/owner/$",), "people": ("/app/owner/staff",), "plus": ("/app/owner/shops/new",), "plan": ("/app/owner/plan",)}
AREAS = {"sell": ("/app/sell", "/app/receipt"), "expense": ("/app/expenses",), "stock": ("/app/stock", "/app/products"),
         "credit": ("/app/customers",), "reports": ("/app/reports",), "quote": ("/app/invoices", "/app/receipt/all"), "trend": ("/app/estimates",), "close": ("/app/close",),
         "settings": ("/app/settings", "/app/plan", "/app/help", "/app/staff", "/app/welcome")}


def _on(request, key):
    return request.path.startswith(AREAS[key])


def _owner_nav(request):
    side, n = [], 0
    for group, items in OWNER_SIDE:
        shown = []
        for i, label, name, _ in items:
            prefix = OWNER_AREAS[i][0]
            on = request.path == prefix[:-1] if prefix.endswith("$") else request.path.startswith(prefix)
            shown.append({"icon": i, "label": tr(label, request.lang), "url": reverse(name), "on": on, "n": n})
            n += 1
        side.append({"label": tr(group, request.lang), "items": shown})
    return side


def shop(request):
    member = getattr(request, "member", None)
    if member is None:
        if request.path.startswith("/app/owner/"):
            return {"owner_nav": _owner_nav(request), "shop_plan": getattr(request, "plan", None)}
        return {}
    lang = request.lang
    from siteconfig.models import EstimateSettings

    estimates_on = EstimateSettings.load().enabled and member.may("estimates")

    def allowed(right):
        if right == "estimates":
            return estimates_on
        if right == "papers":
            return member.may("sell") or member.may("invoices")
        return right is None or member.may(right)

    side, n = [], 0
    for group, items in SIDE:
        shown = []
        for i, label, name, right in items:
            if allowed(right):
                # n staggers the items as the phone sidebar slides in.
                shown.append({"icon": i, "label": tr(label, lang), "url": reverse(name), "on": _on(request, i), "n": n})
                n += 1
        if shown:
            side.append({"label": tr(group, lang), "items": shown})
    from shops.services import memberships

    many = request.user.owned_shops.filter(state="active").exists() or memberships(request.user).count() > 1
    return {"shop": request.shop, "member": member, "shop_plan": getattr(request, "plan", None), "shop_nav": side, "many_shops": many}
