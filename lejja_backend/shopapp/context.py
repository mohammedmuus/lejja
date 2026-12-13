from django.urls import reverse

from lejja.i18n import tr

SIDE = [
    ("Selling", [("sell", "Sell", "shopapp:sell", None), ("stock", "Stock", "shopapp:stock", None)]),
    ("Money", [("expense", "Expenses", "shopapp:expenses", None), ("credit", "Customers and credit", "shopapp:customers", None)]),
    ("Reports", [("reports", "Reports", "shopapp:reports", "profit"), ("quote", "Invoices", "shopapp:quotations", None),
                 ("trend", "Estimates", "shopapp:estimates", "estimates"),
                 ("close", "Close the day", "shopapp:close", None)]),
    ("Configuration", [("settings", "Settings", "shopapp:settings", None)]),
]
AREAS = {"sell": ("/app/sell", "/app/receipt"), "expense": ("/app/expenses",), "stock": ("/app/stock", "/app/products"),
         "credit": ("/app/customers",), "reports": ("/app/reports",), "quote": ("/app/invoices",), "trend": ("/app/estimates",), "close": ("/app/close",),
         "settings": ("/app/settings", "/app/plan", "/app/help", "/app/staff", "/app/welcome")}


def _on(request, key):
    return request.path.startswith(AREAS[key])


def shop(request):
    member = getattr(request, "member", None)
    if member is None:
        return {}
    lang = request.lang
    from siteconfig.models import EstimateSettings

    estimates_on = EstimateSettings.load().enabled and member.may("profit")

    def allowed(right):
        if right == "estimates":
            return estimates_on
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
    return {"shop": request.shop, "member": member, "shop_plan": getattr(request, "plan", None), "shop_nav": side}
