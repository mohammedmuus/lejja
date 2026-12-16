"""Link share cards: the picture and words a chat app shows when someone pastes a Lejja link."""
import re

from django.conf import settings
from django.templatetags.static import static
from django.utils.html import escape

from .i18n import tr

CARDS = {
    "site": ("img/share/lejja-site.jpg", "Lejja", "Review and organise your business with certainty."),
    "shop": ("img/share/lejja-shop.jpg", "Lejja: sign in to your shop", "Record sales, stock and expenses on a phone or a computer."),
    "office": ("img/share/lejja-office.jpg", "Lejja management", "For the Lejja team only."),
    "app": ("img/share/lejja-app.jpg", "Download the Lejja app", "For Android and iPhone. Keeps working when the internet is off."),
}

# Chat and social apps that fetch a page only to draw its preview.
PREVIEW_BOTS = re.compile(r"WhatsApp|facebookexternalhit|Facebot|LinkedInBot|TelegramBot|Twitterbot|Slackbot|Discordbot|SkypeUriPreview|Pinterest", re.I)


def card_for(path):
    if path.startswith(f"/{settings.MANAGEMENT_PATH}/"):
        return "office"
    if path.startswith("/get-the-app/"):
        return "app"
    if path.startswith("/app/"):
        return "shop"
    return "site"


def meta(request, kind=None):
    """Open Graph and X tags for the page being served."""
    image, title, text = CARDS[kind or card_for(request.path)]
    lang = getattr(request, "lang", "en")
    # Built from SITE_URL, never from the request's Host header, which a visitor controls.
    base = settings.SITE_URL.rstrip("/")
    url = base + request.path
    img = static(image)
    img = img if img.startswith("http") else base + img
    title, text = escape(tr(title, lang)), escape(tr(text, lang))
    return (
        f'<meta property="og:type" content="website"><meta property="og:site_name" content="Lejja">'
        f'<meta property="og:title" content="{title}"><meta property="og:description" content="{text}">'
        f'<meta property="og:url" content="{escape(url)}"><meta property="og:image" content="{escape(img)}">'
        f'<meta property="og:image:type" content="image/jpeg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
        f'<meta property="og:image:alt" content="{title}"><meta property="og:locale" content="{"sw_TZ" if lang == "sw" else "en_GB"}">'
        f'<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{title}">'
        f'<meta name="twitter:description" content="{text}"><meta name="twitter:image" content="{escape(img)}">'
    )


def preview_page(request):
    """The small page preview bots get for areas behind a sign in."""
    image, title, text = CARDS[card_for(request.path)]
    lang = getattr(request, "lang", "en")
    return (
        f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><title>{escape(tr(title, lang))}</title>'
        f'<meta name="description" content="{escape(tr(text, lang))}"><meta name="robots" content="noindex, nofollow">{meta(request)}</head>'
        f'<body><h1>{escape(tr(title, lang))}</h1><p>{escape(tr(text, lang))}</p></body></html>'
    )
