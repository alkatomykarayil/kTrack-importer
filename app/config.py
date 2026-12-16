"""Central settings: paths, allowed categories, target data-model fields."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES_PATH = ROOT / "rules" / "uae.yaml"
STORE_PATH = ROOT / "data" / "ktrack_store.json"      # stand-in for the KTrack database
CACHE_PATH = ROOT / "data" / "translation_cache.json"

# The LLM may ONLY choose from this list (it cannot invent categories).
CATEGORY_LABELS = {
    "chain_block": "Chain block (hand chain hoist)",
    "lever_hoist": "Lever hoist",
    "electric_hoist": "Electric hoist",
    "wire_rope_sling": "Wire rope sling",
    "chain_sling": "Chain sling",
    "web_sling": "Web (flat) sling",
    "round_sling": "Round sling",
    "shackle": "Shackle",
    "hook": "Lifting hook",
    "pad_eye": "Pad eye / lifting lug",
    "man_basket": "Man basket (personnel carrier)",
    "spreader_beam": "Spreader / lifting beam",
    "other_unknown": "Unknown / needs review",
}
CATEGORIES = list(CATEGORY_LABELS)

# Target data model: what each spreadsheet column can be mapped to.
FIELDS = {
    "serial_number": "Unique serial number / tag / ID of the item",
    "description": "Free-text description of the equipment",
    "site": "Site, project or location name",
    "emirate": "Emirate (Abu Dhabi, Dubai, Ras Al Khaimah)",
    "last_inspection_date": "Date of the LAST examination already done",
    "next_inspection_date": "Next examination due date written in the sheet",
    "interval_months": "Examination interval written in the sheet",
    "swl": "Safe working load / capacity",
    "notes": "Remarks or comments",
}

STATUSES = ["new", "update", "duplicate", "error", "rule_conflict"]
CONF_THRESHOLD = 0.7   # below this the row is flagged for human review
