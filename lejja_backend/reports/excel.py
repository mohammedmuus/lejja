"""Branded Excel reports: a navy title band, filters on every table and totals that follow the filters."""
import io

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from django.conf import settings
from lejja.i18n import tr, tr_date

from . import figures

NAVY, RED, INK, LINE, TINT = "0B1630", "C8102E", "141A26", "D9D4CA", "EEF1F7"
BLUE, GREEN = "0000FF", "008000"
NUM = '#,##0;(#,##0);"-"'
PCT = '0.0%;(0.0%);"-"'
QTY = '#,##0.###'
HEAD = PatternFill("solid", fgColor=NAVY)
TINTED = PatternFill("solid", fgColor=TINT)
THIN = Side(style="thin", color=LINE)


def _font(color=INK, bold=False, size=10, italic=False):
    return Font(name="Arial", size=size, color=color, bold=bold, italic=italic)


def _put(ws, r, c, value, fmt=None, color=INK, bold=False, fill=None, align=None, size=10):
    cell = ws.cell(row=r, column=c, value=value)
    cell.font = _font(color, bold, size)
    if fmt:
        cell.number_format = fmt
    if fill:
        cell.fill = fill
    if align:
        cell.alignment = Alignment(horizontal=align, vertical="center")
    return cell


def _band(ws, title, sub, cols, shop, lang):
    ws.sheet_view.showGridLines = False
    for r in (1, 2, 3):
        for c in range(1, cols + 1):
            ws.cell(row=r, column=c).fill = HEAD
    ws.row_dimensions[1].height = 26
    _put(ws, 1, 1, f"Lejja  |  {title}", color="FFFFFF", bold=True, size=14, fill=HEAD)
    _put(ws, 2, 1, sub, color="C9D0DE", size=9, fill=HEAD)
    made = tr_date(timezone.localtime().strftime("%d %b %Y, %H:%M"), lang)
    _put(ws, 3, 1, f"{shop.name}{', ' + shop.area if shop.area else ''}. {tr('Prepared', lang)} {made}.", color="C9D0DE", size=8, fill=HEAD)
    for c in range(1, cols + 1):
        ws.cell(row=3, column=c).border = Border(bottom=Side(style="medium", color=RED))


def _table(ws, name, top, headers, rows, widths, fmts, sum_cols, lang):
    """Header, rows, a SUBTOTAL total row and an Excel table with filters. Returns the total row number."""
    for i, h in enumerate(headers, start=1):
        cell = _put(ws, top, i, h, color="FFFFFF", bold=True, size=9, fill=HEAD)
        cell.alignment = Alignment(horizontal="right" if fmts[i - 1] in (NUM, PCT, QTY) else "left", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = widths[i - 1]
    ws.row_dimensions[top].height = 30
    for j, row in enumerate(rows):
        r = top + 1 + j
        for i, value in enumerate(row, start=1):
            if isinstance(value, str) and "{r}" in value:
                value = value.replace("{r}", str(r))
            fmt = fmts[i - 1]
            color = INK if isinstance(value, str) and value.startswith("=") else BLUE if fmt in (NUM, QTY) else INK
            cell = _put(ws, r, i, value, fmt if fmt not in ("text", "date") else ("d mmm yyyy" if fmt == "date" else None), color=color)
            cell.border = Border(bottom=THIN)
            if j % 2:
                cell.fill = TINTED
    last = top + max(len(rows), 1)
    total = last + 1
    _put(ws, total, 1, tr("Total", lang), bold=True)
    for i in sum_cols:
        col = get_column_letter(i)
        cell = _put(ws, total, i, f"=SUBTOTAL(109,{col}{top + 1}:{col}{last})", NUM, bold=True)
        cell.border = Border(top=Side(style="medium", color=NAVY))
    if rows:
        ref = f"A{top}:{get_column_letter(len(headers))}{last}"
        tab = Table(displayName=name, ref=ref)
        tab.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False)
        ws.add_table(tab)
    ws.freeze_panes = ws.cell(row=top + 1, column=1)
    return total


TITLES = {"summary": "Summary report", "retail": "Retail report", "wholesale": "Wholesale report", "combined": "Combined report"}


def build(shop, kind, day_from, day_to, lang="en"):
    channel = kind if kind in ("retail", "wholesale") else "all"
    title = tr(TITLES.get(kind, "Summary report"), lang)
    span = tr_date(f"{day_from:%d %b %Y} - {day_to:%d %b %Y}".replace(" - ", " to "), lang).replace(" to ", f" {tr('to', lang)} ")
    sub = f"{span}. {tr('All amounts in Tanzanian shillings.', lang)}"
    book = Workbook()

    # Daily overview first, so the summary can link to its totals.
    overview = book.active
    overview.title = tr("Daily overview", lang)[:31]
    daily = figures.daily(shop, day_from, day_to, channel)
    _band(overview, title, sub, 12, shop, lang)
    head = [tr(h, lang) for h in ("Date", "Number of sales", "Sales", "Discounts", "Net sales", "Cost of goods", "Gross profit", "Margin", "Cash", "M-Pesa", "Bank", "On credit")]
    rows = [[d["day"], d["n"], d["gross"], d["disc"], d["net"], d["cost"], "=E{r}-F{r}", "=IF(E{r}=0,0,G{r}/E{r})", d["cash"], d["mpesa"], d["bank"], d["credit"]] for d in daily]
    fmts = ["date", NUM, NUM, NUM, NUM, NUM, NUM, PCT, NUM, NUM, NUM, NUM]
    total_row = _table(overview, "Daily", 5, head, rows, [14, 11, 13, 12, 13, 13, 13, 9, 12, 12, 11, 12], fmts, [2, 3, 4, 5, 6, 7, 9, 10, 11, 12], lang)
    _put(overview, total_row, 8, f"=IF(E{total_row}=0,0,G{total_row}/E{total_row})", PCT, bold=True)
    link = f"'{overview.title}'!"

    summary_ws = book.create_sheet(tr("Summary", lang)[:31], 0)
    data = figures.summary(shop, day_from, day_to, channel)
    _band(summary_ws, title, sub, 4, shop, lang)
    summary_ws.column_dimensions["A"].width = 34
    summary_ws.column_dimensions["B"].width = 18
    _put(summary_ws, 5, 1, tr("Profit and loss", lang), bold=True, size=12)
    lines = [
        ("Sales", f"={link}C{total_row}"), ("Discounts", f"=-{link}D{total_row}"), ("Net sales", "=B6+B7"),
        ("Cost of goods", f"=-{link}F{total_row}"), ("Gross profit", "=B8+B9"), ("Margin", "=IF(B8=0,0,B10/B8)"),
        ("Operating expenses", -data["expenses"]), ("Net profit", "=B10+B12"),
    ]
    for i, (label, value) in enumerate(lines, start=6):
        strong = label in ("Net sales", "Gross profit", "Net profit")
        _put(summary_ws, i, 1, tr(label, lang), bold=strong)
        color = GREEN if isinstance(value, str) and "!" in value else BLUE if not isinstance(value, str) else INK
        cell = _put(summary_ws, i, 2, value, PCT if label == "Margin" else NUM, color=color, bold=strong)
        if strong:
            cell.border = Border(top=THIN)
    _put(summary_ws, 15, 1, tr("How customers paid", lang), bold=True, size=12)
    for i, (label, col) in enumerate((("Cash", "I"), ("M-Pesa", "J"), ("Bank", "K"), ("On credit", "L")), start=16):
        _put(summary_ws, i, 1, tr(label, lang))
        _put(summary_ws, i, 2, f"={link}{col}{total_row}", NUM, color=GREEN)
    _put(summary_ws, 21, 1, tr("Number of sales", lang))
    _put(summary_ws, 21, 2, f"={link}B{total_row}", NUM, color=GREEN)
    _put(summary_ws, 22, 1, tr("Average sale", lang))
    _put(summary_ws, 22, 2, "=IF(B21=0,0,B8/B21)", NUM)
    _put(summary_ws, 23, 1, tr("Debts paid back", lang))
    _put(summary_ws, 23, 2, data["collected"], NUM, color=BLUE)
    if data["expense_categories"]:
        _put(summary_ws, 25, 1, tr("Operating expenses", lang), bold=True, size=12)
        for i, row in enumerate(data["expense_categories"], start=26):
            _put(summary_ws, i, 1, tr(row["category__name"], lang))
            _put(summary_ws, i, 2, row["s"], NUM, color=BLUE)

    close_ws = book.create_sheet(tr("Daily close", lang)[:31])
    _band(close_ws, title, sub, 8, shop, lang)
    head = [tr(h, lang) for h in ("Date", "Cash sales", "Debts paid in cash", "Paid out of drawer", "Expected cash", "Counted cash", "Difference", "Status")]
    rows = []
    for d in daily:
        c = d["close"]
        if c is None:
            continue
        rows.append([d["day"], c.cash_sales, c.collected, c.paid_out, c.expected, c.counted, "=F{r}-E{r}", f'=IF(ABS(G{{r}})>=2000,"{tr("Check", lang)}","{tr("Balanced", lang)}")'])
    _table(close_ws, "Close", 5, head, rows, [14, 13, 16, 16, 14, 14, 12, 11], ["date", NUM, NUM, NUM, NUM, NUM, NUM, "text"], [2, 3, 4, 5, 6, 7], lang)

    products_ws = book.create_sheet(tr("Products sold", lang)[:31])
    _band(products_ws, title, sub, 8, shop, lang)
    head = [tr(h, lang) for h in ("Date", "Product", "Unit", "Qty", "Price", "Sales value", "Cost of goods", "Gross profit")]
    rows = [[p["day"], p["name"], tr(p["unit"], lang), float(p["qty"]), p["price"], p["amount"], p["cost"], "=F{r}-G{r}"] for p in figures.products_sold(shop, day_from, day_to, channel)]
    _table(products_ws, "Products", 5, head, rows, [14, 30, 11, 9, 11, 13, 13, 13], ["date", "text", "text", QTY, NUM, NUM, NUM, NUM], [6, 7, 8], lang)

    customers_ws = book.create_sheet(tr("Customers", lang)[:31])
    _band(customers_ws, title, sub, 5, shop, lang)
    head = [tr(h, lang) for h in ("Customer", "Phone", "Owes", "Days owed", "Credit limit")]
    rows = [[c["name"], c["phone"], c["owed"], c["days"], c["limit"]] for c in figures.customers(shop)]
    _table(customers_ws, "Customers", 5, head, rows, [28, 16, 14, 11, 14], ["text", "text", NUM, NUM, NUM], [3], lang)

    notes = book.create_sheet(tr("Notes", lang)[:31])
    _band(notes, title, sub, 2, shop, lang)
    notes.column_dimensions["A"].width = 22
    notes.column_dimensions["B"].width = 100
    for i, (label, text) in enumerate((
        ("Filters", "Every table has filters. Totals use SUBTOTAL, so they add up only the rows you can see."),
        ("Colours", "Blue text: recorded in Lejja. Black text: formulas. Green text: links to another sheet."),
        ("Cost of goods", "Average buying price of each product at the time of sale."),
        ("Daily close", "Expected cash is cash sales plus debts paid in cash, less money paid out of the drawer. Differences of 2,000 or more are marked Check."),
        ("Voids", "Voided sales and expenses are left out. They stay in the shop's history with the reason."),
    ), start=5):
        _put(notes, i, 1, tr(label, lang), bold=True)
        cell = _put(notes, i, 2, tr(text, lang))
        cell.alignment = Alignment(wrap_text=True, vertical="top")

    logo = settings.BASE_DIR / "static" / "img" / "lejja-mark.png"
    if logo.exists():
        for ws in book.worksheets:
            image = XLImage(str(logo))
            image.width = image.height = 34
            ws.add_image(image, f"{get_column_letter(ws.max_column if ws.max_column > 3 else 4)}1")
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
