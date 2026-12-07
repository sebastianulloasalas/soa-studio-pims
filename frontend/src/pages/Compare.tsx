import { useMemo, useState } from "react";
import { ErrorBox, PageHeader, Spinner } from "../components/ui";
import { api } from "../lib/api";
import { useAsync } from "../lib/hooks";
import { useI18n } from "../lib/i18n";

export default function Compare() {
  const { t } = useI18n();
  const [tab, setTab] = useState<"v" | "f">("v");
  const [filter, setFilter] = useState("all");
  const v = useAsync(api.compareVersions);
  const f = useAsync(api.compareFrameworks);

  const rows = useMemo(() => (v.data?.rows ?? []).filter((r) => filter === "all" || (filter === "new" && r.is_new) || (filter === "merged" && r.refs2013.length > 1)), [v.data, filter]);
  const byNist = useMemo(() => {
    const m = new Map<string, string[]>();
    f.data?.rows.forEach((r) => r.nist && m.set(r.nist, [...(m.get(r.nist) ?? []), r.id]));
    return [...m.entries()].sort();
  }, [f.data]);

  return (
    <>
      <PageHeader title={t("compare.title")} subtitle="Cómo se reorganizó el Anexo A entre 2013 y 2022 y cómo se alinean los controles con NIST CSF 2.0 y CIS Controls v8." />
      <div role="tablist" aria-label="Tipo de comparación" className="mb-4 inline-flex rounded-xl border border-line/20 p-1 text-sm font-semibold">
        {([["v", "ISO 27001: 2013 ↔ 2022"], ["f", "NIST CSF y CIS"]] as const).map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={`rounded-lg px-4 py-1.5 ${tab === k ? "bg-acc text-white" : "text-mut"}`}>{l}</button>)}
      </div>

      {tab === "v" && (v.loading && !v.data ? <Spinner /> : v.error || !v.data ? <ErrorBox error={v.error} onRetry={v.reload} /> : (
        <>
          <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
            {([[v.data.summary.refs2013, "Controles en 2013"], [v.data.summary.controls2022, "Controles en 2022"], [v.data.summary.merged, "Controles que fusionan varios de 2013"], [v.data.summary.new, "Controles nuevos"]] as const).map(([n, l]) => <div key={l} className="card"><div className="font-display text-4xl font-extrabold text-acc2">{n}</div><div className="text-sm text-mut">{l}</div></div>)}
          </div>
          <div className="grid gap-4 lg:grid-cols-[1.5fr_1fr]">
            <section className="card !p-0" aria-label="Mapeo 2022 a 2013">
              <div className="flex items-center justify-between p-4 pb-2"><h2 className="font-display text-lg font-bold">Controles 2022 y su origen</h2>
                <select className="input !w-auto" aria-label="Filtro" value={filter} onChange={(e) => setFilter(e.target.value)}><option value="all">Todos</option><option value="new">Solo nuevos</option><option value="merged">Solo fusionados</option></select></div>
              <div className="max-h-[560px] overflow-auto"><table className="w-full"><thead className="sticky top-0 bg-bg"><tr><th className="th" scope="col">2022</th><th className="th" scope="col">Control</th><th className="th" scope="col">Origen en 2013</th></tr></thead>
                <tbody>{rows.map((r) => <tr key={r.id}><td className="td font-bold">{r.id}</td><td className="td">{r.name}</td><td className="td">{r.is_new ? <span className="chip border-acc2/60 text-acc2">Nuevo en 2022</span> : r.refs2013.map((x) => <span key={x} className="chip mr-1">{x}</span>)}</td></tr>)}</tbody></table></div>
            </section>
            <section className="card !p-0" aria-label="Mapeo 2013 a 2022">
              <h2 className="p-4 pb-2 font-display text-lg font-bold">Dónde quedó cada control de 2013</h2>
              <div className="max-h-[560px] overflow-auto"><table className="w-full"><thead className="sticky top-0 bg-bg"><tr><th className="th" scope="col">2013</th><th className="th" scope="col">2022</th></tr></thead>
                <tbody>{v.data.reverse.map((r) => <tr key={r.ref2013}><td className="td font-semibold">{r.ref2013}</td><td className="td">{r.controls2022.join(", ")}</td></tr>)}</tbody></table></div>
            </section>
          </div>
          <p className="mt-3 text-xs text-mut">La correspondencia sigue el Anexo B de ISO/IEC 27002:2022. Verifícala contra tu copia licenciada de la norma antes de usarla en una auditoría.</p>
        </>
      ))}

      {tab === "f" && (f.loading && !f.data ? <Spinner /> : f.error || !f.data ? <ErrorBox error={f.error} onRetry={f.reload} /> : (
        <>
          <p className="card mb-4 !p-3 text-sm text-mut" role="note">{f.data.note} Cubre {f.data.mapped} de {f.data.total} controles.</p>
          <section className="card mb-4" aria-label="Cobertura por categoría NIST">
            <h2 className="mb-3 font-display text-lg font-bold">Cobertura por categoría NIST CSF 2.0</h2>
            <div className="flex flex-wrap gap-2">{byNist.map(([k, ids]) => <span key={k} className="chip px-3 py-1" title={ids.join(", ")}><strong>{k}</strong> · {ids.length} controles</span>)}</div>
          </section>
          <section className="card !p-0">
            <div className="max-h-[560px] overflow-auto"><table className="w-full"><thead className="sticky top-0 bg-bg"><tr><th className="th" scope="col">Control ISO</th><th className="th" scope="col">NIST CSF 2.0</th><th className="th" scope="col">CIS v8</th></tr></thead>
              <tbody>{f.data.rows.filter((r) => r.nist).map((r) => <tr key={r.id}><td className="td"><strong>{r.id}</strong> {r.name}</td><td className="td"><span className="chip" title={r.nist_name ?? ""}>{r.nist}</span> <span className="text-xs text-mut">{r.nist_name}</span></td>
                <td className="td">{r.cis.length ? r.cis.map((c) => <span key={c} className="chip mr-1" title={f.data!.cis_catalog[c]}>{c} {f.data!.cis_catalog[c]}</span>) : "—"}</td></tr>)}</tbody></table></div>
          </section>
        </>
      ))}
    </>
  );
}
