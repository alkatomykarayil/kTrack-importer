"""Glue: read -> map -> classify (AI) -> rules (code) -> row status. Nothing is saved here."""
import json
import re
from datetime import date
import pandas as pd
from . import config
from .llm_mapper import classify_items, map_columns
from .reader import ROW_COL, normalize_emirate, parse_date, parse_interval, read_register
from .rules_engine import RulesEngine

DATE_ERRORS = {"MISSING_LAST_DATE", "UNPARSEABLE_DATE", "FUTURE_LAST_DATE"}
ERROR_FLAGS = DATE_ERRORS | {"MISSING_SERIAL"}
REVIEW_FLAGS = {"UNKNOWN_CATEGORY", "LOW_CONFIDENCE", "AMBIGUOUS_DATE"}
TRACKED = ["description", "category", "site", "emirate", "last_inspection_date", "next_inspection_date"]


def serial_key(s) -> str:
    return re.sub(r"\s+", "", s or "").upper()


def parse_and_map(source):
    df = read_register(source)
    return df, map_columns(df)


def _raw(row, col):
    if not col:
        return None
    v = row[col]
    return None if (not isinstance(v, str) and pd.isna(v)) else v


def _text(v):
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip() or None


def _norm(v):
    return v.isoformat() if isinstance(v, date) else ("" if v is None else str(v))


def build_records(df, mapping, source_file, engine: RulesEngine, store=None, today=None,
                  seen=None, default_emirate=None) -> list[dict]:
    store = store or {}
    today = today or date.today()
    seen = seen if seen is not None else {}
    cols = {}
    for col, m in mapping.items():
        if m.get("field") and m["field"] not in cols:
            cols[m["field"]] = col

    rows = []
    for _, row in df.iterrows():
        r = {f: _raw(row, cols.get(f)) for f in config.FIELDS}
        r["_row"] = int(row[ROW_COL])
        if _text(r["serial_number"]) or _text(r["description"]):     # skip blank/total rows
            rows.append(r)
    classes = classify_items([_text(r["description"]) for r in rows])

    records = []
    for r in rows:
        flags = []
        serial, desc = _text(r["serial_number"]), _text(r["description"])
        if not serial:
            flags.append("MISSING_SERIAL")
        last, f1 = parse_date(r["last_inspection_date"])
        sheet_next, _ = parse_date(r["next_inspection_date"])
        sheet_interval = parse_interval(r["interval_months"])
        if f1:
            flags.append(f1)
        if last is None and not f1:
            flags.append("MISSING_LAST_DATE")
        if last and last > today:
            flags.append("FUTURE_LAST_DATE")
        emirate = normalize_emirate(r["emirate"]) or normalize_emirate(r["site"]) or default_emirate

        cls = classes.get(desc) or {"category": "other_unknown", "confidence": 0.0, "source": "none"}
        category = cls["category"]
        if category == "other_unknown":
            flags.append("UNKNOWN_CATEGORY")
        elif cls["confidence"] < config.CONF_THRESHOLD:
            flags.append("LOW_CONFIDENCE")

        date_error = bool(DATE_ERRORS & set(flags))
        res = engine.apply(category, None if date_error else last, emirate, sheet_interval, sheet_next)
        flags += [f for f in res.flags if f in ("INTERVAL_CONFLICT", "NEXT_DATE_CONFLICT")]

        rec = {"source_file": source_file, "source_row": r["_row"], "serial_number": serial or "",
               "description": desc or "", "category": category, "confidence": cls["confidence"],
               "class_source": cls["source"], "site": _text(r["site"]), "emirate": emirate,
               "last_inspection_date": last, "next_inspection_date": res.next_date,
               "interval_months": res.interval_months, "sheet_interval_months": sheet_interval,
               "sheet_next_date": sheet_next, "rule_id": res.rule_id,
               "rule_source": (f"{res.source} ({res.source_url})" if res.source_url else res.source),
               "rule_verified": res.verified, "flags": flags,
               "needs_review": bool(REVIEW_FLAGS & set(flags))}

        key = serial_key(serial)
        if ERROR_FLAGS & set(flags):
            status = "error"
        elif key in seen:
            status = "duplicate"
            rec["flags"].append("DUPLICATE_IN_UPLOAD")
        else:
            seen[key] = (source_file, r["_row"])
            existing = store.get(key)
            if existing:
                same = all(_norm(existing.get(k)) == _norm(rec.get(k)) for k in TRACKED)
                status = "duplicate" if same else "update"
                if not same:
                    rec["flags"].append("UPDATES_EXISTING")
            else:
                status = "new"
            if status in ("new", "update") and ("INTERVAL_CONFLICT" in flags or "NEXT_DATE_CONFLICT" in flags):
                status = "rule_conflict"
        rec["status"] = status
        records.append(rec)
    return records


# ---------- stand-in for the KTrack database (nothing is written until a person confirms) ----------
def load_store() -> dict:
    return json.loads(config.STORE_PATH.read_text()) if config.STORE_PATH.exists() else {}


def commit_records(records) -> int:
    store = load_store()
    n = 0
    for r in records:
        if r["status"] in ("error", "duplicate"):
            continue
        store[serial_key(r["serial_number"])] = json.loads(json.dumps(r, default=_norm))
        n += 1
    config.STORE_PATH.write_text(json.dumps(store, ensure_ascii=False, indent=1))
    return n
