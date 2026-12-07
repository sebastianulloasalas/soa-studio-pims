import { useRef, useState } from "react";
import { ErrorBox, PageHeader, Spinner, Toast } from "../components/ui";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useAsync, useToast } from "../lib/hooks";
import { useI18n } from "../lib/i18n";
import { fmtDate } from "../lib/utils";

export default function Documents() {
  const { t } = useI18n();
  const { canEdit } = useAuth();
  const { data, error, loading, reload } = useAsync(api.docs);
  const { msg, show } = useToast();
  const [busy, setBusy] = useState(false);
  const [drag, setDrag] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const upload = async (files: FileList | null) => {
    if (!files?.length) return;
    setBusy(true);
    for (const f of Array.from(files)) {
      try { const r = await api.upload(f); show(`${f.name}: ${r.chunks} fragmentos indexados`); } catch (e) { show(`${f.name}: ${(e as Error).message}`); }
    }
    setBusy(false); reload();
  };

  return (
    <>
      <PageHeader title={t("docs.title")} subtitle="Sube tus copias licenciadas de ISO 27001/27002, políticas internas o guías (PDF, DOCX, TXT, MD). Se fragmentan, se indexan y el asistente las cita como fuentes." />
      {canEdit ? (
        <section className={`card mb-4 grid place-items-center border-2 border-dashed py-10 text-center ${drag ? "border-acc2 bg-acc2/10" : "border-line/30"}`}
          onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={(e) => { e.preventDefault(); setDrag(false); upload(e.dataTransfer.files); }}>
          <p className="font-display text-xl font-bold">Arrastra archivos aquí</p>
          <p className="mb-3 text-sm text-mut">PDF con texto, DOCX, TXT o MD · hasta 8 MB cada uno</p>
          <button className="btn" onClick={() => input.current?.click()} disabled={busy}>{busy ? "Indexando…" : "Elegir archivos"}</button>
          <input ref={input} type="file" multiple hidden accept=".pdf,.docx,.txt,.md" onChange={(e) => { upload(e.target.files); e.target.value = ""; }} aria-label="Subir documentos" />
        </section>
      ) : <p className="card mb-4 !p-3 text-sm text-mut" role="note">{t("common.readonly")}</p>}
      {loading && !data ? <Spinner /> : error || !data ? <ErrorBox error={error} onRetry={reload} /> : (
        <div className="card overflow-x-auto !p-0">
          <table className="w-full"><caption className="sr-only">Documentos indexados</caption>
            <thead><tr>{["Documento", "Tipo", "Fragmentos", "Subido por", "Fecha", ""].map((h, i) => <th key={i} className="th" scope="col">{h}</th>)}</tr></thead>
            <tbody>{data.map((d) => (
              <tr key={d.id}><td className="td font-semibold">{d.name}{d.source === "plantilla" && <span className="chip ml-2">plantilla</span>}</td><td className="td uppercase text-mut">{d.kind}</td><td className="td">{d.n_chunks}</td><td className="td text-mut">{d.uploaded_by}</td><td className="td">{fmtDate(d.created_at)}</td>
                <td className="td text-right">{canEdit && <button className="text-sm font-semibold text-bad" onClick={async () => { if (confirm(`¿Eliminar «${d.name}» del índice?`)) { await api.delDoc(d.id); reload(); } }}>{t("common.delete")}</button>}</td></tr>))}</tbody></table>
          {!data.length && <p className="p-8 text-center text-mut">Aún no hay documentos en este proyecto. Las respuestas usan solo la base de controles del proyecto y las guías internas.</p>}
        </div>
      )}
      <Toast msg={msg} />
    </>
  );
}
