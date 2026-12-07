import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import type { Evidence } from "../lib/types";
import { MATURITY, PRIORITY, domainColor } from "../lib/utils";
import { Badge, ErrorBox, Spinner } from "./ui";

type Detail = Awaited<ReturnType<typeof api.control>>;

export function ControlPanel({ id, onClose, onChanged, onNavigate }: { id: string; onClose: () => void; onChanged?: () => void; onNavigate?: (id: string) => void }) {
  const { canEdit } = useAuth();
  const [d, setD] = useState<Detail | null>(null);
  const [ev, setEv] = useState<Evidence[]>([]);
  const [err, setErr] = useState("");
  const [form, setForm] = useState({ title: "", url: "", note: "" });
  const closeRef = useRef<HTMLButtonElement>(null);

  const load = useCallback(() => {
    setErr("");
    Promise.all([api.control(id), api.evidence(id)]).then(([c, e]) => { setD(c); setEv(e); }).catch((e) => setErr(e.message));
  }, [id]);
  useEffect(load, [load]);
  useEffect(() => {
    closeRef.current?.focus();
    const h = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose, id]);

  const patch = async (p: Parameters<typeof api.updateSoa>[1]) => {
    try { await api.updateSoa(id, p); load(); onChanged?.(); } catch (e) { setErr((e as Error).message); }
  };
  const addEv = async (e: React.FormEvent) => {
    e.preventDefault();
    try { await api.addEvidence(id, form); setForm({ title: "", url: "", note: "" }); load(); onChanged?.(); } catch (x) { setErr((x as Error).message); }
  };

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-black/50" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <aside role="dialog" aria-modal="true" aria-label={`Detalle del control ${id}`} className="h-full w-full max-w-md overflow-y-auto border-l border-line/20 bg-bg p-5 shadow-2xl">
        <div className="mb-3 flex items-start justify-between gap-3">
          <div>
            {d && <Badge className="mb-1" ><span className="h-2 w-2 rounded-full" style={{ background: domainColor(d.domain) }} aria-hidden />{d.domain_label}</Badge>}
            <h2 className="font-display text-2xl font-extrabold">{id} {d?.name}</h2>
          </div>
          <button ref={closeRef} className="btn-ghost !px-3" onClick={onClose} aria-label="Cerrar detalle">✕</button>
        </div>
        {err && <ErrorBox error={err} />}
        {!d && !err && <Spinner />}
        {d && (
          <div className="space-y-5 text-sm">
            <p className="text-mut">{d.summary}</p>
            <div className="flex flex-wrap gap-1.5">
              <Badge>{d.tipo}</Badge>
              {d.is_new ? <Badge className="border-acc2/60 text-acc2">Nuevo en 2022</Badge> : d.refs2013.map((r) => <Badge key={r}>{r}</Badge>)}
              {d.frameworks.nist && <Badge title={d.frameworks.nist_name ?? ""}>NIST {d.frameworks.nist}</Badge>}
              {d.frameworks.cis.map((c) => <Badge key={c.id} title={c.name}>CIS {c.id}</Badge>)}
            </div>

            {d.extra && Object.values(d.extra).some((v) => (Array.isArray(v) ? v.length : v)) && (
              <section aria-label="Datos de la plantilla" className="card !p-4">
                <h3 className="mb-2 font-bold">Datos de la plantilla{d.extra.fuente ? ` · ${d.extra.fuente}` : ""}</h3>
                <dl className="space-y-1.5 text-xs">
                  {([["Objetivo de control", d.extra.objetivo], ["Estado de implementación", d.extra.estado], ["Evidencia / fuente", d.extra.evidencia], ["Riesgos vinculados", d.extra.riesgos?.join(", ")], ["Actividades del plan", d.extra.plan?.join(", ")], ["Documento del sistema", d.extra.documento], ["Expediente (guía)", d.extra.expediente], ["Orientación", d.extra.orientacion], ["Base normativa", d.extra.articulos]] as [string, string | undefined][])
                    .filter(([, v]) => v).map(([k, v]) => <div key={k}><dt className="font-semibold text-mut">{k}</dt><dd>{v}</dd></div>)}
                </dl>
              </section>
            )}

            <section aria-label="Estado en el SoA" className="card !p-4">
              <h3 className="mb-2 font-bold">Estado en el SoA</h3>
              <label className="mb-3 flex items-center gap-2">
                <input type="checkbox" checked={d.applicable} disabled={!canEdit} onChange={(e) => patch({ applicable: e.target.checked })} /> Aplicable
              </label>
              <div className="mb-1 font-semibold">Madurez: {d.maturity}/5 · {MATURITY[d.maturity]}</div>
              <div className="flex gap-1" role="group" aria-label="Nivel de madurez">
                {MATURITY.map((_, m) => (
                  <button key={m} disabled={!canEdit || !d.applicable} onClick={() => patch({ maturity: m })} aria-pressed={d.maturity === m}
                    className={`h-9 flex-1 rounded-lg border text-sm font-bold disabled:opacity-50 ${d.maturity === m ? "border-acc bg-acc text-white" : "border-line/25"}`}>{m}</button>
                ))}
              </div>
              <p className="mt-2 text-xs text-mut">Objetivo {d.target}. Brecha: {Math.max(0, d.target - d.maturity)}.
                {d.maturity >= d.target ? <span className={`ml-2 ${PRIORITY.ok.cls} chip`}>Cumple</span> : null}</p>
            </section>

            <section aria-label="Relaciones en el grafo">
              <h3 className="mb-2 font-bold">Relaciones en el grafo</h3>
              <ul className="space-y-1">
                {d.neighbors.map((n, i) => (
                  <li key={i} className="flex items-center gap-2">
                    <span className="chip">{n.direction === "out" ? "→" : "←"} {n.rel.replace("_", " ")}</span>
                    {n.type === "control" && onNavigate
                      ? <button className="text-left font-semibold text-acc underline-offset-2 hover:underline" onClick={() => onNavigate(n.id)}>{n.id} {n.label}</button>
                      : <span>{n.type !== "control" ? n.label : `${n.id} ${n.label}`}</span>}
                  </li>
                ))}
                {!d.neighbors.length && <li className="text-mut">Sin relaciones registradas.</li>}
              </ul>
            </section>

            <section aria-label="Evidencias">
              <h3 className="mb-2 font-bold">Evidencias ({ev.length})</h3>
              <ul className="space-y-2">
                {ev.map((e) => (
                  <li key={e.id} className="rounded-xl border border-line/15 p-2.5">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="font-semibold">{e.url ? <a className="text-acc underline" href={e.url} target="_blank" rel="noopener noreferrer">{e.title}</a> : e.title}</div>
                        {e.note && <div className="text-xs text-mut">{e.note}</div>}
                      </div>
                      {canEdit && <button className="text-xs text-bad" onClick={async () => { await api.delEvidence(e.id); load(); onChanged?.(); }} aria-label={`Eliminar evidencia ${e.title}`}>Eliminar</button>}
                    </div>
                  </li>
                ))}
              </ul>
              {canEdit && (
                <form onSubmit={addEv} className="mt-3 space-y-2">
                  <input className="input" required maxLength={160} placeholder="Título de la evidencia" aria-label="Título" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
                  <input className="input" type="url" maxLength={500} placeholder="Enlace (https://…) opcional" aria-label="Enlace" value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })} />
                  <input className="input" maxLength={500} placeholder="Nota opcional" aria-label="Nota" value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} />
                  <button className="btn" type="submit">Adjuntar evidencia</button>
                </form>
              )}
            </section>
          </div>
        )}
      </aside>
    </div>
  );
}
