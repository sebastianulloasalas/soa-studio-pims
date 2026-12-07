import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ControlPanel } from "../components/ControlPanel";
import { ErrorBox, PageHeader, Spinner } from "../components/ui";
import { api } from "../lib/api";
import { useAsync } from "../lib/hooks";
import { useI18n } from "../lib/i18n";

export default function Search() {
  const { t } = useI18n();
  const [params] = useSearchParams();
  const q = params.get("q") ?? "";
  const nav = useNavigate();
  const [open, setOpen] = useState<string | null>(null);
  const { data, error, loading, reload } = useAsync(() => (q.length > 1 ? api.search(q) : Promise.resolve(null)), [q]);

  return (
    <>
      <PageHeader title={t("search.title")} subtitle={q ? `Resultados para «${q}»` : "Escribe en la barra superior para buscar controles, cláusulas o términos."} />
      {loading ? <Spinner /> : error ? <ErrorBox error={error} onRetry={reload} /> : data && (
        <>
          {data.entities.length > 0 && <div className="mb-4 flex flex-wrap gap-2" aria-label="Entidades del grafo">{data.entities.map((e) => <button key={e.id} className="chip px-3 py-1 hover:bg-acc/20" onClick={() => (e.type === "control" ? setOpen(e.id) : nav("/graph"))}>{e.type}: {e.label}</button>)}</div>}
          <ul className="space-y-2">
            {data.results.map((r, i) => (
              <li key={i} className="card !p-3.5">
                <div className="flex flex-wrap items-center gap-2"><span className="chip">{r.kind === "control" ? "Control" : r.kind === "doc" ? "Documento" : "Guía"}</span>
                  {r.control_id ? <button className="font-display text-lg font-bold hover:text-acc" onClick={() => setOpen(r.control_id!)}>{r.title}</button> : <span className="font-display text-lg font-bold">{r.title}</span>}
                  <span className="ml-auto text-xs text-mut">relevancia {Math.round(r.score * 100)}</span></div>
                <p className="mt-1 text-sm text-mut">{r.snippet}</p><p className="mt-1 text-xs text-mut">{r.ref}</p>
              </li>
            ))}
            {!data.results.length && <li className="card text-center text-mut">Sin resultados. Prueba con otro término o con el número de un control.</li>}
          </ul>
        </>
      )}
      {open && <ControlPanel id={open} onClose={() => setOpen(null)} onNavigate={setOpen} />}
    </>
  );
}
