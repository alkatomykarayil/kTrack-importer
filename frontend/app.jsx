const { useState, useEffect, useMemo, useRef } = React;

async function api(path, body, raw) {
  const opt = body instanceof FormData ? { method: "POST", body }
    : body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {};
  const r = await fetch("/api/" + path, opt);
  if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch (e) {} throw new Error(m); }
  return raw ? r : r.json();
}
const COLOR = { new: "var(--green)", update: "var(--blue)", duplicate: "var(--grey)", error: "var(--red)", rule_conflict: "var(--amber)" };
const AUTO_PICK = ["new", "update", "rule_conflict"];
const daysTo = (iso) => iso ? Math.round((new Date(iso + "T00:00:00") - new Date(new Date().toDateString())) / 864e5) : null;
const Ltr = ({ children }) => <bdi dir="ltr" className="num">{children}</bdi>;

function Due({ iso, t }) {
  const d = daysTo(iso);
  if (d === null) return <span className="due nodate">{t("nodate")}</span>;
  const cls = d < 0 ? "overdue" : d <= 30 ? "soon" : "later";
  return <span className={"due " + cls}><Ltr>{d}</Ltr> {t("days")}</span>;
}

function App() {
  const [meta, setMeta] = useState({ fields: [] });
  const [choice, setChoice] = useState("English");
  const [custom, setCustom] = useState("");
  const [applied, setApplied] = useState("");
  const [L, setL] = useState(null);
  const [step, setStep] = useState(1);
  const [reached, setReached] = useState(1);
  const [files, setFiles] = useState([]);
  const [over, setOver] = useState(false);
  const [parsed, setParsed] = useState(null);
  const [maps, setMaps] = useState({});
  const [records, setRecords] = useState([]);
  const [picked, setPicked] = useState(new Set());
  const [filter, setFilter] = useState(null);
  const [open, setOpen] = useState(null);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState(null);
  const input = useRef();

  const flash = (text, err) => { setToast({ text, err }); setTimeout(() => setToast(null), 4500); };
  const t = (k) => (L && L.ui[k]) || k;

  useEffect(() => { api("meta").then(setMeta).catch((e) => flash(e.message, true)); }, []);
  useEffect(() => {
    if (choice === "Custom" && !applied.trim()) return;
    api("labels", { language: choice, custom: applied }).then((d) => {
      setL(d.labels);
      document.documentElement.dir = d.rtl ? "rtl" : "ltr";
      document.documentElement.lang = d.code === "ar" ? "ar" : d.code === "en" ? "en" : "";
    }).catch((e) => flash(e.message, true));
  }, [choice, applied]);

  if (!L) return <div className="main">...</div>;

  const go = (n) => { setStep(n); setReached((r) => Math.max(r, n)); setOpen(null); };
  const run = async (fn) => { setBusy(true); try { await fn(); } catch (e) { flash(e.message, true); } finally { setBusy(false); } };
  const addFiles = (list) => setFiles((f) => [...f, ...Array.from(list).filter((x) => /\.xlsx?m?$/i.test(x.name))]);

  const readFiles = () => run(async () => {
    const fd = new FormData(); files.forEach((f) => fd.append("files", f));
    const d = await api("parse", fd);
    setParsed(d);
    const m = {}; d.files.forEach((f) => { m[f.name] = {}; f.columns.forEach((c) => { m[f.name][c.name] = c.field || ""; }); });
    setMaps(m); go(2);
  });
  const applyRules = () => run(async () => {
    const d = await api("apply", { session: parsed.session, mappings: Object.fromEntries(Object.entries(maps).map(([f, cols]) => [f, Object.fromEntries(Object.entries(cols).map(([c, v]) => [c, v || null]))])) });
    setRecords(d.records);
    setPicked(new Set(d.records.filter((r) => AUTO_PICK.includes(r.status)).map((r) => r.id)));
    setFilter(null); go(3);
  });
  const body = () => ({ session: parsed.session, ids: [...picked], language: choice, custom: applied });
  const confirm = () => run(async () => { const d = await api("commit", body()); flash(d.saved + " " + t("saved")); });
  const download = () => run(async () => {
    const r = await api("export", body(), true);
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement("a"); a.href = url; a.download = "updated_register.xlsx"; a.click(); URL.revokeObjectURL(url);
    const bad = +r.headers.get("X-Rejected-Translations"); if (bad) flash(bad + " description(s) kept in the original language (translation changed a number).");
  });

  const counts = {}; records.forEach((r) => { counts[r.status] = (counts[r.status] || 0) + 1; });
  const shown = records.filter((r) => !filter || r.status === filter);
  const toggle = (id) => setPicked((s) => { const n = new Set(s); n.has(id) ? n.delete(id) : n.add(id); return n; });
  const allShown = shown.length > 0 && shown.every((r) => picked.has(r.id));
  const toggleAll = () => setPicked((s) => { const n = new Set(s); shown.forEach((r) => (allShown ? n.delete(r.id) : n.add(r.id))); return n; });
  const steps = [["step_upload", 1], ["step_map", 2], ["step_review", 3], ["step_export", 4]];
  const rec = open !== null ? records[open] : null;

  return (
    <div className="shell">
      <nav className="rail" aria-label="Steps">
        <div className="brand">KTrack<small>{t("title")}</small></div>
        {steps.map(([k, n]) => (
          <button key={n} className={"step" + (step === n ? " on" : n < step ? " done" : "")} disabled={n > reached} onClick={() => go(n)} aria-current={step === n ? "step" : undefined}>
            <span className="dot num">{n < step ? "✓" : n}</span>{t(k)}
          </button>))}
        <div className="llm">{meta.llm ? t("llm_on") : t("llm_off")}</div>
      </nav>

      <main className="main">
        <div className="top">
          <div><h1>{t(steps[step - 1][0])}</h1><p className="sub">{t("nothing")}</p></div>
          <div>
            <div className="seg" role="group" aria-label="Language">
              {[["English", "English"], ["Arabic", "العربية"], ["Custom", t("custom")]].map(([v, label]) => (
                <button key={v} aria-pressed={choice === v} onClick={() => setChoice(v)}>{label}</button>))}
            </div>
            {choice === "Custom" && (
              <div className="langrow">
                <input value={custom} placeholder={t("lang_hint")} onChange={(e) => setCustom(e.target.value)} onKeyDown={(e) => e.key === "Enter" && setApplied(custom)} />
                <button className="btn alt" onClick={() => setApplied(custom)}>{t("apply_lang")}</button>
              </div>)}
          </div>
        </div>

        {step === 1 && (<>
          <div className={"drop" + (over ? " over" : "")} role="button" tabIndex={0}
            onClick={() => input.current.click()} onKeyDown={(e) => e.key === "Enter" && input.current.click()}
            onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); addFiles(e.dataTransfer.files); }}>
            <svg viewBox="0 0 24 24" fill="none" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d="M12 16V4m0 0L7 9m5-5 5 5M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" /></svg>
            <div>{t("drop")}</div>
            <input ref={input} type="file" accept=".xlsx,.xlsm" multiple hidden onChange={(e) => addFiles(e.target.files)} />
          </div>
          <div className="files">{files.map((f, i) => <span className="chip" key={i}><Ltr>{f.name}</Ltr></span>)}</div>
          <div className="actions"><button className="btn tag" disabled={!files.length || busy} onClick={readFiles}>{busy ? t("working") : t("read_btn")}</button></div>
        </>)}

        {step === 2 && parsed && (<>
          {parsed.files.map((f) => (
            <section className="panel" key={f.name}>
              <b><Ltr>{f.name}</Ltr></b> <span className="muted">· <Ltr>{f.rows}</Ltr> {t("rows")}</span>
              <div className="scroll"><table><tbody>
                {f.columns.map((c) => { const pct = Math.round(c.confidence * 100); return (
                  <tr key={c.name}>
                    <td><b><bdi>{c.name}</bdi></b><div className="muted"><bdi>{c.sample.join(" | ")}</bdi></div></td>
                    <td><select value={maps[f.name][c.name]} onChange={(e) => setMaps((m) => ({ ...m, [f.name]: { ...m[f.name], [c.name]: e.target.value } }))}>
                      <option value="">{t("ignore")}</option>
                      {meta.fields.map((x) => <option key={x} value={x}>{L.headers[x] || x}</option>)}
                    </select></td>
                    <td className="muted"><span className="conf"><i style={{ width: pct + "%", background: pct < meta.threshold * 100 ? "var(--tag)" : "var(--green)" }} /></span><Ltr>{pct}%</Ltr> {c.source}</td>
                  </tr>); })}
              </tbody></table></div>
            </section>))}
          <div className="actions">
            <button className="btn alt" onClick={() => go(1)}>{t("back")}</button>
            <button className="btn tag" disabled={busy} onClick={applyRules}>{busy ? t("working") : t("apply_btn")}</button>
          </div>
        </>)}

        {step === 3 && (<>
          <section className="panel">
            <div className="bar">{Object.keys(COLOR).map((k) => counts[k] ? <i key={k} style={{ flex: counts[k], background: COLOR[k] }} title={L.statuses[k]} /> : null)}</div>
            <div className="legend">{Object.keys(COLOR).map((k) => (
              <button key={k} aria-pressed={filter === k} onClick={() => setFilter(filter === k ? null : k)}>
                <span className="sw" style={{ background: COLOR[k] }} />{L.statuses[k]} <b className="num">{counts[k] || 0}</b></button>))}</div>
          </section>
          <section className="panel scroll" style={{ padding: 0 }}>
            <table>
              <thead><tr>
                <th><input type="checkbox" checked={allShown} onChange={toggleAll} aria-label={t("include")} /></th>
                {["status", "serial_number", "description", "category", "last_inspection_date", "next_inspection_date", "rule_id"].map((h) => <th key={h}>{L.headers[h]}</th>)}
              </tr></thead>
              <tbody>{shown.map((r) => (
                <tr key={r.id} className={"row" + (open === r.id ? " sel" : "")} onClick={() => setOpen(r.id)}>
                  <td onClick={(e) => e.stopPropagation()}><input type="checkbox" checked={picked.has(r.id)} onChange={() => toggle(r.id)} aria-label={t("include")} /></td>
                  <td><span className="pill" style={{ background: COLOR[r.status] }}>{L.statuses[r.status]}</span></td>
                  <td><Ltr>{r.serial_number}</Ltr></td>
                  <td><bdi>{r.description}</bdi></td>
                  <td>{L.categories[r.category] || r.category}</td>
                  <td><Ltr>{r.last_inspection_date || ""}</Ltr></td>
                  <td><Ltr>{r.next_inspection_date || ""}</Ltr> <Due iso={r.next_inspection_date} t={t} /></td>
                  <td><Ltr>{r.rule_id}</Ltr>{r.flags.length > 0 && <span className="muted"> ⚑{r.flags.length}</span>}</td>
                </tr>))}</tbody>
            </table>
          </section>
          <div className="actions">
            <button className="btn alt" onClick={() => go(2)}>{t("back")}</button>
            <button className="btn tag" onClick={() => go(4)}>{t("continue")} ({picked.size} {t("selected")})</button>
          </div>
        </>)}

        {step === 4 && (<>
          <section className="panel">
            <h2 style={{ marginTop: 0 }}><Ltr>{picked.size}</Ltr> {t("selected")}</h2>
            <p className="muted">{t("nothing")}</p>
            <div className="actions" style={{ marginTop: 8 }}>
              <button className="btn" disabled={busy || !picked.size} onClick={confirm}>{t("confirm_btn")}</button>
              <button className="btn tag" disabled={busy || !picked.size} onClick={download}>{busy ? t("working") : t("download")}</button>
            </div>
          </section>
          <div className="actions"><button className="btn alt" onClick={() => go(3)}>{t("back")}</button></div>
        </>)}
      </main>

      {rec && (
        <aside className="drawer" aria-label={rec.serial_number}>
          <button className="btn alt" onClick={() => setOpen(null)}>{t("close")}</button>
          <h2><Ltr>{rec.serial_number}</Ltr></h2>
          <span className="pill" style={{ background: COLOR[rec.status] }}>{L.statuses[rec.status]}</span>
          <dl>
            <dt>{L.headers.description}</dt><dd><bdi>{rec.description}</bdi></dd>
            <dt>{L.headers.category}</dt><dd>{L.categories[rec.category]} · <Ltr>{Math.round(rec.confidence * 100)}%</Ltr> ({rec.class_source})</dd>
            <dt>{t("calc")}</dt><dd><Ltr>{rec.interval_months || "-"}</Ltr> · <Ltr>{rec.next_inspection_date || L.headers.marker}</Ltr></dd>
            <dt>{t("sheet_says")}</dt><dd><Ltr>{rec.sheet_interval_months || "-"}</Ltr> · <Ltr>{rec.sheet_next_date || "-"}</Ltr></dd>
            <dt>{L.headers.rule_id}</dt><dd><Ltr>{rec.rule_id || "-"}</Ltr>{rec.rule_id && !rec.rule_verified && <div className="warn">{t("draft")}</div>}</dd>
            <dt>{L.headers.rule_source}</dt><dd><bdi>{rec.rule_source || "-"}</bdi></dd>
            <dt>{L.headers.flags}</dt><dd><Ltr>{rec.flags.join(", ") || "-"}</Ltr></dd>
          </dl>
        </aside>)}
      {toast && <div className={"toast" + (toast.err ? " err" : "")} role="status">{toast.text}</div>}
    </div>);
}
ReactDOM.createRoot(document.getElementById("root")).render(<App />);
