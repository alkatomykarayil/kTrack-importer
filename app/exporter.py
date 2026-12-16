"""Sorted Excel export: nearest due date first (overdue on top), no-date rows last and clearly marked."""
from datetime import date
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

RED, AMBER, ORANGE, HEAD = (PatternFill("solid", fgColor=c) for c in ("F8CBAD", "FFE699", "F4B183", "D9E1F2"))


def sort_records(records):
    return sorted(records, key=lambda r: (r["next_inspection_date"] is None,
                                          r["next_inspection_date"] or date.max, r["serial_number"] or ""))


def build_workbook(records, labels, lang, desc_map=None, today=None) -> bytes:
    today = today or date.today()
    H = labels["headers"]
    cols = ["serial_number", "description"] + (["description_original"] if desc_map else []) + [
        "category", "site", "emirate", "last_inspection_date", "next_inspection_date", "days_to_due",
        "interval_months", "rule_id", "rule_source", "status", "flags"]
    wb = Workbook()
    ws = wb.active
    ws.title = H.get("sheet_name", "Register")[:31]
    ws.sheet_view.rightToLeft = lang.rtl
    side = "right" if lang.rtl else "left"
    ws.append([H[c] for c in cols])
    for cell in ws[1]:
        cell.font, cell.fill = Font(bold=True, name="Arial"), HEAD
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for r in sort_records(records):
        nxt = r["next_inspection_date"]
        desc = r["description"]
        vals = {
            "serial_number": r["serial_number"],                                   # never translated
            "description": (desc_map or {}).get(desc, desc),
            "description_original": desc,
            "category": labels["categories"].get(r["category"], r["category"]),
            "site": r["site"],
            "emirate": labels["emirates"].get(r["emirate"], r["emirate"] or ""),
            "last_inspection_date": r["last_inspection_date"],                      # real date cells
            "next_inspection_date": nxt if nxt else H["marker"],
            "days_to_due": (nxt - today).days if nxt else None,
            "interval_months": r["interval_months"],
            "rule_id": r["rule_id"], "rule_source": r["rule_source"],
            "status": labels["statuses"].get(r["status"], r["status"]),
            "flags": ", ".join(r["flags"]),
        }
        ws.append([vals[c] for c in cols])
        row = ws.max_row
        for c in ("last_inspection_date", "next_inspection_date"):
            cell = ws.cell(row, cols.index(c) + 1)
            if isinstance(cell.value, date):
                cell.number_format = "yyyy-mm-dd"
        fill = ORANGE if not nxt else RED if nxt < today else AMBER if (nxt - today).days <= 30 else None
        if fill:
            for cell in ws[row]:
                cell.fill = fill
        for cell in ws[row]:
            cell.alignment = Alignment(horizontal=side, vertical="top", wrap_text=True)

    for i, c in enumerate(cols, 1):
        width = 48 if c == "rule_source" else 26 if c in ("description", "description_original", "next_inspection_date") else 16
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
