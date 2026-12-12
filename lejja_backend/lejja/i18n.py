"""English and Kiswahili. Text is written in English; tr() gives the Kiswahili when asked."""
import re

from .words import DATE_WORDS, SW

_DATE = re.compile(r"\b(" + "|".join(sorted((re.escape(w) for w in DATE_WORDS), key=len, reverse=True)) + r")\b") if DATE_WORDS else None


def tr(text, lang="en"):
    if lang != "sw" or not text:
        return text
    text = str(text)
    found = SW.get(text)
    if found is not None:
        return found
    return text


def tr_date(text, lang="en"):
    """Month and day names inside a date, such as Friday, 11 December."""
    if lang != "sw" or not text or _DATE is None:
        return text
    return _DATE.sub(lambda m: DATE_WORDS.get(m.group(1), m.group(1)), str(text))


def lang_of(request):
    return getattr(request, "lang", "en") if request is not None else "en"
