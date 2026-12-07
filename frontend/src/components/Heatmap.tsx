import type { SoaRow } from "../lib/types";
import { MATURITY, domainColor, domainsOf, heat } from "../lib/utils";

export function Heatmap({ rows, selected, onSelect }: { rows: SoaRow[]; selected?: string | null; onSelect: (id: string) => void }) {
  return (
    <div>
      {domainsOf(rows).map(({ key: d, label }) => (
        <section key={d} className="mb-4" aria-label={label}>
          <h3 className="mb-2 flex items-center gap-2 text-sm font-bold">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: domainColor(d) }} aria-hidden />{label}
          </h3>
          <div className="grid grid-cols-[repeat(auto-fill,minmax(64px,1fr))] gap-1.5">
            {rows.filter((r) => r.domain === d).map((r) => (
              <button key={r.id} type="button" onClick={() => onSelect(r.id)} aria-pressed={selected === r.id}
                aria-label={`Control ${r.id} ${r.name}. ${r.applicable ? `Madurez ${r.maturity} de 5, ${MATURITY[r.maturity]}` : "No aplicable"}`}
                title={`${r.id} · ${r.name}`}
                className={`rounded-lg px-1 py-2 text-center text-xs font-bold text-white transition hover:scale-105 ${selected === r.id ? "ring-2 ring-acc2 ring-offset-2 ring-offset-bg" : ""}`}
                style={{ background: r.applicable ? heat(r.maturity) : "rgb(var(--mut) / .45)" }}>
                {r.id}<span className="block text-[11px] font-medium opacity-90">{r.applicable ? `${r.maturity}/5` : "N/A"}</span>
              </button>
            ))}
          </div>
        </section>
      ))}
      <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-mut" aria-label="Leyenda de madurez">
        {MATURITY.map((m, i) => <span key={m} className="inline-flex items-center gap-1"><span className="h-3 w-3 rounded" style={{ background: heat(i) }} aria-hidden />{i} {m}</span>)}
      </div>
    </div>
  );
}
