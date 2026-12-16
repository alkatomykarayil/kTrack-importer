"""FastAPI backend for the React front end.  Run:  python -m uvicorn app.api:app --port 8000
Reuses the same reader / AI / rules / translator / exporter modules as the Streamlit app."""
import io
import uuid
from datetime import date
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from . import config, llm
from .exporter import build_workbook
from .pipeline import build_records, commit_records, load_store, parse_and_map
from .rules_engine import RulesEngine
from .translator import get_labels, resolve_language, translate_descriptions

app = FastAPI(title="KTrack importer")
engine = RulesEngine()
SESSIONS: dict = {}          # in-memory only; nothing persists until /api/commit


def _session(sid):
    if sid not in SESSIONS:
        raise HTTPException(404, "Session expired - upload the files again.")
    return SESSIONS[sid]


def _json(rec, i):
    out = {k: (v.isoformat() if isinstance(v, date) else v) for k, v in rec.items()}
    out["id"] = i
    return out


class LangBody(BaseModel):
    language: str = "English"
    custom: str = ""


class ApplyBody(BaseModel):
    session: str
    mappings: dict[str, dict[str, str | None]]
    default_emirate: str | None = None


class PickBody(LangBody):
    session: str
    ids: list[int]


@app.get("/api/meta")
def meta():
    return {"fields": list(config.FIELDS), "llm": llm.have_llm(), "threshold": config.CONF_THRESHOLD}


@app.post("/api/labels")
def labels(b: LangBody):
    lang = resolve_language(b.language, b.custom)
    return {"labels": get_labels(lang), "rtl": lang.rtl, "code": lang.code}


@app.post("/api/parse")
async def parse(files: list[UploadFile] = File(...)):
    parsed, out = {}, []
    for f in files:
        try:
            df, mapping = parse_and_map(io.BytesIO(await f.read()))
        except Exception as exc:
            raise HTTPException(400, f"{f.filename}: {exc}")
        parsed[f.filename] = (df, mapping)
        out.append({"name": f.filename, "rows": len(df), "columns": [
            {"name": c, "field": m["field"], "confidence": m["confidence"], "source": m["source"],
             "sample": [str(v)[:24] for v in df[c].dropna().head(2)]} for c, m in mapping.items()]})
    sid = uuid.uuid4().hex
    SESSIONS[sid] = {"parsed": parsed}
    return {"session": sid, "files": out}


@app.post("/api/apply")
def apply(b: ApplyBody):
    s = _session(b.session)
    store, seen, recs = load_store(), {}, []
    for fname, (df, mapping) in s["parsed"].items():
        chosen = b.mappings.get(fname, {})
        fm = {c: {"field": (chosen.get(c, m["field"]) or None), "confidence": m["confidence"], "source": m["source"]}
              for c, m in mapping.items()}
        recs += build_records(df, fm, fname, engine, store, date.today(), seen, b.default_emirate)
    s["records"] = recs
    return {"records": [_json(r, i) for i, r in enumerate(recs)]}


@app.post("/api/commit")
def commit(b: PickBody):
    s = _session(b.session)
    return {"saved": commit_records([s["records"][i] for i in b.ids])}


@app.post("/api/export")
def export(b: PickBody):
    s = _session(b.session)
    chosen = [s["records"][i] for i in b.ids]
    lang = resolve_language(b.language, b.custom)
    desc_map, rejected = translate_descriptions([r["description"] for r in chosen], lang)
    data = build_workbook(chosen, get_labels(lang), lang, desc_map if lang.code != "en" else None)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="updated_register.xlsx"',
                             "X-Rejected-Translations": str(len(rejected))})


app.mount("/", StaticFiles(directory=config.ROOT / "frontend", html=True), name="ui")
