import { useMemo, useState } from "react";
import { ControlPanel } from "../components/ControlPanel";
import { GraphView } from "../components/GraphView";
import { ErrorBox, PageHeader, Spinner } from "../components/ui";
import { api } from "../lib/api";
import { useAsync } from "../lib/hooks";
import { useI18n } from "../lib/i18n";
import type { GraphNode } from "../lib/types";
import { domainColor } from "../lib/utils";

const TYPES: [GraphNode["type"], string][] = [["control", "Controles"], ["amenaza", "Amenazas"], ["riesgo", "Riesgos"], ["activo", "Activos"], ["clausula", "Cláusulas"]];

export default function GraphPage() {
  const { t } = useI18n();
  const [center, setCenter] = useState<string | null>(null);
  const { data, error, loading, reload } = useAsync(() => api.graph(center ? `?center=${center}&depth=2` : ""), [center]);
  const [types, setTypes] = useState<Set<string>>(new Set(TYPES.map(([k]) => k)));
  const [domain, setDomain] = useState("");
  const [colorBy, setColorBy] = useState<"domain" | "maturity">("domain");
  const [sel, setSel] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [q, setQ] = useState("");

  const view = useMemo(() => {
    if (!data) return { nodes: [] as GraphNode[], edges: [] };
    const nodes = data.nodes.filter((n) => types.has(n.type) && (!domain || n.type !== "control" || n.domain === domain));
    const ids = new Set(nodes.map((n) => n.id));
    return { nodes, edges: data.edges.filter((e) => ids.has(e.source) && ids.has(e.target)) };
  }, [data, types, domain]);

  const selNode = data?.nodes.find((n) => n.id === sel);
  const links = useMemo(() => (sel && data ? data.edges.filter((e) => e.source === sel || e.target === sel).map((e) => ({ rel: e.rel, out: e.source === sel, other: data.nodes.find((n) => n.id === (e.source === sel ? e.target : e.source))! })) : []), [sel, data]);
  const find = (v: string) => { setQ(v); const n = data?.nodes.find((x) => x.id === v || x.label.toLowerCase() === v.toLowerCase()); if (n) setSel(n.id); };

  return (
    <>
      <PageHeader title={t("graph.title")} subtitle="Controles, amenazas, riesgos, activos y cláusulas con relaciones tipadas: mitiga, protege, depende de, se relaciona con."
        actions={center ? <button className="btn-ghost" onClick={() => setCenter(null)}>Ver todo el grafo</button> : undefined} />
      <div className="card mb-3 flex flex-wrap items-end gap-4 !p-3 text-sm">
        <fieldset className="flex flex-wrap gap-3"><legend className="mb-1 text-xs font-bold text-mut">Mostrar</legend>
          {TYPES.map(([k, l]) => <label key={k} className="flex items-center gap-1.5"><input type="checkbox" checked={types.has(k)} onChange={(e) => { const s = new Set(types); e.target.checked ? s.add(k) : s.delete(k); setTypes(s); }} />{l}</label>)}
        </fieldset>
        <label>Tema<select className="input mt-1" value={domain} onChange={(e) => setDomain(e.target.value)}><option value="">Todos</option>{[...new Map((data?.nodes ?? []).filter((n) => n.type === "control" && n.domain).map((n) => [n.domain as string, n.domain_label ?? (n.domain as string)])).entries()].map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
        <label>Color<select className="input mt-1" value={colorBy} onChange={(e) => setColorBy(e.target.value as "domain" | "maturity")}><option value="domain">Por tema</option><option value="maturity">Por madurez</option></select></label>
        <label className="min-w-[200px] flex-1">Buscar nodo<input list="nodes" className="input mt-1" placeholder="8.13, A.3.24, Ransomware, R01…" value={q} onChange={(e) => find(e.target.value)} />
          <datalist id="nodes">{data?.nodes.map((n) => <option key={n.id} value={n.type === "control" ? n.id : n.label}>{n.label}</option>)}</datalist></label>
      </div>
      {loading && !data ? <Spinner /> : error || !data ? <ErrorBox error={error} onRetry={reload} /> : (
        <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
          <GraphView nodes={view.nodes} edges={view.edges} colorBy={colorBy} selected={sel} onSelect={setSel} height="min(68vh, 640px)" />
          <aside className="card text-sm" aria-live="polite">
            {!selNode ? <p className="text-mut">Toca un nodo para ver sus relaciones. Los controles se colorean por tema; las amenazas son rombos rojos, los riesgos hexágonos, los activos rectángulos.</p> : (
              <>
                <span className="chip mb-2" style={{ borderColor: domainColor(selNode.domain) }}>{selNode.type}</span>
                <h2 className="font-display text-xl font-extrabold">{selNode.type === "control" ? `${selNode.id} ` : ""}{selNode.label}</h2>
                <ul className="mt-3 space-y-1">
                  {links.map((l, i) => <li key={i}><span className="chip mr-1">{l.out ? "→" : "←"} {l.rel.replace("_", " ")}</span><button className="font-semibold text-acc hover:underline" onClick={() => setSel(l.other.id)}>{l.other.type === "control" ? `${l.other.id} ` : ""}{l.other.label}</button></li>)}
                </ul>
                <div className="mt-4 flex flex-wrap gap-2">
                  {selNode.type === "control" && <button className="btn" onClick={() => setOpen(selNode.id)}>Abrir detalle</button>}
                  <button className="btn-ghost" onClick={() => setCenter(selNode.id)}>Aislar vecindario</button>
                </div>
              </>
            )}
          </aside>
        </div>
      )}
      <details className="card mt-4 text-sm"><summary className="cursor-pointer font-semibold">Lista de nodos (alternativa accesible al grafo)</summary>
        <ul className="mt-3 grid gap-1 sm:grid-cols-2 lg:grid-cols-3">{view.nodes.map((n) => <li key={n.id}><button className="w-full rounded-lg px-2 py-1 text-left hover:bg-line/10" onClick={() => setSel(n.id)}>{n.type === "control" ? `${n.id} ` : `[${n.type}] `}{n.label}</button></li>)}</ul>
      </details>
      {open && <ControlPanel id={open} onClose={() => setOpen(null)} onNavigate={(id) => { setOpen(id); setSel(id); }} />}
    </>
  );
}
