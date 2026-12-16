"""Branded PDF reports with reportlab: navy band, key figures, daily table, products and money owed."""
import io

from django.conf import settings
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from lejja.i18n import tr, tr_date

from . import figures
from .excel import TITLES

NAVY = colors.HexColor("#0B1630")
RED = colors.HexColor("#C8102E")
INK = colors.HexColor("#141A26")
MUTED = colors.HexColor("#5E6472")
TINT = colors.HexColor("#EEF1F7")
LINE = colors.HexColor("#D9D4CA")

H = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=12, textColor=NAVY, spaceBefore=10, spaceAfter=6)
P = ParagraphStyle("p", fontName="Helvetica", fontSize=8.5, textColor=MUTED, leading=11)


def money(value):
    return f"{int(round(value)):,}"


def _grid(rows, widths, right_from=1, total=False):
    table = Table(rows, colWidths=widths, repeatRows=1)
    style = [
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("FONT", (0, 1), (-1, -1), "Helvetica", 8),
        ("TEXTCOLOR", (0, 1), (-1, -1), INK),
        ("ALIGN", (right_from, 0), (-1, -1), "RIGHT"),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for i in range(2, len(rows), 2):
        style.append(("BACKGROUND", (0, i), (-1, i), TINT))
    if total:
        style += [("FONT", (0, -1), (-1, -1), "Helvetica-Bold", 8), ("LINEABOVE", (0, -1), (-1, -1), 1.2, NAVY), ("BACKGROUND", (0, -1), (-1, -1), colors.white)]
    table.setStyle(TableStyle(style))
    return table


def build(shop, kind, day_from, day_to, lang="en"):
    channel = kind if kind in ("retail", "wholesale") else "all"
    title = tr(TITLES.get(kind, "Summary report"), lang)
    span = tr_date(f"{day_from:%d %b %Y} to {day_to:%d %b %Y}", lang).replace(" to ", f" {tr('to', lang)} ")
    made = tr_date(timezone.localtime().strftime("%d %b %Y, %H:%M"), lang)
    logo = settings.BASE_DIR / "static" / "img" / "lejja-mark.png"

    def band(canvas, doc):
        width, height = A4
        canvas.saveState()
        canvas.setFillColor(NAVY)
        canvas.rect(0, height - 30 * mm, width, 30 * mm, stroke=0, fill=1)
        canvas.setFillColor(RED)
        canvas.rect(0, height - 31 * mm, width, 1 * mm, stroke=0, fill=1)
        if logo.exists():
            canvas.drawImage(str(logo), 14 * mm, height - 23 * mm, 14 * mm, 14 * mm, mask="auto")
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 15)
        canvas.drawString(32 * mm, height - 15 * mm, f"Lejja  |  {title}")
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(colors.HexColor("#C9D0DE"))
        canvas.drawString(32 * mm, height - 21 * mm, f"{shop.name}{', ' + shop.area if shop.area else ''}.  {span}.")
        canvas.drawString(32 * mm, height - 25.5 * mm, f"{tr('Prepared', lang)} {made}. {tr('All amounts in Tanzanian shillings.', lang)}")
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(14 * mm, 10 * mm, f"Lejja  |  {shop.number}")
        canvas.drawRightString(width - 14 * mm, 10 * mm, f"{tr('Page', lang)} {doc.page}")
        canvas.restoreState()

    data = figures.summary(shop, day_from, day_to, channel)
    story = []
    cards = [
        [tr("Net sales", lang), tr("Gross profit", lang), tr("Operating expenses", lang) if channel == "all" else tr("Margin", lang), tr("Net profit", lang) if channel == "all" else tr("Number of sales", lang)],
        [money(data["net"]), money(data["gross_profit"]), money(data["expenses"]) if channel == "all" else f"{data['margin'] * 100:.1f}%",
         money(data["net_profit"]) if channel == "all" else str(data["count"])],
    ]
    key = Table(cards, colWidths=[45 * mm] * 4)
    key.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, 0), "Helvetica", 8), ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
        ("FONT", (0, 1), (-1, 1), "Helvetica-Bold", 15), ("TEXTCOLOR", (0, 1), (-1, 1), NAVY),
        ("BACKGROUND", (0, 0), (-1, -1), TINT), ("BOX", (0, 0), (-1, -1), 0.4, LINE), ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.white),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story += [key, Spacer(1, 6)]

    story.append(Paragraph(tr("Profit and loss", lang), H))
    pnl = [[tr("Measure", lang), tr("Amount", lang)],
           [tr("Sales", lang), money(data["gross"])], [tr("Discounts", lang), money(-data["discount"])], [tr("Net sales", lang), money(data["net"])],
           [tr("Cost of goods", lang), money(-data["cost"])], [tr("Gross profit", lang), money(data["gross_profit"])],
           [tr("Margin", lang), f"{data['margin'] * 100:.1f}%"]]
    if channel == "all":
        pnl += [[tr("Operating expenses", lang), money(-data["expenses"])], [tr("Net profit", lang), money(data["net_profit"])]]
    story.append(_grid(pnl, [120 * mm, 60 * mm], total=True))

    story.append(Paragraph(tr("Daily overview", lang), H))
    rows = [[tr(h, lang) for h in ("Date", "Sales", "Net sales", "Gross profit", "Cash", "M-Pesa", "Bank", "On credit")]]
    total = [0] * 7
    for d in figures.daily(shop, day_from, day_to, channel):
        values = [d["gross"], d["net"], d["net"] - d["cost"], d["cash"], d["mpesa"], d["bank"], d["credit"]]
        total = [a + b for a, b in zip(total, values)]
        rows.append([tr_date(d["day"].strftime("%a %d %b"), lang)] + [money(v) for v in values])
    rows.append([tr("Total", lang)] + [money(v) for v in total])
    story.append(_grid(rows, [26 * mm] + [22 * mm] * 7, total=True))

    top = figures.top_products(shop, day_from, day_to, channel)
    if top:
        story.append(Paragraph(tr("Best selling products", lang), H))
        rows = [[tr("Product", lang), tr("Qty", lang), tr("Sales value", lang), tr("Gross profit", lang)]]
        for p in top:
            rows.append([p["name"], f"{p['qty']:,.3f}".rstrip("0").rstrip(".") + f" {tr(p['unit'], lang)}", money(p["amount"]), money(p["profit"])])
        story.append(_grid(rows, [80 * mm, 34 * mm, 34 * mm, 34 * mm]))

    if data["expense_categories"]:
        story.append(Paragraph(tr("Operating expenses", lang), H))
        rows = [[tr("Category", lang), tr("Amount", lang)]] + [[tr(r["category__name"], lang), money(r["s"])] for r in data["expense_categories"]]
        rows.append([tr("Total", lang), money(data["expenses"])])
        story.append(_grid(rows, [120 * mm, 60 * mm], total=True))

    owing = figures.customers(shop)[:15]
    if owing:
        story.append(Paragraph(tr("Customers who owe", lang), H))
        rows = [[tr("Customer", lang), tr("Phone", lang), tr("Owes", lang), tr("Days owed", lang)]]
        rows += [[c["name"], c["phone"], money(c["owed"]), str(c["days"])] for c in owing]
        story.append(_grid(rows, [70 * mm, 40 * mm, 40 * mm, 30 * mm], right_from=2))
    story += [Spacer(1, 8), Paragraph(tr("Voided sales and expenses are left out. They stay in the shop's history with the reason.", lang), P)]

    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=38 * mm, bottomMargin=18 * mm,
                            title=f"Lejja {title}", author="Lejja")
    doc.build(story, onFirstPage=band, onLaterPages=band)
    return out.getvalue()


def filename(shop, kind, day_from, day_to, lang, ext):
    title = tr(TITLES.get(kind, "Summary report"), lang)
    span = tr_date(f"{day_from:%d %b} to {day_to:%d %b %Y}", lang).replace(" to ", f" {tr('to', lang)} ")
    return f"Lejja {title} {span}.{ext}"


def owner_report(owner, view, lang="en"):
    """The owner's report across all their shops: totals, each shop, stock, expenses and the daily trend."""
    from shops.overview import LABELS

    title = tr("All shops report", lang)
    span = tr_date(f"{view['start']:%d %b %Y} to {view['end']:%d %b %Y}", lang).replace(" to ", f" {tr('to', lang)} ")
    made = tr_date(timezone.localtime().strftime("%d %b %Y, %H:%M"), lang)
    logo = settings.BASE_DIR / "static" / "img" / "lejja-mark.png"
    rows, totals = view["rows"], view["totals"]

    def band(canvas, doc):
        width, height = A4
        canvas.saveState()
        canvas.setFillColor(NAVY)
        canvas.rect(0, height - 30 * mm, width, 30 * mm, stroke=0, fill=1)
        canvas.setFillColor(RED)
        canvas.rect(0, height - 31 * mm, width, 1 * mm, stroke=0, fill=1)
        if logo.exists():
            canvas.drawImage(str(logo), 14 * mm, height - 23 * mm, 14 * mm, 14 * mm, mask="auto")
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 15)
        canvas.drawString(32 * mm, height - 15 * mm, f"Lejja  |  {title}")
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(colors.HexColor("#C9D0DE"))
        canvas.drawString(32 * mm, height - 21 * mm, f"{owner.name}, {len(rows)} {tr('shops', lang)}.  {tr(LABELS.get(view['span'], ''), lang)}: {span}.")
        canvas.drawString(32 * mm, height - 25.5 * mm, f"{tr('Prepared', lang)} {made}. {tr('All amounts in Tanzanian shillings.', lang)}")
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(14 * mm, 10 * mm, "Lejja")
        canvas.drawRightString(width - 14 * mm, 10 * mm, f"{tr('Page', lang)} {doc.page}")
        canvas.restoreState()

    story = []
    cards = [[tr("Net sales", lang), tr("Gross profit", lang), tr("Operating expenses", lang), tr("Net profit", lang)],
             [money(totals["sales"]), money(totals["profit"]), money(totals["expenses"]), money(totals["net_profit"])]]
    key = Table(cards, colWidths=[45 * mm] * 4)
    key.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, 0), "Helvetica", 8), ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
        ("FONT", (0, 1), (-1, 1), "Helvetica-Bold", 15), ("TEXTCOLOR", (0, 1), (-1, 1), NAVY),
        ("BACKGROUND", (0, 0), (-1, -1), TINT), ("BOX", (0, 0), (-1, -1), 0.4, LINE), ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.white),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story += [key, Spacer(1, 6)]

    story.append(Paragraph(tr("How each shop is doing", lang), H))
    table = [[tr(h, lang) for h in ("Shop", "Sales", "Net sales", "Gross profit", "Expenses", "Net profit")]]
    for r in rows:
        table.append([r["shop"].name, str(r["count"]), money(r["sales"]), money(r["profit"]), money(r["expenses"]), money(r["net_profit"])])
    table.append([tr("Total", lang), str(totals["count"]), money(totals["sales"]), money(totals["profit"]), money(totals["expenses"]), money(totals["net_profit"])])
    story.append(_grid(table, [56 * mm, 18 * mm, 27 * mm, 27 * mm, 26 * mm, 28 * mm], total=True))

    story.append(Paragraph(tr("How customers paid", lang), H))
    table = [[tr(h, lang) for h in ("Shop", "Cash", "M-Pesa", "Bank", "On credit")]]
    for r in rows:
        table.append([r["shop"].name, money(r["cash"]), money(r["mpesa"]), money(r["bank"]), money(r["credit"])])
    table.append([tr("Total", lang), money(totals["cash"]), money(totals["mpesa"]), money(totals["bank"]), money(totals["credit"])])
    story.append(_grid(table, [62 * mm, 30 * mm, 30 * mm, 30 * mm, 30 * mm], total=True))

    story.append(Paragraph(tr("Stock and money owed", lang), H))
    table = [[tr(h, lang) for h in ("Shop", "Products", "Stock value", "Low stock", "Customers owe")]]
    for r in rows:
        table.append([r["shop"].name, str(r["products"]), money(r["stock_value"]), str(r["low"]), money(r["owed"])])
    table.append([tr("Total", lang), str(totals["products"]), money(totals["stock_value"]), str(totals["low"]), money(totals["owed"])])
    story.append(_grid(table, [62 * mm, 26 * mm, 34 * mm, 26 * mm, 34 * mm], total=True))
    low = [(r["shop"].name, ", ".join(r["low_items"])) for r in rows if r["low_items"]]
    if low:
        story.append(Paragraph(tr("Running low", lang), H))
        story.append(_grid([[tr("Shop", lang), tr("Products", lang)]] + [[a, Paragraph(b, P)] for a, b in low], [56 * mm, 126 * mm], right_from=9))

    if view["expense_split"]:
        story.append(Paragraph(tr("Operating expenses", lang), H))
        table = [[tr("Category", lang), tr("Amount", lang)]] + [[tr(e["name"], lang), money(e["amount"])] for e in view["expense_split"]]
        table.append([tr("Total", lang), money(totals["expenses"])])
        story.append(_grid(table, [120 * mm, 60 * mm], total=True))
        for r in rows:
            if r["categories"]:
                story.append(Paragraph(f"{tr('Expenses', lang)}: {r['shop'].name}", H))
                table = [[tr("Category", lang), tr("Amount", lang)]] + [[tr(c["category__name"], lang), money(c["s"])] for c in r["categories"]]
                table.append([tr("Total", lang), money(r["expenses"])])
                story.append(_grid(table, [120 * mm, 60 * mm], total=True))

    if view["trend"]:
        story.append(Paragraph(tr("Daily net sales, all shops", lang), H))
        table = [[tr("Date", lang), tr("Net sales", lang)]] + [[tr_date(t["day"].strftime("%a %d %b"), lang), money(t["net"])] for t in view["trend"]]
        table.append([tr("Total", lang), money(sum(t["net"] for t in view["trend"]))])
        story.append(_grid(table, [120 * mm, 60 * mm], total=True))
    story += [Spacer(1, 8), Paragraph(tr("Voided sales and expenses are left out. They stay in the shop's history with the reason.", lang), P)]

    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=38 * mm, bottomMargin=18 * mm,
                            title=f"Lejja {title}", author="Lejja")
    doc.build(story, onFirstPage=band, onLaterPages=band)
    return out.getvalue()
