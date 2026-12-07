import { useEffect, useRef, useState } from "react";
import { ErrorBox, Field, PageHeader, Spinner, Toast } from "../components/ui";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useAsync, useToast } from "../lib/hooks";
import { useI18n } from "../lib/i18n";
import { useProject } from "../lib/project";
import type { ImportReport, Project, RecordsResult } from "../lib/types";
import { fmtDate } from "../lib/utils";

const COUNT_LABELS: [string, string][] = [["controls", "controles"], ["treatment", "tratamientos"], ["risk", "riesgos"], ["requirement", "requisitos"], ["plan", "actividades del plan"], ["documents", "documentos"]];

function Counts({ p }: { p: Project }) {
  return (
    <div className="mt-2 flex flex-wrap gap-1.5">
      {COUNT_LABELS.filter(([k]) => p.counts[k]).map(([k, l]) => <span key={k} className="chip">{p.counts[k]} {l}</span>)}
    </div>
  );
}

function RecordsViewer({ pid, kinds }: { pid: number; kinds: { kind: string; label: string; count: number }[] }) {
  const [kind, setKind] = useState(kinds[0]?.kind ?? "");
  const [q, setQ] = useState("");
  const [d, setD] = useState<RecordsResult | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { if (!kinds.some((k) => k.kind === kind)) setKind(kinds[0]?.kind ?? ""); }, [kinds, kind]);
  useEffect(() => {
    if (!kind) return;
    const h = setTimeout(() => api.records(pid, kind, q).then((r) => { setD(r); setErr(""); }).catch((e: Error) => setErr(e.message)), 200);
    return () => clearTimeout(h);
  }, [pid, kind, q]);
  if (!kinds.length) return <p className="text-sm text-mut">Este proyecto aún no tiene tablas cargadas. Agrega plantillas XLSX o DOCX para llenar su base de datos.</p>;
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <div role="tablist" aria-label="Tablas de la base de datos" className="inline-flex flex-wrap gap-1 rounded-xl border border-line/20 p-1 text-sm font-semibold">
          {kinds.map((k) => <button key={k.kind} role="tab" aria-selected={kind === k.kind} onClick={() => setKind(k.kind)} className={`rounded-lg px-3 py-1.5 ${kind === k.kind ? "bg-acc text-white" : "text-mut"}`}>{k.label} <span className="opacity-70">{k.count}</span></button>)}
        </div>
        <label className="min-w-[200px] flex-1"><span className="sr-only">Filtrar registros</span><input className="input" placeholder="Filtrar registros…" value={q} onChange={(e) => setQ(e.target.value)} maxLength={100} /></label>
      </div>
      {err && <ErrorBox error={err} />}
      {d && (
        <div className="card max-h-[480px] overflow-auto !p-0">
          <table className="w-full"><caption className="sr-only">{d.label}</caption>
            <thead className="sticky top-0 bg-bg2"><tr>{d.columns.map((c) => <th key={c.key} scope="col" className="th">{c.label}</th>)}</tr></thead>
            <tbody>{d.rows.map((r, i) => (
              <tr key={i}>{d.columns.map((c) => <td key={c.key} className="td max-w-[320px] align-top" title={String(r[c.key] ?? "")}><span className="line-clamp-3">{String(r[c.key] ?? "—") || "—"}</span></td>)}</tr>
            ))}</tbody></table>
          {!d.rows.length && <p className="p-6 text-center text-mut">Sin resultados.</p>}
        </div>
      )}
    </div>
  );
}

export default function Projects() {
  const { t } = useI18n();
  const { canEdit, isAdmin } = useAuth();
  const { projects, presets, active, select, reload: reloadProjects } = useProject();
  const [viewId, setViewId] = useState<number | null>(active?.id ?? null);
  const detail = useAsync(() => (viewId ? api.project(viewId) : Promise.reject(new Error("Sin proyecto"))), [viewId]);
  const { msg, show } = useToast();
  const [f, setF] = useState({ name: "", description: "", preset: "iso27001" });
  const [busy, setBusy] = useState(false);
  const [reports, setReports] = useState<ImportReport[]>([]);
  const fileRef = useRef<HTMLInputElement>(null);
  const preset = presets.find((p) => p.id === f.preset);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const p = await api.createProject(f);
      setF({ name: "", description: "", preset: f.preset });
      await reloadProjects();
      select(p.id); setViewId(p.id);
      show(`Proyecto «${p.name}» creado y seleccionado`);
    } catch (x) { show((x as Error).message); } finally { setBusy(false); }
  };
  const upload = async (files: FileList | null) => {
    if (!files?.length || !viewId) return;
    setBusy(true); setReports([]);
    try {
      const r = await api.addTemplates(viewId, [...files]);
      setReports(r.reports);
      show(`${r.ok} archivo(s) importado(s)${r.failed ? ` · ${r.failed} con problemas` : ""}`);
      await reloadProjects(); detail.reload();
    } catch (x) { show((x as Error).message); } finally { setBusy(false); }
  };
  const remove = async (p: Project) => {
    if (!confirm(`¿Eliminar el proyecto «${p.name}» con todo su SoA, evidencias, versiones, documentos y plantillas? Esta acción no se puede deshacer.`)) return;
    try {
      await api.deleteProject(p.id);
      await reloadProjects();
      setViewId(null);
      show("Proyecto eliminado");
    } catch (x) { show((x as Error).message); }
  };
  useEffect(() => { if (viewId == null || !projects.some((p) => p.id === viewId)) setViewId(active?.id ?? projects[0]?.id ?? null); }, [projects, viewId, active]);

  const d = detail.data;
  return (
    <>
      <PageHeader title={t("nav.projects")} subtitle="Cada proyecto tiene su propia base de datos de plantillas (controles, SoA, tratamientos, riesgos, requisitos y documentos). Al seleccionarlo, todas las demás secciones se ajustan a sus datos." />

      <section aria-label="Proyectos" className="mb-6 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {projects.map((p) => (
          <article key={p.id} className={`card ${viewId === p.id ? "ring-2 ring-acc" : ""}`}>
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <h2 className="truncate font-display text-lg font-extrabold">{p.name}</h2>
                <p className="text-xs text-mut">{p.code} · {p.framework}</p>
              </div>
              {active?.id === p.id && <span className="chip border-ok/60 text-ok">Activo</span>}
            </div>
            <p className="mt-2 line-clamp-3 text-sm text-mut">{p.description}</p>
            <Counts p={p} />
            <div className="mt-3 flex flex-wrap gap-2">
              <button className="btn" style={{ background: "rgb(var(--acc))" }} disabled={active?.id === p.id} onClick={() => { select(p.id); setViewId(p.id); show(`Trabajando en «${p.name}»`); }}>{active?.id === p.id ? "Seleccionado" : "Usar este proyecto"}</button>
              <button className="btn-ghost" aria-pressed={viewId === p.id} onClick={() => setViewId(p.id)}>Ver base de datos</button>
            </div>
          </article>
        ))}
      </section>

      <div className="grid gap-4 lg:grid-cols-[1.6fr_1fr]">
        <section className="card min-w-0" aria-label="Base de datos del proyecto">
          {detail.loading && !d ? <Spinner /> : detail.error || !d ? <ErrorBox error={detail.error} onRetry={detail.reload} /> : (
            <>
              <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
                <div><h2 className="font-display text-xl font-extrabold">Base de datos · {d.name}</h2><p className="text-xs text-mut">Creado {fmtDate(d.created_at)} por {d.created_by ?? "—"}</p></div>
                {isAdmin && projects.length > 1 && <button className="btn-ghost !text-bad" onClick={() => remove(d)}>Eliminar proyecto</button>}
              </div>

              <h3 className="mb-2 mt-4 font-bold">Plantillas cargadas ({d.templates.length})</h3>
              {d.templates.length ? (
                <div className="card mb-4 max-h-[260px] overflow-auto !p-0">
                  <table className="w-full"><caption className="sr-only">Plantillas cargadas</caption>
                    <thead className="sticky top-0 bg-bg2"><tr>{["Archivo", "Contenido", "Registros", "Fecha"].map((h) => <th key={h} className="th" scope="col">{h}</th>)}</tr></thead>
                    <tbody>{d.templates.map((tp) => (
                      <tr key={tp.id}><td className="td"><div className="font-semibold">{tp.code}</div><div className="max-w-[240px] truncate text-xs text-mut" title={tp.filename}>{tp.filename}</div></td>
                        <td className="td text-xs"><div className="font-semibold">{tp.kind}</div><div className="text-mut">{tp.detail}</div></td><td className="td">{tp.n_records || "—"}</td><td className="td whitespace-nowrap">{fmtDate(tp.created_at)}</td></tr>))}</tbody></table>
                </div>
              ) : <p className="mb-4 text-sm text-mut">Sin plantillas todavía.</p>}

              <h3 className="mb-2 font-bold">Tablas</h3>
              <RecordsViewer pid={d.id} kinds={d.kinds} />
            </>
          )}
        </section>

        <div className="space-y-4">
          {canEdit && viewId && (
            <section className="card" aria-label="Agregar plantillas">
              <h2 className="mb-1 font-display text-lg font-bold">Agregar plantillas</h2>
              <p className="mb-3 text-xs text-mut">Sube XLSX (SoA, inventario de tratamientos, riesgos, evidencias, catálogos), DOCX/PDF/TXT/MD (documentos y tablas de requisitos o plan) o un ZIP con varios. Se reconocen por su estructura y reemplazan lo ya cargado con el mismo ID.</p>
              <input ref={fileRef} type="file" multiple hidden accept=".xlsx,.docx,.pdf,.txt,.md,.zip" onChange={(e) => { upload(e.target.files); e.target.value = ""; }} aria-label="Subir plantillas" />
              <button className="btn w-full" style={{ background: "rgb(var(--acc))" }} disabled={busy} onClick={() => fileRef.current?.click()}>{busy ? "Importando…" : "Elegir archivos o ZIP"}</button>
              {!!reports.length && (
                <ul className="mt-3 max-h-64 space-y-1.5 overflow-auto text-xs" aria-label="Resultado de la importación">
                  {reports.map((r, i) => (
                    <li key={i} className={`rounded-lg border p-2 ${r.warning ? "border-acc2/60" : r.ok ? "border-ok/40" : "border-bad/50"}`}>
                      <div className="font-semibold">{r.warning ? "⚠" : r.ok ? "✓" : "✕"} {r.filename}</div>
                      {r.warning ? <ul className="mt-1 list-disc pl-4 text-mut">{r.items.map((w) => <li key={w}>{w}</li>)}</ul> : <div className="text-mut">{r.ok ? `${r.kind}: ${r.items.join(" · ")}` : r.error}</div>}
                    </li>))}
                </ul>
              )}
            </section>
          )}
          {canEdit ? (
            <section className="card" aria-label="Nuevo proyecto">
              <h2 className="mb-3 font-display text-lg font-bold">Nuevo proyecto</h2>
              <form onSubmit={create} className="space-y-3">
                <Field label="Nombre"><input className="input" required minLength={2} maxLength={80} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="PIMS Universidad…" /></Field>
                <Field label="Descripción (opcional)"><textarea className="input" rows={2} maxLength={500} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field>
                <Field label="Base de plantillas" hint={preset?.description}>
                  <select className="input" value={f.preset} onChange={(e) => setF({ ...f, preset: e.target.value })}>
                    {presets.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                  </select>
                </Field>
                <button className="btn w-full" style={{ background: "rgb(var(--acc))" }} disabled={busy}>{busy ? "Creando…" : "Crear proyecto"}</button>
              </form>
            </section>
          ) : <p className="card text-sm text-mut" role="note">{t("common.readonly")}</p>}
        </div>
      </div>
      <Toast msg={msg} />
    </>
  );
}
