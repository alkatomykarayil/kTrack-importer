"""Accuracy report: python eval/evaluate.py   (uses data/gold_labels.csv + the 3 test registers)"""
import csv
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import llm                                    # noqa: E402
from app.pipeline import build_records, parse_and_map  # noqa: E402
from app.rules_engine import RulesEngine               # noqa: E402

DATA = ROOT / "data"


def main():
    gold = list(csv.DictReader(open(DATA / "gold_labels.csv", encoding="utf-8")))
    engine, preds = RulesEngine(), {}
    for fname in sorted({g["source_file"] for g in gold}):
        df, mapping = parse_and_map(DATA / fname)
        for r in build_records(df, mapping, fname, engine, {}, date(2026, 12, 13), {}):
            preds[(fname, r["source_row"])] = r

    n = cat_ok = date_ok = 0
    confusions, date_fail, by_trap = Counter(), Counter(), defaultdict(lambda: [0, 0])
    for g in gold:
        p = preds.get((g["source_file"], int(g["source_row"])))
        n += 1
        c_ok = bool(p) and p["category"] == g["expected_category"]
        pd_ = p["next_inspection_date"].isoformat() if p and p["next_inspection_date"] else ""
        d_ok = pd_ == g["expected_next_date"]
        cat_ok += c_ok
        date_ok += d_ok
        by_trap[g["trap"]][0] += 1
        by_trap[g["trap"]][1] += (not (c_ok and d_ok))
        if not c_ok:
            confusions[f"{g['expected_category']} -> {p['category'] if p else 'MISSING ROW'}"] += 1
        if not d_ok:
            kind = ("expected no date, got one" if not g["expected_next_date"] else
                    "date missing" if not pd_ else "wrong date")
            date_fail[f"{kind} (trap: {g['trap']})"] += 1

    print(f"Mode: {'LLM (' + llm.MODEL + ')' if llm.have_llm() else 'OFFLINE heuristics (no API key)'}")
    print(f"Labelled rows: {n}")
    print(f"Category accuracy : {cat_ok / n:.1%} ({cat_ok}/{n})")
    print(f"Due-date accuracy : {date_ok / n:.1%} ({date_ok}/{n})")
    print("\nTop category confusions:")
    for k, v in confusions.most_common(5) or [("none", 0)]:
        print(f"  {v:>3}  {k}")
    print("\nTop due-date failure patterns:")
    for k, v in date_fail.most_common(5) or [("none", 0)]:
        print(f"  {v:>3}  {k}")
    print("\nFailure rate by trap type (rows with any error / total):")
    for t, (tot, bad) in sorted(by_trap.items(), key=lambda kv: -kv[1][1]):
        print(f"  {t:<16} {bad}/{tot}")


if __name__ == "__main__":
    main()
