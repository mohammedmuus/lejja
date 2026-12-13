"""
Receipt roll PDFs for sales and quotations: 80 mm wide like a supermarket slip,
as long as the lines need. Carries the shop's details and the Lejja mark.
"""
import io

from django.utils import timezone
from reportlab.lib.colors import Color, HexColor
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from lejja.i18n import tr

WIDTH = 80 * mm
EDGE = 5 * mm
NAVY = HexColor("#0B1630")
RED = HexColor("#C8102E")
MUTED = HexColor("#5A6170")
LINE = HexColor("#C9CDD5")


def _money(n):
    return f"{int(n):,}"


def _qty(q):
    text = f"{q:.3f}".rstrip("0").rstrip(".")
    return text or "0"


def _wrap(text, font, size, width):
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if stringWidth(test, font, size) <= width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            while stringWidth(w, font, size) > width and len(w) > 1:
                cut = len(w)
                while cut > 1 and stringWidth(w[:cut], font, size) > width:
                    cut -= 1
                lines.append(w[:cut])
                w = w[cut:]
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def _mark(c, x, y, size):
    """The Lejja mark, with (x, y) at its bottom left."""
    k = size / 24
    c.setFillColor(NAVY)
    c.roundRect(x, y, size, size, 7 * k, stroke=0, fill=1)
    c.setStrokeColor(Color(1, 1, 1))
    c.setLineCap(1)
    c.setLineJoin(1)
    c.setLineWidth(2.3 * k)
    p = c.beginPath()
    p.moveTo(x + 8 * k, y + size - 6.2 * k)
    p.lineTo(x + 8 * k, y + size - 16.8 * k)
    p.lineTo(x + 16.6 * k, y + size - 16.8 * k)
    c.drawPath(p, stroke=1, fill=0)
    c.setStrokeColor(Color(1, 1, 1, alpha=.5))
    c.setLineWidth(1.6 * k)
    c.line(x + 11.6 * k, y + size - 10.4 * k, x + 15.8 * k, y + size - 10.4 * k)
    c.line(x + 11.6 * k, y + size - 13.6 * k, x + 14.8 * k, y + size - 13.6 * k)
    c.saveState()
    c.translate(x + 17.4 * k, y + size - 6.6 * k)
    c.rotate(14)
    c.setFillColor(RED)
    c.roundRect(-2.4 * k, -1.5 * k, 4.8 * k, 3 * k, .7 * k, stroke=0, fill=1)
    c.restoreState()


class _Roll:
    """Collects the rows first, so the page can be exactly as long as the slip."""

    def __init__(self):
        self.rows = []

    def text(self, text, size=8.5, bold=False, align="left", color=None, gap=2):
        font = "Helvetica-Bold" if bold else "Helvetica"
        for ln in _wrap(text, font, size, WIDTH - 2 * EDGE):
            self.rows.append(("text", ln, font, size, align, color, gap))

    def pair(self, left, right, size=8.5, bold=False, gap=2):
        font = "Helvetica-Bold" if bold else "Helvetica"
        room = WIDTH - 2 * EDGE - stringWidth(right, font, size) - 6
        lines = _wrap(left, font, size, room)
        for ln in lines[:-1]:
            self.rows.append(("text", ln, font, size, "left", None, gap))
        self.rows.append(("pair", (lines[-1], right), font, size, "left", None, gap))

    def rule(self, dashed=True):
        self.rows.append(("rule", dashed, None, 0, None, None, 5))

    def space(self, height):
        self.rows.append(("space", height, None, 0, None, None, 0))

    def height(self):
        h = 0
        for kind, value, _, size, _, _, gap in self.rows:
            h += value if kind == "space" else (6 if kind == "rule" else size * 1.25) + gap
        return h

    def draw(self, c, top):
        y = top
        right = WIDTH - EDGE
        for kind, value, font, size, align, color, gap in self.rows:
            if kind == "space":
                y -= value
                continue
            if kind == "rule":
                y -= 3
                c.setStrokeColor(LINE)
                c.setLineWidth(.6)
                c.setDash(2, 2) if value else c.setDash()
                c.line(EDGE, y, right, y)
                c.setDash()
                y -= 3 + gap
                continue
            y -= size * 1.05
            c.setFont(font, size)
            c.setFillColor(color or NAVY)
            if kind == "pair":
                c.drawString(EDGE, y, value[0])
                c.drawRightString(right, y, value[1])
            elif align == "center":
                c.drawCentredString(WIDTH / 2, y, value)
            elif align == "right":
                c.drawRightString(right, y, value)
            else:
                c.drawString(EDGE, y, value)
            y -= size * .2 + gap
        return y


def _head(roll, shop, lang):
    roll.space(30)  # room for the mark
    roll.text(shop.name, size=12, bold=True, align="center", gap=1)
    bits = [shop.area, shop.phone, f"TIN {shop.tin}" if getattr(shop, "tin", "") else ""]
    for b in [b for b in bits if b]:
        roll.text(b, size=8, align="center", color=MUTED, gap=1)
    roll.rule()


def _lines(roll, lines, lang):
    for l in lines:
        roll.text(l.name, size=8.5, bold=True, gap=0)
        unit = tr("pack", lang) if l.mode == "pack" else ""
        roll.pair(f"{_qty(l.qty)}{(' ' + unit) if unit else ''} x {_money(l.price)}", _money(l.amount), size=8.5, gap=3)
    roll.rule()


def _foot(roll, shop, lang, served_by):
    roll.rule()
    if shop.receipt_footer:
        roll.text(shop.receipt_footer, size=8, align="center", gap=1)
    if served_by:
        roll.text(f"{tr('Served by', lang)} {served_by}", size=7.5, align="center", color=MUTED, gap=1)
    roll.space(6)
    roll.text(tr("Kept with Lejja", lang), size=7, align="center", color=MUTED, gap=0)


def _render(roll, title):
    height = max(roll.height() + 2 * EDGE, 90 * mm)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(WIDTH, height))
    c.setTitle(title)
    c.setAuthor("Lejja")
    c.setCreator("Lejja")
    _mark(c, WIDTH / 2 - 11, height - EDGE - 22, 22)
    roll.draw(c, height - EDGE)
    c.showPage()
    c.save()
    return buf.getvalue()


def sale_pdf(sale, lang="en"):
    shop = sale.shop
    roll = _Roll()
    _head(roll, shop, lang)
    roll.text(tr("RECEIPT", lang), size=10, bold=True, align="center", gap=2)
    roll.pair(f"{tr('Receipt', lang)} {sale.number}", timezone.localtime(sale.created_at).strftime("%d/%m/%Y %H:%M"), size=8)
    if sale.customer_id:
        roll.text(f"{tr('Customer', lang)}: {sale.customer.name}", size=8)
    roll.rule()
    _lines(roll, sale.lines.all(), lang)
    if sale.discount:
        roll.pair(tr("Subtotal", lang), _money(sale.subtotal), size=8.5)
        roll.pair(tr("Discount", lang), f"-{_money(sale.discount)}", size=8.5)
    roll.pair(tr("Total", lang), f"TSh {_money(sale.total)}", size=11, bold=True, gap=3)
    roll.pair(tr("Paid with", lang), tr(sale.get_method_display(), lang), size=8.5)
    if sale.voided_at:
        roll.text(tr("VOIDED", lang), size=11, bold=True, align="center", color=RED)
    _foot(roll, shop, lang, str(sale.by) if sale.by_id else "")
    return _render(roll, f"{tr('Receipt', lang)} {sale.number}")


def quote_pdf(q, lang="en"):
    shop = q.shop
    roll = _Roll()
    _head(roll, shop, lang)
    roll.text(tr("INVOICE", lang), size=10, bold=True, align="center", gap=2)
    roll.pair(f"{tr('Invoice', lang)} {q.number}", timezone.localtime(q.created_at).strftime("%d/%m/%Y %H:%M"), size=8)
    if q.customer_name:
        roll.text(f"{tr('Customer', lang)}: {q.customer_name}", size=8)
    if q.customer_phone:
        roll.text(f"{tr('Phone', lang)}: {q.customer_phone}", size=8)
    roll.rule()
    _lines(roll, q.lines.all(), lang)
    if q.discount:
        roll.pair(tr("Subtotal", lang), _money(q.subtotal), size=8.5)
        roll.pair(tr("Discount", lang), f"-{_money(q.discount)}", size=8.5)
    roll.pair(tr("Total", lang), f"TSh {_money(q.total)}", size=11, bold=True, gap=3)
    if q.state == "sold":
        roll.text(tr("PAID", lang), size=11, bold=True, align="center")
    elif q.state == "cancelled":
        roll.text(tr("CANCELLED", lang), size=11, bold=True, align="center", color=RED)
    else:
        roll.text(tr("Not paid yet", lang), size=8, align="center", color=MUTED)
    _foot(roll, shop, lang, str(q.by) if q.by_id else "")
    return _render(roll, f"{tr('Invoice', lang)} {q.number}")


def filename(kind, number):
    return f"lejja-{kind}-{number}.pdf"

