"""Which periods each report allows. The web app, the phone app and the downloads all follow these."""
from datetime import timedelta

# The whole-shop view and summary report look back further; retail and wholesale stay short and detailed.
SPANS = {"all": ("week", "month", "3m", "6m", "year"), "retail": ("day", "week", "month"), "wholesale": ("day", "week", "month")}
DEFAULT_SPAN = {"all": "month", "retail": "week", "wholesale": "week"}
MAX_DAYS = {"all": 366, "summary": 366, "retail": 31, "wholesale": 31, "combined": 31}


LABELS = {"day": "Day", "week": "Week", "month": "Month", "3m": "3 months", "6m": "6 months", "year": "12 months"}


def span_start(span, today):
    return {"day": today, "week": today - timedelta(days=6), "month": today.replace(day=1), "3m": today - timedelta(days=90),
            "6m": today - timedelta(days=182), "year": today - timedelta(days=365)}[span]


def fit(start, end, key):
    """Puts the dates in order and shortens the period to what this report allows."""
    if end < start:
        start, end = end, start
    return start, min(end, start + timedelta(days=MAX_DAYS.get(key, 31) - 1))
