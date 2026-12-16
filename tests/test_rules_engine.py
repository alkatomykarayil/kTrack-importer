from datetime import date
from app.reader import parse_date, parse_interval, normalize_emirate
from app.rules_engine import RulesEngine, add_months

E = RulesEngine()


def test_add_months_basic():
    assert add_months(date(2024, 1, 1), 6) == date(2024, 7, 1)
    assert add_months(date(2024, 1, 15), 12) == date(2025, 1, 15)


def test_add_months_clamps_month_end():
    assert add_months(date(2024, 8, 31), 6) == date(2025, 2, 28)
    assert add_months(date(2023, 8, 31), 6) == date(2024, 2, 29)     # leap year


def test_accessory_and_machine_intervals():
    assert E.apply("web_sling", date(2025, 3, 10)).next_date == date(2025, 9, 10)
    assert E.apply("chain_block", date(2025, 3, 10)).next_date == date(2026, 3, 10)


def test_rule_and_source_are_attached():
    r = E.apply("shackle", date(2025, 1, 1))
    assert r.rule_id and r.source and r.verified is False


def test_interval_conflict_flagged():
    r = E.apply("web_sling", date(2025, 1, 1), sheet_interval=12)
    assert r.conflict and "INTERVAL_CONFLICT" in r.flags
    assert E.apply("web_sling", date(2025, 1, 1), sheet_interval=6).conflict is False


def test_next_date_conflict_flagged():
    r = E.apply("shackle", date(2025, 1, 1), sheet_next=date(2026, 1, 1))
    assert "NEXT_DATE_CONFLICT" in r.flags


def test_unknown_category_and_missing_date_give_no_date():
    assert E.apply("other_unknown", date(2025, 1, 1)).next_date is None
    assert E.apply("shackle", None).next_date is None


def test_parse_date_formats():
    assert parse_date("1-Feb-24")[0] == date(2024, 2, 1)
    assert parse_date("Feb 1 2024")[0] == date(2024, 2, 1)
    assert parse_date("13/02/2024") == (date(2024, 2, 13), None)
    assert parse_date("01/02/2024") == (date(2024, 2, 1), "AMBIGUOUS_DATE")   # day-first, but flagged
    assert parse_date("not a date")[1] == "UNPARSEABLE_DATE"
    assert parse_date(None) == (None, None)


def test_parse_interval_and_emirate():
    assert [parse_interval(x) for x in ("6", "12 months", "Annual", "1 year", "semi-annual", 6.0)] == [6, 12, 12, 12, 6, 6]
    assert normalize_emirate("DXB") == "dubai" and normalize_emirate("Ras Al-Khaimah") == "ras_al_khaimah"
