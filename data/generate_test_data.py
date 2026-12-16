"""Creates 3 messy registers + gold_labels.csv (the answer key).
Gold intervals are hard-coded HERE on purpose (independent of rules/uae.yaml), and must be
re-checked by hand against your research before you trust the evaluation numbers."""
import calendar
import csv
import random
from datetime import date, datetime
from pathlib import Path
from openpyxl import Workbook

OUT = Path(__file__).resolve().parent
rng = random.Random(42)

TRUTH_INTERVAL = {"chain_block": 12, "lever_hoist": 12, "electric_hoist": 12, "wire_rope_sling": 6,
                  "chain_sling": 6, "web_sling": 6, "round_sling": 6, "shackle": 6, "hook": 6,
                  "pad_eye": 6, "man_basket": 6, "spreader_beam": 6}

DESCS = {
    "chain_block": ["Chain Block 2T", "Chain block 5 ton", "Chane Block 1T", "Hand chain hoist 3T", "CHAIN BLOCK 10T SWL 10T"],
    "lever_hoist": ["Lever Hoist 1.5T", "Lever block 0.75T", "Tirfor 3.2T"],
    "electric_hoist": ["Electric Hoist 2T", "Electric chain hoist 1T"],
    "wire_rope_sling": ["Wire Rope Sling 2T x 3m", "Wire sling 4T", "Wire rope sling 8t 5m"],
    "chain_sling": ["Chain Sling 4 leg 5T", "Chain sling 2 leg 3.15T"],
    "web_sling": ["Web Sling 3T 4m", "Webbing sling 2T", "Flat web sling 5T 6m", "Web slng 1T"],
    "round_sling": ["Round Sling 2T 3m", "Roundsling 4T", "Endless round sling 6T"],
    "shackle": ["Bow Shackle 4.75T", "Shakle 6.5T", "D shackle 2T", "Shackle 12T"],
    "hook": ["Swivel hook 5T", "Lifting hook 3T"],
    "pad_eye": ["Pad Eye 10T", "Padeye 5T", "Lifting lug 20T"],
    "man_basket": ["Man Basket 4 person", "Personnel basket 2P"],
    "spreader_beam": ["Spreader Beam 10T", "Lifting beam 20T"],
    "other_unknown": ["Lifting gear", "Misc item", "Sling 2T", "Item 14"],
}
ARABIC_DESCS = [("شاكل 6.5 طن", "shackle"), ("سلينج حزام 3 طن", "web_sling"), ("رافعة سلسلة 2 طن", "chain_block")]
CATS = [c for c in DESCS if c != "other_unknown"]
gold = []


def add_months(d, n):
    t = d.month - 1 + n
    y, m = d.year + t // 12, t % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def rand_date():
    return date(2025, 1, 1).fromordinal(date(2025, 1, 1).toordinal() + rng.randint(0, 690))


def fmt_date(d, styles):
    s = rng.choice(styles)
    if s == "cell":
        return datetime(d.year, d.month, d.day), "clean"
    if s == "dmy":
        return d.strftime("%d/%m/%Y"), ("ambiguous_date" if d.day <= 12 and d.day != d.month else "string_date")
    if s == "dmony":
        return f"{d.day}-{d.strftime('%b-%y')}", "string_date"
    return f"{d.strftime('%b')} {d.day} {d.year}", "string_date"


def pick_item():
    if rng.random() < 0.12:
        return rng.choice(DESCS["other_unknown"]), "other_unknown"
    c = rng.choice(CATS)
    return rng.choice(DESCS[c]), c


def build(fname, title_rows, headers, n, prefix, styles, emirates=None, wrong_interval=0.2,
          blank_dates=0, arabic=False, dups=2):
    wb = Workbook()
    ws = wb.active
    for t in title_rows:
        ws.append([t])
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
    ws.append(headers)
    made = []
    for i in range(1, n + 1):
        if i > 6 and dups and rng.random() < dups / n * 2 and made:
            rec = dict(rng.choice(made)); rec["trap"] = "duplicate"            # exact duplicate row
        else:
            if arabic and rng.random() < 0.25:
                desc, cat = rng.choice(ARABIC_DESCS); trap = "arabic_text"
            else:
                desc, cat = pick_item()
                typos = ("Chane", "Shakle", "slng", "Roundsling", "Padeye")
                trap = "typo" if any(t in desc for t in typos) else "clean"
                if cat == "other_unknown":
                    trap = "unknown_item"
            serial = f"{prefix}-{i:03d}" + (" " if rng.random() < 0.1 else "")
            last = rand_date()
            true_i = TRUTH_INTERVAL.get(cat)
            sheet_i = true_i
            if true_i and rng.random() < wrong_interval:
                sheet_i = 12 if true_i == 6 else 6; trap = "wrong_interval"
            dval, dtrap = fmt_date(last, styles)
            if trap in ("clean", "typo") and dtrap != "clean":
                trap = dtrap
            if i % 11 == 0 and blank_dates > 0:
                dval, trap, last = None, "blank_date", None
                blank_dates -= 1
            rec = {"serial": serial, "desc": desc, "cat": cat, "last": last, "dval": dval, "sheet_i": sheet_i,
                   "trap": trap, "site": rng.choice(["Mussafah Yard", "Jebel Ali Port", "RAK Marine", "ICAD 3", "Hamriyah"])}
        made.append(rec)
        nxt_sheet = add_months(rec["last"], rec["sheet_i"]) if rec["last"] and rec["sheet_i"] else None
        ws.append(row_for(fname, rec, nxt_sheet, emirates))
        true_i = TRUTH_INTERVAL.get(rec["cat"])
        exp = add_months(rec["last"], true_i) if (rec["last"] and true_i) else None
        gold.append([fname, ws.max_row, rec["serial"].strip(), rec["cat"], exp.isoformat() if exp else "", rec["trap"]])
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, datetime):
                c.number_format = "dd/mm/yyyy"
    wb.save(OUT / fname)


def row_for(fname, rec, nxt, emirates):
    nxt_v = datetime(nxt.year, nxt.month, nxt.day) if nxt else None
    iv = rec["sheet_i"]
    if fname.startswith("register_abudhabi"):
        return [rec["serial"], rec["desc"], rec["site"], rec["dval"], nxt_v,
                rng.choice([f"{iv}", f"{iv} months", "Annual" if iv == 12 else f"{iv}"]) if iv else None, rng.choice(["", "OK", "tag red", None])]
    if fname.startswith("register_dubai"):
        return [rec["serial"], rec["desc"], rec["site"], rng.choice(emirates), rec["dval"], nxt_v,
                f"{iv} months" if iv else None, rng.choice(["", "see cert", None]), rng.choice(["Green", "Red", None])]
    return [rec["serial"], rec["desc"], rec["site"], rec["dval"], iv]


if __name__ == "__main__":
    build("register_abudhabi.xlsx", ["Gulf Lifting Inspections - Abu Dhabi register 2026", ""],
          ["S/N", "Equipment Description", "Location", "Last Insp.", "Next Insp.", "Interval (months)", "Remarks"],
          28, "GLI-AUH", ["cell", "dmy", "dmony"], wrong_interval=0.2)
    build("register_dubai.xlsx", ["Dubai lifting gear list"],
          ["Serial Number", "Item", "Site", "Emirate", "Date of Last Examination", "Examination Due", "Frequency", "Notes", "Colour code"],
          25, "DXB-LG", ["cell", "mdy", "dmy"], emirates=["Dubai", "DXB", "dubai"], wrong_interval=0.15, blank_dates=2)
    build("register_rak.xlsx", ["سجل رأس الخيمة"],
          ["الرقم التسلسلي", "الوصف", "الموقع", "تاريخ آخر فحص", "المدة (شهر)"],
          22, "RAK", ["cell", "dmony", "dmy"], arabic=True, wrong_interval=0.15)
    with open(OUT / "gold_labels.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["source_file", "source_row", "serial_number", "expected_category", "expected_next_date", "trap"])
        w.writerows(gold)
    print(f"Wrote 3 registers and gold_labels.csv ({len(gold)} labelled rows)")
