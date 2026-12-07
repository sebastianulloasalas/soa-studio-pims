import { useEffect, useMemo, useState } from "react";
import { ControlPanel } from "../components/ControlPanel";
import { ErrorBox, PageHeader, Spinner, Toast } from "../components/ui";
import { api, download } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useAsync, useToast } from "../lib/hooks";
import { useI18n } from "../lib/i18n";
import type { SoaRow } from "../lib/types";
import { MATURITY, domainColor, domainsOf, heat } from "../lib/utils";

type Patch = Parameters<typeof api.updateSoa>[1];

function Row({ r, canEdit, onSave, onOpen }: { r: SoaRow; canEdit: boolean; onSave: (id: string, p: Patch) => void; onOpen: (id: string) => void }) {
  const [just, setJust] = useState(r.justification);
  const [resp, setResp] = useState(r.responsible);
  const [wantNA, setWantNA] = useState(false);
  useEffect(() => { setJust(r.justification); setResp(r.responsible); setWantNA(false); }, [r]);
  const applicable = r.applicable && !wantNA;
  return (
    <tr className={applicable ? "" : "opacity-80"}>
      <td className="td min-w-[230px]"><button className="text-left font-semibold hover:text-acc" onClick={() => onOpen(r.id)}><span className="mr-1.5 inline-block h-2 w-2 rounded-full" style={{ background: domainColor(r.domain) }} aria-hidden />{r.id} {r.name}</button>
        {r.is_new && <span className="chip ml-2 border-acc2/60 text-acc2">Nuevo</span>}</td>
      <td className="td text-xs text-mut">{r.refs2013.join(", ") || "—"}</td>
      <td className="td text-center"><input type="checkbox" aria-label={`${r.id} aplicable`} checked={applicable} disabled={!canEdit}
        onChange={(e) => e.target.checked ? onSave(r.id, { applicable: true }) : just.trim() ? onSave(r.id, { applicable: false, justification: just }) : setWantNA(true)} /></td>
      <td className="td min-w-[260px]">
        <input className="input !py-1" aria-label={`Justificación de ${r.id}`} maxLength={1000} disabled={!canEdit} value={just} placeholder={applicable ? "Por qué aplica…" : "Justifica la exclusión"} onChange={(e) => setJust(e.target.value)}
          onBlur={() => { if (just !== r.justification || wantNA) { if (wantNA && !just.trim()) return; onSave(r.id, wantNA ? { applicable: false, justification: just } : { justification: just }); } }} />
        {wantNA && !just.trim() && <span className="mt-0.5 block text-xs text-bad" role="alert">Escribe la justificación para excluir el control.</span>}
      </td>
      <td className="td min-w-[120px]"><input className="input !py-1" aria-label={`Responsable de ${r.id}`} maxLength={120} disabled={!canEdit} value={resp} onChange={(e) => setResp(e.target.value)} onBlur={() => resp !== r.responsible && onSave(r.id, { responsible: resp })} /></td>
      <td className="td"><select className="input !w-auto !py-1 font-bold text-white" style={{ background: applicable ? heat(r.maturity) : undefined }} aria-label={`Madurez de ${r.id}`} disabled={!canEdit || !applicable} value={r.maturity} onChange={(e) => onSave(r.id, { maturity: Number(e.target.value) })}>
        {MATURITY.map((m, i) => <option key={m} value={i} className="text-ink">{i} · {m}</option>)}</select></td>
      <td className="td"><select className="input !w-auto !py-1" aria-label={`Objetivo de ${r.id}`} disabled={!canEdit || !applicable} value={r.target} onChange={(e) => onSave(r.id, { target: Number(e.target.value) })}>{[0, 1, 2, 3, 4, 5].map((i) => <option key={i} value={i}>{i}</option>)}</select></td>
      <td className="td text-center"><button className="chip hover:bg-acc/20" onClick={() => onOpen(r.id)} aria-label={`${r.evidence_count} evidencias de ${r.id}`}>{r.evidence_count}</button></td>
    </tr>
  );
}

export default function Soa() {
  const { t } = useI18n();
  const { canEdit } = useAuth();
  const { data, error, loading, reload, setData } = useAsync(api.soa);
  const { msg, show } = useToast();
  const [domain, setDomain] = useState("");
  const [status, setStatus] = useState("all");
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<string | null>(null);

  const rows = useMemo(() => (data?.rows ?? []).filter((r) =>
    (!domain || r.domain === domain) &&
    (status === "all" || (status === "app" && r.applicable) || (status === "na" && !r.applicable) || (status === "new" && r.is_new) || (status === "low" && r.applicable && r.maturity < r.target)) &&
    (!q || `${r.id} ${r.name}`.toLowerCase().includes(q.toLowerCase()))), [data, domain, status, q]);

  const save = async (id: string, p: Patch) => {
    try {
      const upd = await api.updateSoa(id, p);
      setData((d) => d && { ...d, rows: d.rows.map((r) => (r.id === id ? upd : r)) });
      show(`Control ${id} guardado`);
    } catch (e) { show((e as Error).message); reload(); }
  };

  if (loading && !data) return <Spinner />;
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />;
  const app = data.rows.filter((r) => r.applicable).length;

  return (
    <>
      <PageHeader title={t("soa.title")} subtitle={`${app} controles aplicables y ${data.rows.length - app} excluidos. Los cambios se guardan al salir de cada campo.`}
        actions={<><button className="btn-ghost" onClick={() => download("/export/soa.xlsx", "SoA.xlsx").catch((e) => show(e.message))}>Exportar XLSX</button><button className="btn-ghost" onClick={() => download("/export/soa.pdf", "SoA.pdf").catch((e) => show(e.message))}>Exportar PDF</button></>} />
      {!canEdit && <p className="card mb-3 !p-3 text-sm text-mut" role="note">{t("common.readonly")}</p>}
      <div className="card mb-3 flex flex-wrap items-end gap-3 !p-3 text-sm">
        <label className="min-w-[200px] flex-1">Buscar<input className="input mt-1" value={q} onChange={(e) => setQ(e.target.value)} placeholder={data.rows[0]?.id.startsWith("A.") ? "A.3.24 o «respaldo»" : "8.13 o «respaldo»"} /></label>
        <label>Tema<select className="input mt-1" value={domain} onChange={(e) => setDomain(e.target.value)}><option value="">Todos</option>{domainsOf(data.rows).map((v) => <option key={v.key} value={v.key}>{v.label}</option>)}</select></label>
        <label>Estado<select className="input mt-1" value={status} onChange={(e) => setStatus(e.target.value)}><option value="all">Todos</option><option value="app">Aplicables</option><option value="na">No aplicables</option><option value="low">Bajo el objetivo</option>{data.rows.some((r) => r.is_new) && <option value="new">Nuevos 2022</option>}</select></label>
        <span className="pb-2 text-mut">{rows.length} de {data.rows.length}</span>
      </div>
      <div className="card overflow-x-auto !p-0">
        <table className="w-full">
          <caption className="sr-only">Declaración de aplicabilidad de los controles del Anexo A</caption>
          <thead><tr>{["Control", "2013", "Aplica", "Justificación", "Responsable", "Madurez", "Obj.", "Evid."].map((h) => <th key={h} scope="col" className="th">{h}</th>)}</tr></thead>
          <tbody>{rows.map((r) => <Row key={r.id} r={r} canEdit={canEdit} onSave={save} onOpen={setOpen} />)}</tbody>
        </table>
        {!rows.length && <p className="p-6 text-center text-mut">Ningún control coincide con los filtros.</p>}
      </div>
      {open && <ControlPanel id={open} onClose={() => setOpen(null)} onChanged={reload} onNavigate={setOpen} />}
      <Toast msg={msg} />
    </>
  );
}
