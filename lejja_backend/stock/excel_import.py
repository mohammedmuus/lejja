"""
Products from an Excel file: a template to fill in, and reading it back. Rows go through
the same product record the phone sends, so the rules are the same everywhere.
"""
import io
import uuid
from decimal import Decimal, InvalidOperation

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from lejja.i18n import tr

COLUMNS = [
    ("Name", 28, "Rice, Soda 500ml, Bar soap"),
    ("Category", 16, "Food, Drinks, Household"),
    ("Sold as", 12, "piece, pack or weight"),
    ("Unit", 10, "piece, kg, litre, bottle"),
    ("Pack name", 12, "carton, crate (packs only)"),
    ("Pack size", 10, "Units in one pack"),
    ("Buy price", 12, "Per pack for packs, else per unit"),
    ("Retail price", 12, "Per unit"),
    ("Wholesale price", 14, "Per pack for packs, else per unit"),
    ("Packs in stock", 13, "Sealed packs now"),
    ("Units in stock", 13, "Loose units or kg now"),
]
MAX_ROWS = 1000
NAVY = "0B1630"


def template(lang="en"):
    wb = Workbook()
    ws = wb.active
    ws.title = tr("Products", lang)[:31]
    for i, (name, width, _) in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=i, value=tr(name, lang))
        cell.font = Font(name="Arial", bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=NAVY)
        cell.alignment = Alignment(vertical="center")
        ws.column_dimensions[cell.column_letter].width = width
    examples = [
        ["Rice", "Food", "weight", "kg", "", 1, 2400, 2800, 2700, 0, 50],
        ["Soda 500ml", "Drinks", "pack", "bottle", "crate", 24, 14400, 1000, 16000, 5, 6],
        ["Bar soap", "Household", "pack", "bar", "carton", 24, 26400, 1300, 28800, 3, 10],
    ]
    for r, row in enumerate(examples, start=2):
        for c, value in enumerate(row, start=1):
            ws.cell(row=r, column=c, value=value).font = Font(name="Arial", color="5A6170")
    kinds = DataValidation(type="list", formula1='"piece,pack,weight"', allow_blank=True)
    ws.add_data_validation(kinds)
    kinds.add(f"C2:C{MAX_ROWS + 1}")
    ws.freeze_panes = "A2"
    notes = wb.create_sheet(tr("How to fill it", lang)[:31])
    notes.column_dimensions["A"].width = 22
    notes.column_dimensions["B"].width = 60
    notes.append([tr("Column", lang), tr("What to write", lang)])
    for cell in notes[1]:
        cell.font = Font(name="Arial", bold=True)
    for name, _, help_text in COLUMNS:
        notes.append([tr(name, lang), tr(help_text, lang)])
    notes.append([])
    notes.append([tr("Keep the first row as it is. Replace the three grey example rows with your own products.", lang)])
    notes.append([tr("Prices are whole shillings with no commas. Up to 1,000 rows.", lang)])
    for row in notes.iter_rows(min_row=2):
        for cell in row:
            cell.font = Font(name="Arial")
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _num(value, default="0"):
    try:
        return Decimal(str(value).replace(",", "").strip() or default)
    except (InvalidOperation, ValueError):
        return None


def read(upload):
    """Returns (records, problems). Each record is ready for the product op."""
    try:
        wb = load_workbook(upload, read_only=True, data_only=True)
    except Exception:  # noqa: BLE001 - any broken file gets the same answer
        return [], ["This file could not be read. Save it as .xlsx from Excel and try again."]
    ws = wb.worksheets[0]
    records, problems = [], []
    for n, row in enumerate(ws.iter_rows(min_row=2, max_row=MAX_ROWS + 1, values_only=True), start=2):
        cells = list(row) + [None] * (len(COLUMNS) - len(row))
        name = str(cells[0] or "").strip()[:120]
        if not name:
            continue
        kind = str(cells[2] or "piece").strip().lower()
        kind = kind if kind in ("piece", "pack", "weight") else "piece"
        numbers = [_num(v) for v in cells[5:11]]
        if any(v is None or v < 0 for v in numbers):
            problems.append(f"Row {n}: {name}")
            continue
        size, buy, retail, wholesale, packs, units = numbers
        if kind == "pack" and size <= 0:
            problems.append(f"Row {n}: {name}")
            continue
        records.append({
            "id": str(uuid.uuid4()), "name": name, "category": str(cells[1] or "").strip()[:60], "kind": kind,
            "unit_name": str(cells[3] or "piece").strip()[:20] or "piece", "pack_name": str(cells[4] or "").strip()[:20] if kind == "pack" else "",
            "pack_size": str(size if kind == "pack" else 1), "buy_price": int(buy), "retail_price": int(retail), "wholesale_price": int(wholesale),
            "sealed": int(packs) if kind == "pack" else 0, "loose": str(units),
        })
    wb.close()
    return records, problems
