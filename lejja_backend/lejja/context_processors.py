import json

from django.conf import settings

from .i18n import tr

# Words the page scripts show, sent once in the page's language.
SCRIPT_WORDS = [
    "Could not save. Try again.", "Saved records sent to the server.", "No internet. Saved here and will send when online.",
    "Pick the customer for a sale on credit.", "Add at least one product.",
]


def site(request):
    from siteconfig.models import SiteSettings

    lang = getattr(request, "lang", "en")
    return {
        "site": SiteSettings.load(),
        "lang": lang,
        "theme": getattr(request, "theme", "light"),
        "theme_class": "th-dark" if getattr(request, "theme", "light") == "dark" else "th-light",
        "management_path": settings.MANAGEMENT_PATH,
        "script_words": json.dumps({w: tr(w, lang) for w in SCRIPT_WORDS}, ensure_ascii=False),
        "debug": settings.DEBUG,
    }
