import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ControlPanel } from "../components/ControlPanel";
import { ErrorBox, PageHeader, Spinner } from "../components/ui";
import { api } from "../lib/api";
import { useAsync } from "../lib/hooks";
import { useI18n } from "../lib/i18n";
import { useColors } from "../lib/theme";
import { MATURITY, PRIORITY, fmtDate, heat } from "../lib/utils";

export default function Dashboard() {
  const { t } = useI18n();
  const c = useColors();
  const { data: d, error, loading, reload } = useAsync(api.dashboard);
  const [open, setOpen] = useState<string | null>(null);
  if (loading && !d) return <Spinner />;
  if (error || !d) return <ErrorBox error={error} onRetry={reload} />;

  const kpis = [
    [`${d.applicable}/${d.total}`, t("dash.applicable"), "acc2"], [String(d.gaps_open), t("dash.gaps"), "acc"],
    [String(d.critical), t("dash.critical"), "bad"], [String(d.with_evidence), "Con evidencias adjuntas", "ok"],
  ] as const;
  const evo = d.evolution.map((s) => ({ name: `${s.label} · ${fmtDate(s.created_at)}`, value: s.compliance }));
  const dist = d.distribution.map((n, i) => ({ name: `${i}`, label: MATURITY[i], n }));
  const radar = d.domains.map((x) => ({ domain: x.label, value: x.avg_maturity }));
  const tip = { background: c.bg, border: `1px solid ${c.mut}`, borderRadius: 12, color: c.ink };

  return (
    <>
      <PageHeader title={t("dash.title")} subtitle="Cumplimiento calculado contra el nivel objetivo de cada control aplicable." />
      <section className="card mb-4 flex flex-wrap items-center justify-center gap-8 !p-7">
        <div role="img" aria-label={`Cumplimiento global ${d.compliance} por ciento`} className="grid h-44 w-44 place-items-center rounded-full" style={{ background: `conic-gradient(${c.acc2} ${d.compliance}%, ${c.line}22 0)` }}>
          <div className="grid h-[8.2rem] w-[8.2rem] place-items-center rounded-full bg-bg2 text-center"><div><div className="font-display text-4xl font-extrabold">{d.compliance}%</div><div className="text-xs text-mut">{t("dash.compliance")}</div></div></div>
        </div>
        <div className="max-w-md">
          <h2 className="font-display text-2xl font-extrabold">{d.compliance >= 80 ? "Vas encaminado a la certificación" : d.compliance >= 50 ? "Hay base, falta cerrar brechas" : "El SGSI está en construcción"}</h2>
          <p className="mt-2 text-sm text-mut">{d.gaps_open} controles están por debajo de su objetivo y {d.critical} son críticos. {d.without_justification > 0 && <span className="font-semibold text-bad">{d.without_justification} exclusiones no tienen justificación.</span>}</p>
        </div>
      </section>

      <section className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4" aria-label="Indicadores">
        {kpis.map(([v, l, col]) => (
          <div key={l} className="card"><div className="font-display text-4xl font-extrabold" style={{ color: c[col] }}>{v}</div><div className="text-sm text-mut">{l}</div></div>
        ))}
      </section>

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="card" aria-label={t("dash.byDomain")}>
          <h2 className="mb-2 font-display text-lg font-bold">{t("dash.byDomain")}</h2>
          <div style={{ height: 270 }} role="img" aria-label={`Madurez media: ${d.domains.map((x) => `${x.label} ${x.avg_maturity}`).join(", ")}`}>
            <ResponsiveContainer><RadarChart data={radar}><PolarGrid stroke={c.mut} strokeOpacity={0.35} /><PolarAngleAxis dataKey="domain" tick={{ fill: c.ink, fontSize: 12 }} /><PolarRadiusAxis domain={[0, 5]} tick={{ fill: c.mut, fontSize: 10 }} />
              <Radar dataKey="value" stroke={c.acc2} fill={c.acc2} fillOpacity={0.35} /><Tooltip contentStyle={tip} /></RadarChart></ResponsiveContainer>
          </div>
          <table className="sr-only"><caption>Madurez media por tema</caption><tbody>{d.domains.map((x) => <tr key={x.key}><th>{x.label}</th><td>{x.avg_maturity}</td></tr>)}</tbody></table>
        </section>

        <section className="card" aria-label={t("dash.distribution")}>
          <h2 className="mb-2 font-display text-lg font-bold">{t("dash.distribution")}</h2>
          <div style={{ height: 270 }} role="img" aria-label={`Controles por nivel de madurez: ${dist.map((x) => `${x.label} ${x.n}`).join(", ")}`}>
            <ResponsiveContainer><BarChart data={dist}><CartesianGrid stroke={c.mut} strokeOpacity={0.2} vertical={false} /><XAxis dataKey="name" tick={{ fill: c.ink }} /><YAxis allowDecimals={false} tick={{ fill: c.mut }} />
              <Tooltip contentStyle={tip} labelFormatter={(l) => `Nivel ${l} · ${MATURITY[Number(l)]}`} formatter={(v) => [`${v} controles`, ""]} />
              <Bar dataKey="n" radius={[6, 6, 0, 0]}>{dist.map((_, i) => <Cell key={i} fill={heat(i)} />)}</Bar></BarChart></ResponsiveContainer>
          </div>
        </section>

        <section className="card" aria-label={t("dash.evolution")}>
          <h2 className="mb-2 font-display text-lg font-bold">{t("dash.evolution")}</h2>
          {evo.length < 2 ? <p className="py-10 text-center text-sm text-mut">Guarda versiones del SoA en «Versiones y reportes» para ver aquí la evolución en el tiempo.</p> : (
            <div style={{ height: 250 }} role="img" aria-label={`Evolución: ${evo.map((e) => `${e.name} ${e.value}%`).join("; ")}`}>
              <ResponsiveContainer><LineChart data={evo}><CartesianGrid stroke={c.mut} strokeOpacity={0.2} /><XAxis dataKey="name" tick={{ fill: c.mut, fontSize: 10 }} /><YAxis domain={[0, 100]} unit="%" tick={{ fill: c.mut }} />
                <Tooltip contentStyle={tip} formatter={(v) => [`${v}%`, "Cumplimiento"]} /><Line dataKey="value" stroke={c.acc} strokeWidth={3} dot={{ r: 5, fill: c.acc2 }} /></LineChart></ResponsiveContainer>
            </div>
          )}
        </section>

        <section className="card" aria-label={t("dash.topGaps")}>
          <h2 className="mb-3 font-display text-lg font-bold">{t("dash.topGaps")}</h2>
          <ul className="space-y-2">
            {d.top_gaps.map((g) => (
              <li key={g.id}>
                <button onClick={() => setOpen(g.id)} className="flex w-full items-center justify-between gap-3 rounded-xl border border-line/15 p-2.5 text-left hover:bg-line/10">
                  <span className="min-w-0"><span className="font-bold">{g.id}</span> <span className="truncate text-sm">{g.name}</span><span className="block text-xs text-mut">Madurez {g.maturity}/{g.target} · cubre {g.impact} amenazas/activos</span></span>
                  <span className={`chip ${PRIORITY[g.priority].cls}`}>{PRIORITY[g.priority].label}</span>
                </button>
              </li>
            ))}
            {!d.top_gaps.length && <li className="text-sm text-mut">Sin brechas abiertas.</li>}
          </ul>
        </section>
      </div>
      {open && <ControlPanel id={open} onClose={() => setOpen(null)} onChanged={reload} onNavigate={setOpen} />}
    </>
  );
}
