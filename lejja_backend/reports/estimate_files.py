"""The Estimates analysis as a branded PDF or Excel workbook, in English or Kiswahili."""
import io

from django.conf import settings
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter
from reportlab.graphics.charts.legends import Legend
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from lejja.i18n import tr, tr_date

from . import estimates
from .charts import short
from .excel import NUM, PCT, _band, _put, _table
from .pdf import INK, LINE, MUTED, NAVY, RED, TINT, _grid, money

GREEN = colors.HexColor("#16794A")
BLUE = colors.HexColor("#4F6BD8")
AMBER = colors.HexColor("#9A5B00")
H = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=12, textColor=NAVY, spaceBefore=10, spaceAfter=6)
P = ParagraphStyle("p", fontName="Helvetica", fontSize=8.5, textColor=MUTED, leading=11)
TIP = ParagraphStyle("tip", fontName="Helvetica", fontSize=9.5, textColor=INK, leading=13)


def _title(months, lang):
    return f"{tr('Estimates', lang)}, {tr(f'{months} months', lang)}"


def filename(shop, months, lang, ext):
    day = tr_date(timezone.localdate().strftime("%d %b %Y"), lang)
    return f"Lejja {tr('Estimates', lang)} {tr(f'{months} months', lang)} {day}.{ext}"


def build(shop, months, lang, fmt):
    data = estimates.build(shop, months, lang)
    if fmt == "xlsx":
        return _excel(shop, data, lang), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", filename(shop, data["months"], lang, "xlsx")
    return _pdf(shop, data, lang), "application/pdf", filename(shop, data["months"], lang, "pdf")


def _span(data, lang):
    return tr_date(f"{data['from']:%d %b %Y} to {data['to']:%d %b %Y}", lang).replace(" to ", f" {tr('to', lang)} ")


# PDF

def _chart(labels, future, series, lang, title):
    """A line chart: series is a list of (name, colour, values, values ahead or None)."""
    width, height = 182 * mm, 62 * mm
    d = Drawing(width, height)
    plot = LinePlot()
    plot.x, plot.y, plot.width, plot.height = 16 * mm, 12 * mm, width - 20 * mm, height - 22 * mm
    points = len(labels) + len(future)
    rows, styles = [], []
    for name, colour, values, ahead in series:
        rows.append([(i, v) for i, v in enumerate(values)])
        styles.append((colour, None))
        if ahead:
            n = len(values) - 1
            rows.append([(n + i, v) for i, v in enumerate([values[-1]] + list(ahead))])
            styles.append((colour, (3, 3)))
    plot.data = rows
    for i, (colour, dash) in enumerate(styles):
        plot.lines[i].strokeColor = colour
        plot.lines[i].strokeWidth = 1.8
        if dash:
            plot.lines[i].strokeDashArray = dash
    every = [v for row in rows for _, v in row] + [0]
    plot.yValueAxis.valueMin = min(every)
    plot.yValueAxis.valueMax = max(every) * 1.08 or 1
    plot.yValueAxis.labelTextFormat = short
    plot.yValueAxis.labels.fontSize = 7
    plot.yValueAxis.labels.fillColor = MUTED
    plot.yValueAxis.strokeColor = LINE
    plot.yValueAxis.visibleGrid = True
    plot.yValueAxis.gridStrokeColor = colors.HexColor("#ECE8E1")
    plot.xValueAxis.valueMin, plot.xValueAxis.valueMax = 0, max(points - 1, 1)
    names = list(labels) + list(future)
    gap = max(1, round(points / 7))
    plot.xValueAxis.valueSteps = [i for i in range(points) if i % gap == 0 or i == points - 1]
    plot.xValueAxis.labelTextFormat = lambda v: names[int(v)] if 0 <= int(v) < len(names) else ""
    plot.xValueAxis.labels.fontSize = 7
    plot.xValueAxis.labels.fillColor = MUTED
    plot.xValueAxis.strokeColor = LINE
    d.add(plot)
    legend = Legend()
    legend.x, legend.y = 16 * mm, height - 3 * mm
    legend.alignment = "right"
    legend.columnMaximum = 1
    legend.fontName, legend.fontSize = "Helvetica", 7.5
    legend.dx, legend.dy, legend.deltax, legend.autoXPadding = 10, 3, 0, 16
    legend.colorNamePairs = [(colour, name) for name, colour, _, _ in series]
    if future:
        legend.colorNamePairs.append((colors.HexColor("#B7BDC9"), tr("Dashed line: estimate", lang)))
    d.add(legend)
    d.add(String(width, 2, "", fontSize=1))
    return d


def _pdf(shop, data, lang):
    title = _title(data["months"], lang)
    span = _span(data, lang)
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

    nx, tot = data["next"], data["totals"]
    change = round(data["change"] * 100)
    cards = [
        [tr("Profit next month, estimated", lang), tr("Sales next month, estimated", lang), tr("Sales trend", lang), tr("Profit in this period", lang)],
        [money(nx["net_profit"]) if data["enough"] else "...", money(nx["net"]) if data["enough"] else "...",
         f"{'+' if change > 0 else ''}{change}% {tr('a month', lang)}", money(tot["net_profit"])],
        [f"{tr('Likely between', lang)} {money(nx['low'])} {tr('and', lang)} {money(nx['high'])}" if data["enough"] else tr("Not enough history yet", lang),
         f"{tr('Expenses', lang)} {money(nx['expenses'])}", "", f"{tr('Margin', lang)} {tot['margin'] * 100:.1f}%"],
    ]
    key = Table(cards, colWidths=[45 * mm] * 4)
    key.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, 0), "Helvetica", 7.5), ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
        ("FONT", (0, 1), (-1, 1), "Helvetica-Bold", 14), ("TEXTCOLOR", (0, 1), (-1, 1), NAVY),
        ("FONT", (0, 2), (-1, 2), "Helvetica", 7), ("TEXTCOLOR", (0, 2), (-1, 2), MUTED),
        ("BACKGROUND", (0, 0), (-1, -1), TINT), ("BOX", (0, 0), (-1, -1), 0.4, LINE), ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.white),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story = [key, Spacer(1, 4)]

    story.append(Paragraph(tr("What to do next month", lang), H))
    tips = [[Paragraph(f"<b>{i}</b>", TIP), Paragraph(a["text"], TIP)] for i, a in enumerate(data["advice"], start=1)] or \
           [["", Paragraph(tr("Nothing stands out. Keep doing what you are doing.", lang), TIP)]]
    advice = Table(tips, colWidths=[8 * mm, 174 * mm])
    advice.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -2), 0.4, LINE),
                                ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("TEXTCOLOR", (0, 0), (0, -1), RED)]))
    story.append(advice)

    s, a = data["series"], data["ahead"]
    story.append(KeepTogether([Paragraph(tr("Sales and profit", lang), H), _chart(data["labels"], data["future"], [
        (tr("Net sales", lang), NAVY, s["net"], a["net"]), (tr("Gross profit", lang), GREEN, s["gross_profit"], a["gross_profit"]),
        (tr("Net profit", lang), BLUE, s["net_profit"], a["net_profit"])], lang, "")]))
    story.append(KeepTogether([Paragraph(tr("Profit and expenses", lang), H), _chart(data["labels"], data["future"], [
        (tr("Gross profit", lang), GREEN, s["gross_profit"], a["gross_profit"]), (tr("Expenses", lang), RED, s["expenses"], a["expenses"])], lang, "")]))
    if data["lines"]:
        palette = [NAVY, RED, GREEN, AMBER]
        story.append(KeepTogether([Paragraph(tr("Profit from your best products", lang), H), _chart(data["labels"], [], [
            (line["name"], palette[i % 4], line["values"], None) for i, line in enumerate(data["lines"])], lang, "")]))

    if data["products"]:
        story.append(Paragraph(tr("Products that make you money", lang), H))
        rows = [[tr("Product", lang), tr("Profit", lang), tr("Margin", lang), tr("Sells a week", lang), tr("Stock lasts", lang)]]
        for p in data["products"][:15]:
            rows.append([p["name"], money(p["profit"]), f"{p['margin'] * 100:.1f}%", f"{estimates._qty(p['per_week'])} {tr(p['unit'], lang)}", _lasts(p, lang)])
        story.append(_grid(rows, [70 * mm, 30 * mm, 22 * mm, 32 * mm, 28 * mm]))

    story += [Spacer(1, 8), Paragraph(tr("Estimates follow your past records. They are a guide, not a promise.", lang), P),
              Paragraph(tr("How the estimate is made: a straight line through your sales for the chosen months, softened toward the last three steps. The range shows how much your results usually move.", lang), P)]
    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=38 * mm, bottomMargin=18 * mm,
                            title=f"Lejja {title}", author="Lejja")
    doc.build(story, onFirstPage=band, onLaterPages=band)
    return out.getvalue()


def _lasts(p, lang):
    if p["cover"] is None:
        return tr("Not selling", lang)
    if p["cover"] <= 0:
        return tr("Run out", lang)
    return f"{p['cover']} {tr('days', lang)}"


# Excel

def _excel(shop, data, lang):
    title = _title(data["months"], lang)
    sub = _span(data, lang)
    book = Workbook()

    ws = book.active
    ws.title = tr("Advice", lang)[:31]
    _band(ws, title, sub, 4, shop, lang)
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 20
    ws.column_dimensions["C"].width = 4
    ws.column_dimensions["D"].width = 90
    nx, tot = data["next"], data["totals"]
    facts = [
        ("Profit next month, estimated", nx["net_profit"] if data["enough"] else None, NUM),
        ("Lowest likely", nx["low"] if data["enough"] else None, NUM),
        ("Highest likely", nx["high"] if data["enough"] else None, NUM),
        ("Sales next month, estimated", nx["net"] if data["enough"] else None, NUM),
        ("Expenses next month, estimated", nx["expenses"] if data["enough"] else None, NUM),
        ("Sales trend, a month", data["change"], PCT),
        ("Profit in this period", tot["net_profit"], NUM),
        ("Margin", tot["margin"], PCT),
        ("Customers owe", data["owing"], NUM),
    ]
    _put(ws, 5, 1, tr("Key figures", lang), bold=True, size=11)
    for i, (label, value, fmt) in enumerate(facts, start=6):
        _put(ws, i, 1, tr(label, lang))
        _put(ws, i, 2, value if value is not None else tr("Not enough history yet", lang), fmt if value is not None else None, color="0000FF", bold=i == 6)
    _put(ws, 5, 4, tr("What to do next month", lang), bold=True, size=11)
    for i, a in enumerate(data["advice"], start=6):
        _put(ws, i, 3, i - 5, bold=True, color="C8102E")
        cell = _put(ws, i, 4, a["text"])
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[i].height = 30
    note = _put(ws, 17, 1, tr("Estimates follow your past records. They are a guide, not a promise.", lang), color="5E6472", size=9)
    note.alignment = Alignment(wrap_text=False)

    # Trend table with line charts beside it.
    tw = book.create_sheet(tr("Trends", lang)[:31])
    _band(tw, title, sub, 6, shop, lang)
    head = [tr("Period", lang), tr("Net sales", lang), tr("Gross profit", lang), tr("Expenses", lang), tr("Net profit", lang), tr("Estimate", lang)]
    s, a = data["series"], data["ahead"]
    rows = [[label, s["net"][i], s["gross_profit"][i], s["expenses"][i], "=C{r}-D{r}", ""] for i, label in enumerate(data["labels"])]
    rows += [[label, a["net"][i] if a["net"] else 0, a["gross_profit"][i] if a["gross_profit"] else 0, a["expenses"][i] if a["expenses"] else 0, "=C{r}-D{r}",
              tr("Estimate", lang)] for i, label in enumerate(data["future"]) if a["net"]]
    total = _table(tw, "Trends", 5, head, rows, [16, 16, 16, 16, 16, 12], ["text", NUM, NUM, NUM, NUM, "text"], [], lang)
    tw.cell(row=total, column=1).value = None
    last = 5 + len(rows)
    for cols, anchor, name in (((2, 3, 5), "H5", "Sales and profit"), ((3, 4), "H22", "Profit and expenses")):
        chart = LineChart()
        chart.title = tr(name, lang)
        chart.height, chart.width = 8, 17
        chart.y_axis.number_format = "#,##0"
        chart.y_axis.majorGridlines = None
        for c in cols:
            ref = Reference(tw, min_col=c, min_row=5, max_row=last)
            chart.add_data(ref, titles_from_data=True)
        chart.set_categories(Reference(tw, min_col=1, min_row=6, max_row=last))
        colours = {2: "0B1630", 3: "16794A", 4: "C8102E", 5: "4F6BD8"}
        for series, c in zip(chart.series, cols):
            series.graphicalProperties.line.solidFill = colours[c]
            series.graphicalProperties.line.width = 22000
            series.smooth = False
        chart.x_axis.delete = False
        chart.y_axis.delete = False
        chart.legend.position = "b"
        chart.legend.overlay = False
        chart.title.overlay = False
        chart.roundedCorners = False
        tw.add_chart(chart, anchor)

    # Products.
    pw = book.create_sheet(tr("Products", lang)[:31])
    _band(pw, title, sub, 7, shop, lang)
    head = [tr("Product", lang), tr("Sales", lang), tr("Profit", lang), tr("Margin", lang), tr("Sells a week", lang), tr("Unit", lang), tr("Stock lasts (days)", lang)]
    rows = [[p["name"], p["amount"], p["profit"], "=IF(B{r}=0,0,C{r}/B{r})", round(p["per_week"], 1), tr(p["unit"], lang),
             p["cover"] if p["cover"] is not None else tr("Not selling", lang)] for p in data["products"]]
    _table(pw, "Products", 5, head, rows, [30, 14, 14, 10, 14, 12, 16], ["text", NUM, NUM, PCT, "0.0", "text", "text"], [2, 3], lang)
    if data["lines"]:
        lw = book.create_sheet(tr("Best products", lang)[:31])
        _band(lw, title, sub, 1 + len(data["lines"]), shop, lang)
        head = [tr("Period", lang)] + [line["name"] for line in data["lines"]]
        rows = [[label] + [line["values"][i] for line in data["lines"]] for i, label in enumerate(data["labels"])]
        total = _table(lw, "BestProducts", 5, head, rows, [16] + [18] * len(data["lines"]), ["text"] + [NUM] * len(data["lines"]), [], lang)
        lw.cell(row=total, column=1).value = None
        chart = LineChart()
        chart.title = tr("Profit from your best products", lang)
        chart.height, chart.width = 8, 17
        chart.y_axis.number_format = "#,##0"
        chart.y_axis.majorGridlines = None
        last = 5 + len(rows)
        for c in range(2, 2 + len(data["lines"])):
            chart.add_data(Reference(lw, min_col=c, min_row=5, max_row=last), titles_from_data=True)
        chart.set_categories(Reference(lw, min_col=1, min_row=6, max_row=last))
        for series, colour in zip(chart.series, ("0B1630", "C8102E", "16794A", "9A5B00")):
            series.graphicalProperties.line.solidFill = colour
            series.graphicalProperties.line.width = 22000
        chart.x_axis.delete = False
        chart.y_axis.delete = False
        chart.legend.position = "b"
        chart.legend.overlay = False
        chart.title.overlay = False
        chart.roundedCorners = False
        lw.add_chart(chart, f"{get_column_letter(len(data['lines']) + 3)}5")

    logo = settings.BASE_DIR / "static" / "img" / "lejja-mark.png"
    if logo.exists():
        for sheet in book.worksheets:
            image = XLImage(str(logo))
            image.width = image.height = 34
            sheet.add_image(image, f"{get_column_letter(sheet.max_column if sheet.max_column > 3 else 4)}1")
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
