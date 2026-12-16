from datetime import date
import pandas as pd
from app.pipeline import build_records
from app.reader import ROW_COL
from app.rules_engine import RulesEngine

MAP = {c: {"field": f, "confidence": 1, "source": "t"} for c, f in
       {"sn": "serial_number", "d": "description", "last": "last_inspection_date", "iv": "interval_months"}.items()}


def run(rows, store=None):
    df = pd.DataFrame(rows, columns=["sn", "d", "last", "iv"])
    df[ROW_COL] = range(2, len(df) + 2)
    return build_records(df, MAP, "t.xlsx", RulesEngine(), store or {}, date(2026, 12, 13), {})


def test_statuses():
    recs = run([["A1", "web sling 2T", "2026-01-01", 6],      # new
                ["A2", "web sling 2T", "2026-01-01", 12],     # rule conflict
                ["A1", "web sling 2T", "2026-01-01", 6],      # duplicate
                ["", "shackle 4T", "2026-01-01", 6],          # error: no serial
                ["A5", "misc item", "2026-01-01", 6]])        # unknown category -> no date
    assert [r["status"] for r in recs] == ["new", "rule_conflict", "duplicate", "error", "new"]
    assert recs[0]["next_inspection_date"] == date(2026, 7, 1)
    assert recs[4]["next_inspection_date"] is None and recs[4]["needs_review"]


def test_update_vs_existing_store():
    store = {"A1": {"description": "web sling 2T", "category": "web_sling", "site": None, "emirate": None,
                    "last_inspection_date": "2025-01-01", "next_inspection_date": "2025-07-01"}}
    recs = run([["A1", "web sling 2T", "2026-01-01", 6]], store)
    assert recs[0]["status"] == "update"
