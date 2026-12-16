"""Streamlit UI.  Run:  streamlit run app/main.py"""
import sys
from datetime import date
from pathlib import Path
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import config, llm                                                  # noqa: E402
from app.exporter import build_workbook                                      # noqa: E402
from app.pipeline import build_records, commit_records, load_store, parse_and_map   # noqa: E402
from app.rules_engine import RulesEngine                                     # noqa: E402
from app.translator import get_labels, resolve_language, translate_descriptions     # noqa: E402

st.set_page_config(page_title="KTrack importer", layout="wide")
engine = RulesEngine()

with st.sidebar:
    choice = st.radio("Language / اللغة", ["English", "Arabic", "Custom"])
    custom = st.text_input("Type a language (e.g. Hindi, Urdu)") if choice == "Custom" else ""
    default_emirate = st.selectbox("Default emirate (rows without one)", [None, "abu_dhabi", "dubai", "ras_al_khaimah"])
lang = resolve_language(choice, custom)


@st.cache_data(show_spinner="Translating labels...")
def _labels(code, name, rtl):
    return get_labels(resolve_language(choice, custom))


L = _labels(lang.code, lang.name, lang.rtl)
ui = L["ui"]
if lang.rtl:
    st.markdown("<style>.stApp{direction:rtl;text-align:right}</style>", unsafe_allow_html=True)
st.sidebar.caption(ui["llm_on"] if llm.have_llm() else ui["llm_off"])

st.title(ui["title"])
st.info(ui["nothing"])
files = st.file_uploader(ui["upload"], type=["xlsx", "xlsm"], accept_multiple_files=True)

if files and st.button(ui["read_btn"]):
    with st.spinner("..."):
        st.session_state["parsed"] = {f.name: parse_and_map(f) for f in files}
    st.session_state.pop("records", None)

parsed = st.session_state.get("parsed")
if parsed:
    st.subheader(ui["mapping"])
    opts = ["(ignore)"] + list(config.FIELDS)
    final = {}
    for fname, (df, mapping) in parsed.items():
        with st.expander(fname, expanded=True):
            final[fname] = {}
            for col, m in mapping.items():
                c1, c2 = st.columns([3, 1])
                sel = c1.selectbox(col, opts, index=opts.index(m["field"] or "(ignore)"), key=f"map|{fname}|{col}")
                mark = "⚠ " if m["confidence"] < config.CONF_THRESHOLD else ""
                c2.caption(f"{mark}{m['confidence']:.0%} · {m['source']}")
                final[fname][col] = {"field": None if sel == "(ignore)" else sel,
                                     "confidence": m["confidence"], "source": m["source"]}
    if st.button(ui["apply_btn"]):
        store, seen, records = load_store(), {}, []
        with st.spinner("..."):
            for fname, (df, _) in parsed.items():
                records += build_records(df, final[fname], fname, engine, store, date.today(), seen, default_emirate)
        st.session_state["records"] = records
        st.session_state.pop("export", None)

records = st.session_state.get("records")
if records:
    st.subheader(ui["review"])
    ICON = {"new": "🟢", "update": "🔵", "duplicate": "⚪", "error": "🔴", "rule_conflict": "🟠"}
    S = L["statuses"]
    counts = pd.Series([r["status"] for r in records]).value_counts()
    cols = st.columns(len(S))
    for c, k in zip(cols, S):
        c.metric(f"{ICON[k]} {S[k]}", int(counts.get(k, 0)))
    shown = st.multiselect(ui["filter"], list(S), default=list(S), format_func=lambda k: S[k])
    rows = [{"include": r["status"] in ("new", "update", "rule_conflict"),
             "status": f"{ICON[r['status']]} {S[r['status']]}", "_k": r["status"],
             "serial_number": r["serial_number"], "description": r["description"],
             "category": L["categories"].get(r["category"], r["category"]),
             "last_inspection_date": str(r["last_inspection_date"] or ""),
             "next_inspection_date": str(r["next_inspection_date"] or L["headers"]["marker"]),
             "interval_months": r["interval_months"], "rule_id": r["rule_id"], "rule_source": r["rule_source"],
             "flags": ", ".join(r["flags"])} for r in records]
    table = pd.DataFrame(rows)
    table = table[table["_k"].isin(shown)].drop(columns="_k")
    cfg = {k: st.column_config.Column(v) for k, v in L["headers"].items() if k in table.columns}
    cfg["include"] = st.column_config.CheckboxColumn(ui["include"])
    edited = st.data_editor(table, column_config=cfg, hide_index=True, use_container_width=True,
                            disabled=[c for c in table.columns if c != "include"])
    chosen = [records[i] for i in edited.index[edited["include"]]]

    a, b = st.columns(2)
    if a.button(ui["confirm_btn"]):
        st.success(f"{commit_records(chosen)} {ui['saved']}")
    if b.button(ui["export_btn"]):
        with st.spinner("..."):
            desc_map, rejected = translate_descriptions([r["description"] for r in chosen], lang)
            st.session_state["export"] = build_workbook(chosen, L, lang, desc_map if lang.code != "en" else None)
        if rejected:
            st.warning(f"{len(rejected)} description(s) kept in the original language (translation changed a number).")
    if st.session_state.get("export"):
        st.download_button(ui["download"], st.session_state["export"], "updated_register.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
