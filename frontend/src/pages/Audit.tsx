import { useMemo, useState } from "react";
import { ErrorBox, PageHeader, Spinner } from "../components/ui";
import { api } from "../lib/api";
import { useAsync } from "../lib/hooks";
import { useI18n } from "../lib/i18n";
import type { AuditResult } from "../lib/types";
import { MATURITY, heat } from "../lib/utils";

export default function Audit() {
  const { t } = useI18n();
  const soa = useAsync(api.soa);
  const [id, setId] = useState("8.13");
  const [res, setRes] = useState<AuditResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [done, setDone] = useState<Set<number>>(new Set());
  const [q, setQ] = useState("");

  const options = useMemo(() => (soa.data?.rows ?? []).filter((r) => !q || `${r.id} ${r.name}`.toLowerCase().includes(q.toLowerCase())), [soa.data, q]);
  const run = async () => {
    setBusy(true); setErr(""); setDone(new Set());
    try { setRes(await api.audit(id)); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  if (soa.loading && !soa.data) return <Spinner />;
  if (soa.error) return <ErrorBox error={soa.error} onRetry={soa.reload} />;
  const pct = res ? Math.round((100 * done.size) / res.evidence.length) : 0;
  const tone = res && res.maturity <= 1 ? "border-bad/60 bg-bad/10" : res && res.maturity === 2 ? "border-fis/60 bg-fis/10" : "border-ok/60 bg-ok/10";

  return (
    <>
      <PageHeader title={t("audit.title")} subtitle="Elige un control y recibe preguntas como las haría un auditor, un checklist de evidencias y el hallazgo probable según tu madurez declarada." />
      <section className="card mb-4 flex flex-wrap items-end gap-3">
        <label className="min-w-[180px] flex-1 text-sm font-semibold">Filtrar<input className="input mt-1" value={q} onChange={(e) => setQ(e.target.value)} placeholder="respaldo, 5.24…" /></label>
        <label className="min-w-[260px] flex-[2] text-sm font-semibold">Control<select className="input mt-1" value={id} onChange={(e) => setId(e.target.value)}>{options.map((r) => <option key={r.id} value={r.id}>{r.id} · {r.name}</option>)}</select></label>
        <button className="btn" onClick={run} disabled={busy}>{busy ? "Generando…" : "Simular auditoría"}</button>
      </section>
      {err && <ErrorBox error={err} />}
      {res && (
        <div className="grid gap-4 lg:grid-cols-[1.3fr_1fr]">
          <section className="card" aria-label="Preguntas del auditor">
            <div className={`mb-4 rounded-xl border p-3 text-sm ${tone}`} role="note"><span className="font-bold">Hallazgo probable: </span>{res.finding}
              <span className="ml-2 inline-flex items-center gap-1 text-xs text-mut"><span className="h-2.5 w-2.5 rounded-full" style={{ background: heat(res.maturity) }} aria-hidden />madurez {res.maturity}/{res.target} · {MATURITY[res.maturity]}</span></div>
            <h2 className="font-display text-lg font-bold">Preguntas para {res.control.id} {res.control.name}</h2>
            <ol className="mt-3 space-y-2">{res.questions.map((q, i) => <li key={i} className="rounded-r-xl border-l-4 border-acc bg-line/5 px-3 py-2.5">{q}</li>)}</ol>
            <p className="mt-3 text-xs text-mut">Generado por {res.engine === "gemini" ? "Gemini" : "plantillas internas"}.</p>
          </section>
          <section className="card" aria-label="Checklist de evidencias">
            <h2 className="font-display text-lg font-bold">Checklist de evidencias</h2>
            <div className="my-2 h-2 overflow-hidden rounded-full bg-line/15" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label="Evidencias reunidas"><div className="h-full bg-ok transition-all" style={{ width: `${pct}%` }} /></div>
            <p className="mb-2 text-xs text-mut">{done.size} de {res.evidence.length} reunidas</p>
            <ul className="space-y-1">{res.evidence.map((e, i) => (
              <li key={i}><label className="flex cursor-pointer items-start gap-2 rounded-lg p-1.5 hover:bg-line/10"><input type="checkbox" className="mt-1" checked={done.has(i)} onChange={() => { const s = new Set(done); s.has(i) ? s.delete(i) : s.add(i); setDone(s); }} /><span className={done.has(i) ? "text-mut line-through" : ""}>{e}</span></label></li>))}</ul>
          </section>
        </div>
      )}
    </>
  );
}
