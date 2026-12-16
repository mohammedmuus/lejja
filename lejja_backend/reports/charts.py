"""Small line charts drawn as SVG for the web pages. Colours come from the page's own CSS, so they follow the theme."""
from django.utils.html import escape
from django.utils.safestring import mark_safe

W, H, LEFT, RIGHT, TOP, BOTTOM = 640, 230, 54, 12, 12, 28


def short(value):
    """1,250,000 as 1.3M and 45,000 as 45K, for chart scales."""
    v = abs(value)
    sign = "-" if value < 0 else ""
    if v >= 1_000_000:
        return f"{sign}{v / 1_000_000:.1f}".rstrip("0").rstrip(".") + "M"
    if v >= 1_000:
        return f"{sign}{round(v / 1_000)}K"
    return f"{sign}{int(v)}"


def _nice(top):
    if top <= 0:
        return 1
    magnitude = 10 ** (len(str(int(top))) - 1)
    for m in (1, 2, 2.5, 5, 10):
        if m * magnitude >= top:
            return m * magnitude
    return 10 * magnitude


def line_chart(labels, series, future=None, title=""):
    """series: list of (css class, values, values ahead or None). Values ahead are drawn dashed after the last real point."""
    future = future or []
    points = len(labels) + len(future)
    if points < 2:
        return ""
    every = [v for _, values, ahead in series for v in list(values) + list(ahead or [])]
    top, bottom = max(every + [0]), min(every + [0])
    step = _nice((top - bottom) / 4 or 1)
    low = -step * -(-(-bottom) // step) if bottom < 0 else 0
    high = low + step * 4
    while high < top:
        high += step
    span = high - low
    pw, ph = W - LEFT - RIGHT, H - TOP - BOTTOM

    def x(i):
        return LEFT + pw * i / (points - 1)

    def y(v):
        return TOP + ph * (high - v) / span

    out = [f'<svg class="ch" viewBox="0 0 {W} {H}" role="img" aria-label="{escape(title)}" preserveAspectRatio="none">']
    for k in range(int(round(span / step)) + 1):
        v = low + step * k
        out.append(f'<line class="grid" x1="{LEFT}" x2="{W - RIGHT}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>')
        out.append(f'<text class="ax" x="{LEFT - 8}" y="{y(v) + 3.5:.1f}" text-anchor="end">{short(v)}</text>')
    if low < 0:
        out.append(f'<line class="zero" x1="{LEFT}" x2="{W - RIGHT}" y1="{y(0):.1f}" y2="{y(0):.1f}"/>')
    if future:
        edge = x(len(labels) - 1)
        out.append(f'<rect class="ahead" x="{edge:.1f}" y="{TOP}" width="{W - RIGHT - edge:.1f}" height="{ph}"/>')
    names = list(labels) + list(future)
    gap = max(1, round(points / 7))
    for i, name in enumerate(names):
        if i % gap == 0 or i == points - 1:
            anchor = "start" if i == 0 else "end" if i == points - 1 else "middle"
            cls = ("ax fut" if i >= len(labels) else "ax") + (" alt" if (i // gap) % 2 and i != points - 1 else "")
            out.append(f'<text class="{cls}" x="{x(i):.1f}" y="{H - 8}" text-anchor="{anchor}">{escape(name)}</text>')
    for cls, values, ahead in series:
        pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(values))
        out.append(f'<polyline class="ln {cls}" points="{pts}"/>')
        if ahead:
            n = len(values) - 1
            fut = " ".join(f"{x(n + i):.1f},{y(v):.1f}" for i, v in enumerate([values[-1]] + list(ahead)))
            out.append(f'<polyline class="ln dash {cls}" points="{fut}"/>')
        if values:
            out.append(f'<circle class="dot {cls}" cx="{x(len(values) - 1):.1f}" cy="{y(values[-1]):.1f}" r="3.4"/>')
    out.append("</svg>")
    return mark_safe("".join(out))


def spark(values, labels=(), title="", empty=""):
    """
    A small line with a soft fill, for summary cards. The SVG only holds the line, drawn to the card's width at a fixed
    height; the time labels are ordinary text under it, so they keep their size on any screen. With nothing to show yet,
    a short note sits on a flat base line instead.
    """
    values = list(values or [0])
    if len(values) < 2:
        values = [0] + values
    w, h, pad = 300, 60, 3
    top = max(max(values), 1)
    n = len(values) - 1

    def x(i):
        return w * i / n

    def y(v):
        return pad + (h - 2 * pad) * (1 - v / top)

    line = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(values))
    area = f"0,{h} {line} {w},{h}"
    nothing = not any(values)
    out = [f'<div class="spark{" none" if nothing else ""}" role="img" aria-label="{escape(title)}">',
           f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true">',
           f'<polygon class="area" points="{area}"/><polyline class="ln" points="{line}"/></svg>']
    if nothing and empty:
        out.append(f'<span class="spark-note">{escape(empty)}</span>')
    labels = list(labels)
    if labels:
        picks = sorted({0, len(labels) // 3, 2 * len(labels) // 3, len(labels) - 1})
        out.append('<div class="spark-ax">' + "".join(f"<span>{escape(labels[i])}</span>" for i in picks) + "</div>")
    out.append("</div>")
    return mark_safe("".join(out))
