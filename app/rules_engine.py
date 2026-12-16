"""Rules engine - PURE CODE, no AI. Safety-critical date maths lives here."""
import calendar
from dataclasses import dataclass, field
from datetime import date
import yaml
from .config import RULES_PATH


def add_months(d: date, months: int) -> date:
    """Add calendar months; clamp to month end (31 Aug + 6m = 28/29 Feb)."""
    total = d.month - 1 + months
    year, month = d.year + total // 12, total % 12 + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


@dataclass
class RuleResult:
    interval_months: int | None = None
    next_date: date | None = None
    rule_id: str = ""
    source: str = ""
    source_url: str = ""
    verified: bool = False
    flags: list = field(default_factory=list)

    @property
    def conflict(self) -> bool:
        return "INTERVAL_CONFLICT" in self.flags or "NEXT_DATE_CONFLICT" in self.flags


class RulesEngine:
    def __init__(self, path=RULES_PATH):
        with open(path, encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
        self.jurisdiction = cfg.get("jurisdiction", "")
        self.groups = cfg["groups"]
        self.categories = cfg["categories"]
        self.overrides = cfg.get("overrides") or []

    def lookup(self, category: str, emirate: str | None = None) -> dict | None:
        cat = self.categories.get(category)
        if not cat:
            return None
        rule = dict(self.groups[cat["group"]])
        for o in self.overrides:
            if o.get("group") == cat["group"] and o.get("emirate") == emirate:
                rule.update({k: v for k, v in o.items() if k not in ("emirate", "group")})
        return rule

    def apply(self, category, last_date, emirate=None, sheet_interval=None, sheet_next=None) -> RuleResult:
        rule = self.lookup(category, emirate)
        if rule is None:
            return RuleResult(flags=["NO_RULE_FOR_CATEGORY"])
        res = RuleResult(interval_months=rule["interval_months"], rule_id=rule["rule_id"],
                         source=rule["source"], source_url=rule.get("source_url", ""),
                         verified=bool(rule.get("verified", False)))
        if last_date is None:
            res.flags.append("NO_LAST_DATE")
            return res
        res.next_date = add_months(last_date, res.interval_months)
        if sheet_interval is not None and sheet_interval != res.interval_months:
            res.flags.append("INTERVAL_CONFLICT")
        if sheet_next is not None and sheet_next != res.next_date:
            res.flags.append("NEXT_DATE_CONFLICT")
        return res
