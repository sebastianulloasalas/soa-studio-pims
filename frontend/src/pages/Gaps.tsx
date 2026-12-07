import { useMemo, useState } from "react";
import { ControlPanel } from "../components/ControlPanel";
import { Heatmap } from "../components/Heatmap";
import { ErrorBox, PageHeader, Spinner, Toast } from "../components/ui";
import { api, download } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useAsync, useToast } from "../lib/hooks";
import { useI18n } from "../lib/i18n";
import { MATURITY, PRIORITY, domainsOf, heat } from "../lib/utils";

export default function Gaps() {
  const { t } = useI18n();
  const { canEdit } = useAuth();
  const soa = useAsync(api.soa);
  const gaps = useAsync(api.gaps);
  const { msg, show } = useToast();
  const [sel, setSel] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [prio, setPrio] = useState("");

  const reload = () => { soa.reload(); gaps.reload(); };
  const row = soa.data?.rows.find((r) => r.id === sel);
  const list = useMemo(() => (gaps.data ?? []).filter((g) => g.gap > 0 && (!prio || g.priority === prio)), [gaps.data, prio]);
  const matrix = useMemo(() => domainsOf(soa.data?.rows ?? []).map(({ key: d, label }) => ({ d, label, counts: MATURITY.map((_, m) => (soa.data?.rows ?? []).filter((r) => r.domain === d && r.applicable && r.maturity === m).length) })), [soa.data]);

  const setM = async (m: number) => {
    if (!row) return;
    try { await api.updateSoa(row.id, { maturity: m }); show(`${row.id} → madurez ${m}`); reload(); } catch (e) { show((e as Error).message); }
  };

  if ((soa.loading && !soa.data) || (gaps.loading && !gaps.data)) return <Spinner />;
  if (soa.error || gaps.error || !soa.data) return <ErrorBox error={soa.error || gaps.error} onRetry={reload} />;

  return (
    <>
      <PageHeader title={t("gaps.title")} subtitle="Mapa de madurez por control (0–5) y lista priorizada. La prioridad combina la brecha con cuántas amenazas y activos cubre el control en el grafo."
        actions={<button className="btn" onClick={() => download("/export/gaps.pdf", "Informe-brechas.pdf").catch((e) => show(e.message))}>Informe de brechas (PDF)</button>} />
      <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <section className="card" aria-label="Mapa de calor">
          <h2 className="mb-3 font-display text-lg font-bold">Mapa de calor de madurez</h2>
          <Heatmap rows={soa.data.rows} selected={sel} onSelect={setSel} />
        </section>
        <div className="space-y-4">
          <section className="card" aria-live="polite" aria-label="Control seleccionado">
            {!row ? <p className="text-sm text-mut">Selecciona una celda para ver o ajustar la madurez del control.</p> : (
              <>
                <h2 className="font-display text-lg font-bold">{row.id} {row.name}</h2>
                <p className="mt-1 text-sm text-mut">{row.summary}</p>
                {row.applicable ? (
                  <div className="mt-3 flex gap-1" role="group" aria-label="Nivel de madurez">
                    {MATURITY.map((_, m) => <button key={m} disabled={!canEdit} onClick={() => setM(m)} aria-pressed={row.maturity === m} aria-label={`Madurez ${m}, ${MATURITY[m]}`}
                      className="h-10 flex-1 rounded-lg text-sm font-bold text-white disabled:opacity-60" style={{ background: heat(m), outline: row.maturity === m ? "3px solid rgb(var(--acc2))" : "none", outlineOffset: 2 }}>{m}</button>)}
                  </div>
                ) : <p className="mt-3 text-sm font-semibold">Control no aplicable.</p>}
                <button className="btn-ghost mt-3" onClick={() => setOpen(row.id)}>Ver detalle y evidencias</button>
              </>
            )}
          </section>
          <section className="card" aria-label="Matriz tema por nivel">
            <h2 className="mb-2 font-display text-lg font-bold">Matriz tema × nivel</h2>
            <div className="overflow-x-auto"><table className="w-full text-center text-sm"><thead><tr><th className="th" scope="col">Tema</th>{MATURITY.map((_, i) => <th key={i} className="th text-center" scope="col">{i}</th>)}</tr></thead>
              <tbody>{matrix.map(({ d, label, counts }) => <tr key={d}><th scope="row" className="td text-left font-semibold">{label}</th>{counts.map((n, i) => <td key={i} className="td"><span className="inline-block min-w-[1.8rem] rounded-md px-1 py-0.5 font-bold text-white" style={{ background: n ? heat(i) : "transparent", color: n ? "#fff" : "rgb(var(--mut))" }}>{n}</span></td>)}</tr>)}</tbody></table></div>
          </section>
        </div>
      </div>

      <section className="card mt-4" aria-label="Prioridades">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-lg font-bold">Prioridades de cierre ({list.length})</h2>
          <label className="text-sm">Prioridad <select className="input !w-auto" value={prio} onChange={(e) => setPrio(e.target.value)}><option value="">Todas</option>{["critica", "alta", "media", "baja"].map((p) => <option key={p} value={p}>{PRIORITY[p].label}</option>)}</select></label>
        </div>
        <div className="overflow-x-auto"><table className="w-full">
          <thead><tr>{["Prioridad", "Control", "Madurez", "Brecha", "Impacto", "Acción sugerida"].map((h) => <th key={h} className="th" scope="col">{h}</th>)}</tr></thead>
          <tbody>{list.map((g) => (
            <tr key={g.id}><td className="td"><span className={`chip ${PRIORITY[g.priority].cls}`}>{PRIORITY[g.priority].label}</span></td>
              <td className="td"><button className="text-left font-semibold hover:text-acc" onClick={() => setOpen(g.id)}>{g.id} {g.name}</button></td>
              <td className="td">{g.maturity}/{g.target}</td><td className="td font-bold">{g.gap}</td><td className="td" title="Amenazas y activos que cubre">{g.impact}</td><td className="td min-w-[260px] text-mut">{g.action}</td></tr>))}</tbody>
        </table></div>
        {!list.length && <p className="p-4 text-center text-mut">No hay brechas con ese filtro.</p>}
      </section>
      {open && <ControlPanel id={open} onClose={() => setOpen(null)} onChanged={reload} onNavigate={setOpen} />}
      <Toast msg={msg} />
    </>
  );
}
