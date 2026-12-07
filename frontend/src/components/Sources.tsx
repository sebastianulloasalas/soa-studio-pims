import { Fragment as Frag, useEffect, useState, type ReactNode } from "react";
import { api } from "../lib/api";
import type { Fragment, Source } from "../lib/types";

/** Resalta (sin HTML) las palabras de la consulta que coinciden con el extracto. */
export function Highlight({ text, terms }: { text: string; terms?: string[] }) {
  if (!terms?.length) return <>{text}</>;
  const esc = terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const parts = text.split(new RegExp(`(${esc.join("|")})`, "gi"));
  return <>{parts.map((p, i) => (i % 2 ? <mark key={i} className="rounded bg-acc2/30 px-0.5 text-inherit">{p}</mark> : <Frag key={i}>{p}</Frag>))}</>;
}

/** Ubicación exacta: documento › sección › página › fragmento. */
export function Where({ s }: { s: Source }) {
  const bits: ReactNode[] = [<b key="d">{s.doc || s.title}</b>];
  if (s.section) bits.push(<span key="s">sección «{s.section}»</span>);
  if (s.page) bits.push(<span key="p">p. {s.page}</span>);
  if (s.frag) bits.push(<span key="f">fragmento {s.frag}{s.nfrag ? ` de ${s.nfrag}` : ""}</span>);
  return <>{bits.map((b, i) => <Frag key={i}>{i > 0 && <span className="px-1 text-mut" aria-hidden>›</span>}{b}</Frag>)}</>;
}

export function FragmentModal({ s, onClose }: { s: Source; onClose: () => void }) {
  const [frag, setFrag] = useState<Fragment | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    if (s.doc_id != null && s.ord != null) api.fragment(s.doc_id, s.ord).then(setFrag).catch((e: Error) => setErr(e.message));
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [s, onClose]);
  const body = frag?.text ?? s.text ?? s.snippet;
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/50 p-4" role="dialog" aria-modal="true" aria-label="Fragmento de la fuente" onClick={onClose}>
      <div className="max-h-[85vh] w-full max-w-2xl overflow-auto rounded-2xl border border-line/20 bg-bg2 p-5 shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="mb-1 flex items-start justify-between gap-3">
          <div><p className="text-xs font-bold uppercase tracking-wide text-mut">Fuente {s.label}</p><h2 className="font-display text-lg font-extrabold"><Where s={s} /></h2></div>
          <button className="btn-ghost !px-3 !py-1" onClick={onClose} autoFocus aria-label="Cerrar">✕</button>
        </div>
        {!s.doc_id && <p className="mb-2 text-xs text-mut">{s.location}</p>}
        {err && <p className="text-sm text-bad">{err}</p>}
        {frag?.before && <p className="mb-2 line-clamp-3 border-l-2 border-line/20 pl-3 text-xs text-mut">… {frag.before.slice(-260)}</p>}
        <p className="whitespace-pre-wrap rounded-xl border border-acc/40 bg-acc/10 p-3 text-sm leading-relaxed"><Highlight text={body} terms={s.terms} /></p>
        {frag?.after && <p className="mt-2 line-clamp-3 border-l-2 border-line/20 pl-3 text-xs text-mut">{frag.after.slice(0, 260)} …</p>}
        <p className="mt-3 text-xs text-mut">El texto en azul es el fragmento exacto que usó el asistente{frag ? "; arriba y abajo, el contexto contiguo del documento" : ""}.</p>
      </div>
    </div>
  );
}

export function SourceList({ sources, focus, onOpen }: { sources: Source[]; focus?: number; onOpen?: (id: string) => void }) {
  const [view, setView] = useState<Source | null>(null);
  if (!sources.length) return null;
  return (
    <section aria-label="Fuentes" className="mt-3">
      <h3 className="mb-1.5 text-xs font-bold text-mut">De dónde salió la información</h3>
      <ul className="space-y-1.5">
        {sources.map((s, i) => (
          <li key={s.label + i} className={`rounded-lg border p-2 text-xs ${focus === i + 1 ? "border-acc2 bg-acc2/10" : "border-line/15"}`}>
            <div className="flex items-start gap-2">
              <span className="rounded bg-acc/25 px-1.5 font-bold text-acc">{i + 1}</span>
              <span className="min-w-0 flex-1"><span className="block"><Where s={s} /></span>{s.kind !== "doc" || !s.doc_id ? <span className="block text-mut">{s.title}</span> : null}</span>
              {s.control_id && onOpen && <button className="font-semibold text-acc hover:underline" onClick={() => onOpen(s.control_id!)}>Abrir control</button>}
              <button className="font-semibold text-acc hover:underline" onClick={() => setView(s)} aria-label={`Ver el fragmento exacto de la fuente ${i + 1}`}>Ver fragmento</button>
            </div>
            {s.excerpt && s.kind !== "control" && <blockquote className="mt-1.5 border-l-2 border-acc/50 pl-2 italic text-mut"><Highlight text={s.excerpt} terms={s.terms} /></blockquote>}
          </li>
        ))}
      </ul>
      {view && <FragmentModal s={view} onClose={() => setView(null)} />}
    </section>
  );
}
