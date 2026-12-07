import { useRef, useState } from "react";
import { ErrorBox, PageHeader, Spinner, Toast } from "../components/ui";
import { api, download } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useAsync, useToast } from "../lib/hooks";
import { useI18n } from "../lib/i18n";
import type { DiffItem } from "../lib/types";
import { FIELD_LABEL, fmtDate, fmtVal } from "../lib/utils";

export default function Versions() {
  const { t } = useI18n();
  const { canEdit, isAdmin } = useAuth();
  const { data, error, loading, reload } = useAsync(api.versions);
  const { msg, show } = useToast();
  const [label, setLabel] = useState("");
  const [a, setA] = useState("");
  const [b, setB] = useState("current");
  const [diff, setDiff] = useState<DiffItem[] | null>(null);
  const file = useRef<HTMLInputElement>(null);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    try { await api.snapshot(label); setLabel(""); show("Versión guardada"); reload(); } catch (x) { show((x as Error).message); }
  };
  const compare = async () => { try { setDiff((await api.diff(a, b)).changes); } catch (e) { show((e as Error).message); } };
  const backup = async () => {
    const blob = new Blob([JSON.stringify(await api.backup(), null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    Object.assign(document.createElement("a"), { href: url, download: `respaldo-soa-${new Date().toISOString().slice(0, 10)}.json` }).click();
    URL.revokeObjectURL(url);
  };
  const restore = async (f?: File) => {
    if (!f) return;
    try { const r = await api.restore(JSON.parse(await f.text())); show(`Restaurados ${r.restored_controls} controles`); reload(); } catch (e) { show((e as Error).message); }
  };

  const exp = (path: string, name: string) => download(path, name).catch((e) => show(e.message));
  if (loading && !data) return <Spinner />;
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />;

  return (
    <>
      <PageHeader title={t("versions.title")} subtitle="Guarda instantáneas del SoA, compara cambios entre versiones y exporta los informes." />
      <div className="grid gap-4 lg:grid-cols-2">
        <section className="card" aria-label="Exportaciones">
          <h2 className="mb-3 font-display text-lg font-bold">Exportar</h2>
          <div className="flex flex-wrap gap-2">
            <button className="btn" onClick={() => exp("/export/soa.xlsx", "SoA.xlsx")}>SoA (XLSX)</button>
            <button className="btn" onClick={() => exp("/export/soa.pdf", "SoA.pdf")}>SoA (PDF)</button>
            <button className="btn" onClick={() => exp("/export/gaps.pdf", "Informe-brechas.pdf")}>Brechas y hallazgos (PDF)</button>
          </div>
          {canEdit && (
            <>
              <h3 className="mb-1 mt-5 font-bold">Respaldo en JSON</h3>
              <p className="mb-2 text-xs text-mut">Los planes gratuitos pueden reiniciar el disco del servidor. Descarga un respaldo con regularidad.</p>
              <div className="flex flex-wrap gap-2">
                <button className="btn-ghost" onClick={() => backup().catch((e) => show(e.message))}>Descargar respaldo</button>
                {isAdmin && <><button className="btn-ghost" onClick={() => file.current?.click()}>Restaurar respaldo</button><input ref={file} type="file" accept="application/json" hidden aria-label="Archivo de respaldo" onChange={(e) => { restore(e.target.files?.[0]); e.target.value = ""; }} /></>}
              </div>
            </>
          )}
        </section>
        <section className="card" aria-label="Nueva versión">
          <h2 className="mb-3 font-display text-lg font-bold">Guardar versión</h2>
          {canEdit ? (
            <form onSubmit={save} className="flex gap-2"><label className="sr-only" htmlFor="vl">Nombre de la versión</label>
              <input id="vl" className="input" required maxLength={100} placeholder="Ej.: Revisión trimestral Q4" value={label} onChange={(e) => setLabel(e.target.value)} /><button className="btn">Guardar</button></form>
          ) : <p className="text-sm text-mut">{t("common.readonly")}</p>}
          <ul className="mt-4 space-y-2">{data.map((s) => <li key={s.id} className="flex items-center justify-between rounded-xl border border-line/15 p-2.5 text-sm"><span><strong>{s.label}</strong><span className="block text-xs text-mut">{fmtDate(s.created_at)} · {s.created_by}</span></span><span className="chip">{s.compliance}%</span></li>)}
            {!data.length && <li className="text-sm text-mut">Aún no hay versiones guardadas.</li>}</ul>
        </section>
      </div>

      <section className="card mt-4" aria-label="Comparar versiones">
        <h2 className="mb-3 font-display text-lg font-bold">Historial y diferencias</h2>
        <div className="flex flex-wrap items-end gap-3 text-sm">
          <label>Desde<select className="input mt-1" value={a} onChange={(e) => setA(e.target.value)}><option value="">Elige una versión…</option>{data.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}</select></label>
          <label>Hasta<select className="input mt-1" value={b} onChange={(e) => setB(e.target.value)}><option value="current">Estado actual</option>{data.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}</select></label>
          <button className="btn" disabled={!a} onClick={compare}>Comparar</button>
        </div>
        {diff && (diff.length ? (
          <div className="mt-4 overflow-x-auto"><table className="w-full"><thead><tr><th className="th" scope="col">Control</th><th className="th" scope="col">Cambios</th></tr></thead>
            <tbody>{diff.map((d) => <tr key={d.control_id}><td className="td font-semibold">{d.control_id} {d.name}</td>
              <td className="td">{Object.entries(d.changes).map(([k, [o, n]]) => <span key={k} className="chip mr-1.5"><strong>{FIELD_LABEL[k] ?? k}</strong> <span className="text-bad line-through">{fmtVal(o)}</span> → <span className="text-ok">{fmtVal(n)}</span></span>)}</td></tr>)}</tbody></table></div>
        ) : <p className="mt-4 text-sm text-mut">No hay diferencias entre esas versiones.</p>)}
      </section>
      <Toast msg={msg} />
    </>
  );
}
