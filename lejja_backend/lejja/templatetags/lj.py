from django import template
from django.utils import timezone

from lejja.i18n import tr, tr_date

register = template.Library()


@register.simple_tag(takes_context=True)
def t(context, text):
    """{% t "Sell" %} shows the word in the page's language."""
    request = context.get("request")
    return tr(text, getattr(request, "lang", "en"))


@register.filter
def tsh(value):
    """Whole shillings with thousands commas: 1,486,500."""
    try:
        number = round(float(value))
    except (TypeError, ValueError):
        return value
    return f"{number:,}"


@register.filter
def qty(value):
    """A quantity without trailing zeros: 2, 0.5, 2.25."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return value
    text = f"{number:,.3f}".rstrip("0").rstrip(".")
    return text or "0"


@register.simple_tag(takes_context=True)
def day(context, value, fmt="%a %d %b"):
    """A date written in the page's language."""
    if value is None:
        return ""
    if hasattr(value, "tzinfo") and getattr(value, "hour", None) is not None and timezone.is_aware(value):
        value = timezone.localtime(value)
    text = value.strftime(fmt).replace(" 0", " ")
    if text.startswith("0"):
        text = text[1:]
    request = context.get("request")
    return tr_date(text, getattr(request, "lang", "en"))


@register.filter
def get(mapping, key):
    try:
        return mapping.get(key)
    except AttributeError:
        return None


ICONS = {
    "sell": '<path d="M4 7h16l-1.4 10.6a2 2 0 0 1-2 1.7H7.4a2 2 0 0 1-2-1.7z"/><path d="M9 7a3 3 0 0 1 6 0"/>',
    "expense": '<rect x="3" y="6" width="18" height="13" rx="2.5"/><path d="M3 10h18M7 15h3"/>',
    "stock": '<path d="M3 8l9-5 9 5v8l-9 5-9-5z"/><path d="M3 8l9 5 9-5M12 13v8"/>',
    "credit": '<circle cx="9" cy="8" r="3.5"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M16 11h5M18.5 8.5v5"/>',
    "reports": '<path d="M4 20V11M10 20V5M16 20v-6M21 20H3"/>',
    "close": '<path d="M3 7h18v12H3z"/><circle cx="12" cy="13" r="2.6"/><path d="M6 10v.01M18 16v.01M7 4h10"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/>',
    "home": '<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
    "shop": '<path d="M4 9l1.5-5h13L20 9M4 9h16v11H4zM4 9a2.7 2.7 0 0 0 5.3 0 2.7 2.7 0 0 0 5.4 0 2.7 2.7 0 0 0 5.3 0"/><path d="M10 20v-5h4v5"/>',
    "plan": '<rect x="3" y="4" width="18" height="17" rx="2.5"/><path d="M3 9h18M8 2.5v3M16 2.5v3M8 14h3"/>',
    "money": '<rect x="2.5" y="6" width="19" height="12" rx="2.5"/><circle cx="12" cy="12" r="2.6"/><path d="M6 12h.01M18 12h.01"/>',
    "message": '<path d="M4 5h16v11H9l-5 4z"/><path d="M8 9.5h8M8 12.5h5"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9.6 9.3a2.5 2.5 0 0 1 4.8 1c0 1.7-2.4 2.2-2.4 3.7M12 17.2v.01"/>',
    "people": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.6 2.9-6.5 6.5-6.5s6.5 2.9 6.5 6.5"/><path d="M16 4.6a3.5 3.5 0 0 1 0 6.8M18.5 13.8c1.8.9 3 2.9 3 6.2"/>',
    "audit": '<path d="M7 3h8l4 4v14H7z"/><path d="M15 3v4h4M10 12h6M10 16h6"/><path d="M4 7v14h12"/>',
    "backup": '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
    "more": '<circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/>',
    "up": '<path d="M12 19V5"/><path d="M5 12l7-7 7 7"/>',
    "trend": '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
    "scan": '<path d="M4 8V5.5A1.5 1.5 0 0 1 5.5 4H8M16 4h2.5A1.5 1.5 0 0 1 20 5.5V8M20 16v2.5a1.5 1.5 0 0 1-1.5 1.5H16M8 20H5.5A1.5 1.5 0 0 1 4 18.5V16M8 8.5v7M11 8.5v7M13.5 8.5v7M16 8.5v7"/>',
    "mic": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
    "download": '<path d="M12 4v11M7 10.5l5 5 5-5M4 19.5h16"/>',
    "quote": '<path d="M7 3.5h7.5L18.5 7.5v13H7z"/><path d="M14.5 3.5v4h4M10 11h5.5M10 14.5h5.5M10 18h3"/>',
    "share": '<circle cx="17.5" cy="5.5" r="2.5"/><circle cx="6.5" cy="12" r="2.5"/><circle cx="17.5" cy="18.5" r="2.5"/><path d="M8.7 10.8l6.6-4M8.7 13.2l6.6 4"/>',
    "print": '<path d="M7 9V3.5h10V9"/><rect x="3.5" y="9" width="17" height="8" rx="2"/><path d="M7 14h10v6.5H7z"/>',
    "moon": '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    "out": '<path d="M14 4h5a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-5M10 16l-4-4 4-4M6 12h10"/>',
    "fold": '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9 4v16M15 10l-2 2 2 2"/>',
    "back": '<path d="M15 5l-7 7 7 7"/>',
    "next": '<path d="M9 5l7 7-7 7"/>',
    "check": '<path d="M5 12l5 5 9-10"/>',
    "send": '<path d="M4 12l16-8-6 16-3-7z"/>',
    "phone": '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
    "lock": '<rect x="5" y="10.5" width="14" height="10" rx="2.5"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/>',
    "box": '<path d="M3 8l9-5 9 5v8l-9 5-9-5z"/><path d="M3 8l9 5 9-5M12 13v8"/>',
    "wifi": '<path d="M2.5 9a14 14 0 0 1 19 0M5.8 12.5a9 9 0 0 1 12.4 0M9.2 16a4 4 0 0 1 5.6 0M12 19.5v.01"/>',
    "shield": '<path d="M12 3l8 3v6c0 4.6-3.4 8.3-8 9-4.6-.7-8-4.4-8-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
}


@register.simple_tag
def icon(name, size=18):
    from django.utils.safestring import mark_safe

    path = ICONS.get(name, "")
    return mark_safe(f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '
                     f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{path}</svg>')


_VERSIONS = {}


@register.simple_tag
def asset(path):
    """A static file address that changes when the file changes, so browsers fetch the new copy after an update."""
    from django.contrib.staticfiles import finders
    from django.templatetags.static import static

    if path not in _VERSIONS:
        import hashlib

        found = finders.find(path)
        try:
            with open(found, "rb") as handle:
                _VERSIONS[path] = hashlib.sha256(handle.read()).hexdigest()[:10]
        except (TypeError, OSError):
            _VERSIONS[path] = ""
    version = _VERSIONS[path]
    return f"{static(path)}?v={version}" if version else static(path)


@register.simple_tag(takes_context=True)
def share_meta(context, kind=None):
    """Open Graph and X tags so pasted links show the Lejja card."""
    from django.utils.safestring import mark_safe

    from lejja.share import meta

    request = context.get("request")
    return mark_safe(meta(request, kind)) if request is not None else ""


@register.simple_tag
def logo(size=36):
    from django.utils.safestring import mark_safe

    return mark_safe(
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" role="img" aria-label="Lejja" style="flex:none;filter:drop-shadow(0 6px 8px rgba(11,22,48,.28))">'
        '<rect width="24" height="24" rx="7" style="fill:var(--strong)"/>'
        '<path d="M8 6.2v10.6h8.6" fill="none" style="stroke:var(--pill-fg)" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M11.6 10.4h4.2M11.6 13.6h3.2" fill="none" style="stroke:var(--pill-fg)" stroke-opacity=".5" stroke-width="1.6" stroke-linecap="round"/>'
        '<g transform="rotate(-14 17.4 6.6)"><rect x="15" y="5.1" width="4.8" height="3" rx=".7" fill="#C8102E"/>'
        '<circle cx="17.4" cy="6.6" r=".7" fill="none" stroke="#FFFFFF" stroke-opacity=".85" stroke-width=".5"/></g></svg>')


@register.simple_tag(takes_context=True)
def pick(context, en, sw):
    """Inline choice of two words where a sentence is built around a value."""
    request = context.get("request")
    return sw if getattr(request, "lang", "en") == "sw" else en


@register.filter
def trw(text, request):
    """Translate a value from the database or code: {{ value|trw:request }}."""
    return tr(text, getattr(request, "lang", "en"))


@register.filter
def phone(value):
    """0712 345 678 from 255712345678."""
    from shops.phones import display

    return display(value) if value else ""
