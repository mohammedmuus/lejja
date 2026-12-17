from django.conf import settings
from django.urls import reverse

from lejja.i18n import tr

GROUPS = [
    ("Overview", [("dashboard", "home", "Dashboard", "dashboard:overview")]),
    ("Shops", [("shops", "shop", "Shops", "dashboard:shops"), ("subscriptions", "plan", "Subscriptions", "dashboard:subscriptions"),
               ("payments", "money", "Payments", "dashboard:payments")]),
    ("Help", [("support", "help", "Support", "dashboard:support"), ("messages", "message", "Messages", "dashboard:messages"),
              ("testimonials", "quote", "Testimonials", "dashboard:testimonials")]),
    ("System", [("people", "people", "People", "dashboard:people"), ("audit", "audit", "Audit log", "dashboard:audit"),
                ("voice", "mic", "Voice words", "dashboard:voice"), ("backups", "backup", "Backups", "dashboard:backups"),
                ("settings", "settings", "Admin settings", "dashboard:settings")]),
]
BAR = [("dashboard", "home", "Home", "dashboard:overview"), ("shops", "shop", "Shops", "dashboard:shops"), ("payments", "money", "Payments", "dashboard:payments"),
       ("support", "help", "Support", "dashboard:support"), ("more", "more", "More", "dashboard:more")]


def nav(request):
    prefix = f"/{settings.MANAGEMENT_PATH}/"
    user = getattr(request, "user", None)
    if not request.path.startswith(prefix) or user is None or not user.is_authenticated or not user.is_staff:
        return {}
    lang = getattr(request, "lang", "en")
    current = request.resolver_match.url_name if request.resolver_match else ""
    owner = {"voice_product": "voice", "voice_product_new": "voice", "voice_word": "voice", "voice_word_new": "voice", "overview": "dashboard", "shop": "shops", "ticket": "support", "more": "more", "payments_export": "payments", "audit_export": "audit"}
    active = owner.get(current, current)
    groups = []
    for label, items in GROUPS:
        shown = [{"icon": i, "label": tr(t, lang), "url": reverse(n), "on": active == key or (key == "dashboard" and active == "dashboard")}
                 for key, i, t, n in items if user.can_admin(key)]
        if shown:
            groups.append({"label": tr(label, lang), "items": shown})
    bar = []
    for key, i, t, n in BAR:
        if key == "more" or user.can_admin(key):
            bar.append({"icon": i, "label": tr(t, lang), "url": reverse(n), "on": active == key})
    return {"admin_nav": groups, "admin_bar": bar[:5]}
