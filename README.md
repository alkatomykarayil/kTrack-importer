# KTrack Certificate Rules Copilot (take-home Task A)

Imports messy lifting-equipment registers, lets an LLM map columns and classify items,
then calculates next-examination dates **in code** from a YAML rules file. A person reviews
every row before anything is saved. Export is sorted by due date in English, Arabic or any custom language.

## Run it (one command)
```bash
export ANTHROPIC_API_KEY=sk-...   # optional; without it, offline heuristics are used
./run.sh                          # or: make run   |   docker compose up
```
Then upload the files from `data/` (or your own) at **http://localhost:8000** (React interface).
Windows: double-click `run.bat`. The older Streamlit screen is still available: `python -m streamlit run app/main.py` (port 8501).
`make test` runs unit tests, `make eval` prints the accuracy report.

## Front end
`frontend/` is a React app (HTML + CSS + JSX, no build step; React and Babel are vendored in `frontend/vendor` so it works offline,
only the Google font needs internet and falls back to system fonts). `app/api.py` (FastAPI) exposes parse / apply / commit / export / labels
and reuses the same Python modules, so the rules logic exists in one place.

## How it works
`reader` (find real header row, parse dates) -> `llm_mapper` (AI: columns + categories, validated)
-> `rules_engine` (code: dates, rule + source, conflicts) -> `pipeline` (row status) -> review screen
-> `translator` -> `exporter` (sorted .xlsx). See the architecture diagram in the chat/video.

## Design decisions and trade-offs
- **AI reads, code calculates.** Dates never come from the LLM. Every record carries `rule_id` + `rule_source`.
- **LLM output is validated:** categories outside the allowed list are rejected; low confidence -> human review.
- **Rules live in `rules/uae.yaml`**, not in code. Every rule has `verified: false` until you confirm it from the primary source.
- **Rule wins over the spreadsheet.** A conflicting sheet interval is flagged (`rule_conflict`), and the code-calculated date is used.
- **Numeric dates are read day-first** (UAE convention); ambiguous ones are flagged `AMBIGUOUS_DATE`.
- **Low-confidence categories still get a date** but are flagged for review; unknown categories get no date and go last in the export.
- **Translation safety:** English/Arabic labels are built-in (no LLM, no wrong headers). Other languages are LLM-translated and cached.
  Serials, dates and numbers are never sent for translation; a description translation that changes any number is rejected.
- **Trade-offs:** KTrack is simulated by `data/ktrack_store.json`; only the first non-empty sheet of a workbook is read;
  flag codes in the export are not translated.

## Adding a client in Saudi Arabia
1. Research the Saudi rules, then copy `rules/uae.yaml` to `rules/ksa.yaml` with Saudi intervals, sources and per-region overrides.
2. Add a `RULES_FILE` setting (or per-client config) so the engine loads `ksa.yaml`; no engine code changes.
3. Add region names (Riyadh, Eastern Province, Jeddah/Makkah ...) to `EMIRATES` in `reader.py` (rename it to regions).
4. Add Saudi header synonyms and Arabic keywords to `llm_mapper.py`; consider Hijri dates in `parse_date`.
5. Generate a Saudi test register and gold labels, then re-run `make eval`.

## Evaluation
`data/gold_labels.csv` holds 75 labelled rows (answer key generated alongside the registers).
**Re-check at least 30 rows by hand against your research before trusting it.**
Offline-heuristic result on the generated data: 100% category and 100% due date. That is *optimistic*: the synthetic data
uses the same vocabulary as the keyword list. Add harder rows (new abbreviations, mixed-language text, odd dates) and run
with an API key to see real failure patterns. One real bug found this way: "Lifting gear" was fuzzy-matched to "lifting beam" (fixed).
