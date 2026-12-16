"""Reads messy Excel registers: finds the real header row, parses dates/intervals/emirates."""
import re
from datetime import date, datetime
import pandas as pd

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
ROW_COL = "__row__"   # original Excel row number, kept for traceability


def _is_text(v) -> bool:
    return isinstance(v, str) and v.strip() != "" and not re.fullmatch(r"[\d\s./\-:]+", v.strip())


def read_register(source) -> pd.DataFrame:
    """Return a DataFrame with the real header row applied and an __row__ column."""
    sheets = pd.read_excel(source, sheet_name=None, header=None, dtype=object)
    raw = next((df.dropna(how="all") for df in sheets.values() if not df.dropna(how="all").empty), None)
    if raw is None:
        raise ValueError("The workbook has no data.")
    head = raw.head(12)
    scores = {i: sum(_is_text(v) for v in row) for i, row in head.iterrows()}
    best = max(scores.values())
    header_idx = next(i for i, s in scores.items() if s >= max(3, 0.8 * best))
    names, seen = [], {}
    for i, v in enumerate(raw.loc[header_idx]):
        name = str(v).strip() if _is_text(v) else f"col_{i}"
        seen[name] = seen.get(name, 0) + 1
        names.append(name if seen[name] == 1 else f"{name}_{seen[name]}")
    body = raw.loc[raw.index > header_idx].copy()
    body.columns = names
    body[ROW_COL] = [int(i) + 1 for i in body.index]        # Excel rows are 1-based
    body = body.dropna(axis=1, how="all")
    return body.reset_index(drop=True)


DATE_FORMATS = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y",
                "%d-%m-%y", "%d-%b-%y", "%d-%b-%Y", "%d %b %Y", "%b %d %Y", "%b %d, %Y",
                "%d %B %Y", "%B %d %Y", "%B %d, %Y", "%d-%B-%Y"]


def parse_date(v):
    """-> (date | None, flag | None). Numeric dates are read DAY-first (UAE convention)."""
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None, None
    if isinstance(v, datetime):
        return v.date(), None
    if isinstance(v, date):
        return v, None
    if isinstance(v, (int, float)):
        if 20000 < v < 80000:                                   # Excel serial number
            return (pd.Timestamp("1899-12-30") + pd.Timedelta(days=int(v))).date(), None
        return None, "UNPARSEABLE_DATE"
    s = str(v).translate(AR_DIGITS).strip()
    if not s:
        return None, None
    flag = None
    m = re.fullmatch(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})", s)
    if m and int(m[1]) <= 12 and int(m[2]) <= 12 and m[1] != m[2]:
        flag = "AMBIGUOUS_DATE"                                  # could be DD/MM or MM/DD
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date(), flag
        except ValueError:
            continue
    return None, "UNPARSEABLE_DATE"


def parse_interval(v) -> int | None:
    """'6', '6 months', 'Annual', '1 year', 'semi-annual' -> months."""
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    if isinstance(v, (int, float)):
        return int(v) if float(v).is_integer() and v > 0 else None
    s = str(v).translate(AR_DIGITS).strip().lower()
    if re.search(r"semi|half|نصف", s):
        return 6
    if re.search(r"quarter|ربع", s):
        return 3
    m = re.search(r"(\d+)\s*(y|yr|year)", s)
    if m:
        return int(m[1]) * 12
    if re.search(r"annual|yearly|سنوي", s) and not re.search(r"\d", s):
        return 12
    m = re.search(r"\d+", s)
    return int(m[0]) if m else None


EMIRATES = {"abu_dhabi": ["abu dhabi", "abudhabi", "auh", "ابوظبي", "أبوظبي", "أبو ظبي"],
            "dubai": ["dubai", "dxb", "دبي"],
            "ras_al_khaimah": ["ras al khaimah", "ras al-khaimah", "rak", "r a k", "رأس الخيمة", "راس الخيمة"]}


def normalize_emirate(v) -> str | None:
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    s = re.sub(r"[-._]", " ", str(v).lower()).strip()
    for key, names in EMIRATES.items():
        if s in names or any(len(n) > 3 and n in s for n in names):
            return key
    return None
