import { useState } from "react";
import { ErrorBox, PageHeader, Spinner } from "../components/ui";
import { api } from "../lib/api";
import { useAsync } from "../lib/hooks";
import { SourceList } from "../components/Sources";
import { RichText } from "../lib/rich";
import type { AgentRunResult, TraceStep } from "../lib/types";

const EXAMPLES = [
  "Prepara la auditoría del dominio tecnológico",
  "Revisa la privacidad de datos personales (PIMS)",
  "Plan de cierre de las 5 brechas principales",
  "Control de calidad del SoA",
  "Haz el cierre de ciclo completo",
  "¿Qué es el SoA y qué controles son nuevos en 2022?",
];
const STATUS: Record<TraceStep["status"], { icon: string; cls: string; label: string }> = {
  ok: { icon: "✔", cls: "text-ok", label: "correcto" },
  error: { icon: "✖", cls: "text-bad", label: "error" },
  denegado: { icon: "⛔", cls: "text-fis", label: "denegado por rol" },
  omitido: { icon: "–", cls: "text-mut", label: "omitido" },
};
const AGENT_LABEL: Record<string, string> = { normativo: "Normativo", analista: "Analista", auditor: "Auditor", archivista: "Trazabilidad", orquestador: "Orquestador" };
const noCite = () => undefined;

export default function Agent() {
  const cat = useAsync(api.agentCatalog);
  const [goal, setGoal] = useState(EXAMPLES[0]);
  const [skill, setSkill] = useState("");
  const [res, setRes] = useState<AgentRunResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [srcFocus, setSrcFocus] = useState(0);

  const run = async () => {
    setBusy(true); setErr(""); setRes(null); setOpen(null);
    try { setRes(await api.agentRun(goal, skill)); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  const download = () => {
    if (!res) return;
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([res.report], { type: "text/markdown" })), download: `informe-${res.skill}.md` });
    document.body.append(a); a.click(); a.remove();
  };

  return (
    <>
      <PageHeader title="Agente orquestador" subtitle="Escribe una meta. El orquestador elige un skill, lo ejecuta con agentes especializados y te deja la traza de cada paso." />
      <section className="card mb-4" aria-label="Meta del agente">
        <label className="text-sm font-semibold" htmlFor="goal">Meta</label>
        <textarea id="goal" className="input mt-1 min-h-[72px]" maxLength={500} value={goal} onChange={(e) => setGoal(e.target.value)} />
        <div className="mt-2 flex flex-wrap gap-2" role="group" aria-label="Ejemplos">
          {EXAMPLES.map((e) => <button key={e} type="button" className="chip hover:bg-line/10" onClick={() => setGoal(e)}>{e}</button>)}
        </div>
        <div className="mt-3 flex flex-wrap items-end gap-3">
          <label className="min-w-[240px] text-sm font-semibold">Skill
            <select className="input mt-1" value={skill} onChange={(e) => setSkill(e.target.value)}>
              <option value="">Automático (por disparadores)</option>
              {cat.data?.skills.map((s) => <option key={s.name} value={s.name}>{s.title}</option>)}
            </select>
          </label>
          <button className="btn" onClick={run} disabled={busy || goal.trim().length < 3}>{busy ? "Ejecutando…" : "Ejecutar agente"}</button>
        </div>
      </section>
      {err && <ErrorBox error={err} />}
      {busy && <Spinner label="Los agentes están trabajando…" />}

      {res && (
        <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
          <section className="card" aria-label="Resultado" aria-live="polite">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-display text-lg font-bold">{res.title}</h2>
              <span className="chip">{res.engine === "gemini" ? "resumen con Gemini" : "modo determinista"}</span>
              <span className="chip">{res.ms} ms</span>
            </div>
            <p className="mt-1 text-xs text-mut">Skill activado: <b>{res.skill}</b> — {res.why}. Parámetros: {Object.entries(res.params).filter(([, v]) => v !== null && v !== "").map(([k, v]) => `${k}=${v}`).join(", ") || "ninguno"}.</p>
            <div className="mt-3 rounded-xl border border-acc/40 bg-acc/10 p-3 text-sm"><RichText text={res.summary} onCite={(n) => setSrcFocus(n)} /></div>
            <SourceList sources={res.sources ?? []} focus={srcFocus} />
            <ol className="mt-4 space-y-2">
              {res.trace.map((t, i) => t.group ? (
                <li key={i} className="pt-2 font-display text-sm font-bold uppercase tracking-wide text-mut">{t.title}</li>
              ) : (
                <li key={i} className="rounded-xl border border-line/15 p-3">
                  <button type="button" className="flex w-full items-center gap-2 text-left" aria-expanded={open === t.step} onClick={() => setOpen(open === t.step ? null : t.step)}>
                    <span className={`${STATUS[t.status].cls} font-bold`} aria-label={STATUS[t.status].label}>{STATUS[t.status].icon}</span>
                    <span className="flex-1 text-sm font-semibold">{t.title}</span>
                    <span className="chip">{AGENT_LABEL[t.agent] ?? t.agent}</span>
                    <code className="hidden text-xs text-mut sm:inline">{t.tool}</code>
                    <span className="text-xs text-mut">{t.ms} ms</span>
                  </button>
                  {open === t.step && <div className="mt-2 border-t border-line/10 pt-2 text-sm"><RichText text={t.summary} onCite={noCite} /></div>}
                </li>
              ))}
            </ol>
            <button className="btn-ghost mt-4" onClick={download}>Descargar informe (.md)</button>
          </section>

          <section className="card" aria-label="Cómo se ejecutó">
            <h2 className="font-display text-lg font-bold">Flujo ejecutado</h2>
            <p className="mb-2 text-xs text-mut">Cada paso usa solo las herramientas de su agente. Una escritura sin permiso se deniega y el flujo continúa.</p>
            <ol className="space-y-1 text-sm">{res.trace.filter((t) => !t.group).map((t, i) => (
              <li key={i} className="flex items-center gap-2"><span className={STATUS[t.status].cls}>{STATUS[t.status].icon}</span><span className="text-mut">{AGENT_LABEL[t.agent] ?? t.agent}</span><span aria-hidden>→</span><code className="text-xs">{t.tool}</code></li>))}</ol>
          </section>
        </div>
      )}

      <h2 className="mb-2 mt-8 font-display text-xl font-bold">Diseño del agente</h2>
      {cat.loading && !cat.data && <Spinner />}
      {cat.error && <ErrorBox error={cat.error} onRetry={cat.reload} />}
      {cat.data && (
        <>
          <div className="grid gap-3 md:grid-cols-2">
            {cat.data.agents.map((a) => (
              <article key={a.id} className="card text-sm">
                <h3 className="font-display text-base font-bold">{a.name}</h3>
                <dl className="mt-2 space-y-1">
                  <div><dt className="inline font-semibold">Objetivo: </dt><dd className="inline">{a.objective}</dd></div>
                  <div><dt className="inline font-semibold">Datos: </dt><dd className="inline">{a.data}</dd></div>
                  <div><dt className="inline font-semibold">Contexto: </dt><dd className="inline">{a.context}</dd></div>
                </dl>
                <div className="mt-2 flex flex-wrap gap-1.5">{a.tools.map((t) => <code key={t} className="chip">{t}</code>)}</div>
              </article>
            ))}
          </div>
          <article className="card mt-3 text-sm">
            <h3 className="font-display text-base font-bold">{cat.data.orchestrator.name}</h3>
            <p className="mt-1">{cat.data.orchestrator.objective}</p>
            <ul className="mt-2 list-disc space-y-1 pl-5">{cat.data.orchestrator.policy.map((p) => <li key={p}>{p}</li>)}</ul>
          </article>
          <h3 className="mb-2 mt-5 font-display text-lg font-bold">Skills disponibles</h3>
          <div className="grid gap-3 md:grid-cols-2">
            {cat.data.skills.map((s) => (
              <article key={s.name} className="card text-sm">
                <h4 className="font-display text-base font-bold">{s.title}</h4>
                <p className="text-mut">{s.description}</p>
                <p className="mt-1 text-xs"><b>Se activa con:</b> {s.triggers.slice(0, 6).join(", ")}</p>
                <ol className="mt-2 list-decimal space-y-0.5 pl-5">{s.steps.map((st) => <li key={st.id}>{st.title}{st.agent && <span className="text-mut"> · {AGENT_LABEL[st.agent]}</span>}{st.for_each && <span className="text-mut"> · por cada elemento</span>}</li>)}</ol>
              </article>
            ))}
          </div>
        </>
      )}
    </>
  );
}
