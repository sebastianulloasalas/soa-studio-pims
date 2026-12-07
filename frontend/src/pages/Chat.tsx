import { useEffect, useMemo, useRef, useState } from "react";
import { ControlPanel } from "../components/ControlPanel";
import { GraphView } from "../components/GraphView";
import { PageHeader } from "../components/ui";
import { SourceList } from "../components/Sources";
import { api, chatStream, projectStore } from "../lib/api";
import { useI18n } from "../lib/i18n";
import { RichText } from "../lib/rich";
import type { ChatResult, ChatSession } from "../lib/types";

interface Msg { role: "user" | "bot"; text: string; res?: ChatResult; pending?: boolean; focus?: number; graph?: boolean }
const SUGGESTIONS = ["¿Cómo mitigo el ransomware?", "¿Qué controles reducen el riesgo de fuga de datos?", "Explícame el control 5.24", "¿Qué controles protegen contra el phishing?", "¿Qué es el SoA y cómo justifico un control no aplicable?"];

function Answer({ m, onOpen, onCite, onGraph, onAsk }: { m: Msg; onOpen: (id: string) => void; onCite: (n: number) => void; onGraph: () => void; onAsk?: (q: string) => void }) {
  const r = m.res;
  const nodes = useMemo(() => r?.graph.nodes ?? [], [r]);
  const edges = useMemo(() => r?.graph.edges ?? [], [r]);
  return (
    <div className="max-w-[92%] rounded-2xl rounded-bl-md border border-line/15 bg-line/5 px-4 py-3 text-[15px] leading-relaxed">
      {m.pending && !m.text ? <span className="text-mut">Pensando…</span> : <RichText text={m.text} onCite={onCite} />}
      {r && !m.pending && (
        <>
          <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs">
            <span className="chip">{r.engine === "gemini" ? "Gemini" : r.engine === "structured" ? "Base de datos del proyecto" : r.engine === "extractive" ? "Modo extractivo" : "Sin resultados"}</span>
            <span className="chip">{r.mode === "graphrag" ? "GraphRAG" : "RAG"}</span>
            {r.cached && <span className="chip">Caché</span>}
            {r.degraded && <span className="chip border-bad/50 text-bad" title="Gemini no respondió; se mostró un resumen de las fuentes">Gemini no disponible</span>}
          </div>
          <SourceList sources={r.sources} focus={m.focus} onOpen={onOpen} />
          {r.related_controls.length > 0 && (
            <section aria-label="Controles relacionados" className="mt-3">
              <h3 className="mb-1.5 text-xs font-bold text-mut">También relacionados en el grafo</h3>
              <div className="flex flex-wrap gap-1.5">{r.related_controls.map((c) => <button key={c.id} className="chip hover:bg-acc/20" onClick={() => onOpen(c.id)} title={c.name}>{c.id} {c.name.length > 26 ? c.name.slice(0, 25) + "…" : c.name}</button>)}</div>
            </section>
          )}
          {onAsk && !!r.followups?.length && (
            <div className="mt-3 flex flex-wrap gap-1.5" role="group" aria-label="Preguntas sugeridas">
              {r.followups.map((f) => <button key={f} className="chip px-2.5 py-1 text-xs hover:bg-acc/20" onClick={() => onAsk(f)}>{f}</button>)}
            </div>
          )}
          {nodes.length > 0 && (
            <div className="mt-3">
              <button className="btn-ghost !py-1 text-xs" onClick={onGraph} aria-expanded={!!m.graph}>{m.graph ? "Ocultar subgrafo" : "Ver subgrafo consultado"}</button>
              {m.graph && <div className="mt-2"><GraphView nodes={nodes} edges={edges} height={300} onSelect={(id) => /^\d/.test(id) && onOpen(id)} label="Subgrafo de la respuesta" /></div>}
            </div>
          )}
        </>
      )}
    </div>
  );
}

const lastKey = () => `soa.chat.${projectStore.get() ?? 0}`;
const when = (iso: string) => new Date(iso.replace(" ", "T") + "Z").toLocaleString("es-PE", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });

export default function Chat() {
  const { t } = useI18n();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [sid, setSid] = useState<number | null>(null);
  const [input, setInput] = useState("");
  const [mode, setMode] = useState<"rag" | "graphrag">("graphrag");
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ block: "end", behavior: "smooth" }); }, [msgs]);

  const patchLast = (f: (m: Msg) => Msg) => setMsgs((ms) => ms.map((m, i) => (i === ms.length - 1 ? f(m) : m)));
  const loadSession = async (id: number) => {
    try {
      const d = await api.chatSession(id);
      setMsgs(d.messages.map((m) => (m.role === "user" ? { role: "user", text: m.text } : { role: "bot", text: m.text, res: m.res ?? undefined })));
      setSid(id); localStorage.setItem(lastKey(), String(id));
    } catch { localStorage.removeItem(lastKey()); setSid(null); setMsgs([]); }
  };
  const refresh = async () => { const l = await api.chatSessions().catch(() => [] as ChatSession[]); setSessions(l); return l; };
  useEffect(() => {
    refresh().then((l) => {
      const saved = Number(localStorage.getItem(lastKey()));
      const pick = l.find((x) => x.id === saved) ?? l[0];
      if (pick) loadSession(pick.id);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const newChat = () => { setSid(null); setMsgs([]); localStorage.removeItem(lastKey()); };
  const rename = async (s: ChatSession) => {
    const title = prompt("Nombre de la conversación", s.title);
    if (title?.trim()) { await api.renameChatSession(s.id, title.trim()); refresh(); }
  };
  const remove = async (s: ChatSession) => {
    if (!confirm(`¿Eliminar la conversación «${s.title}»?`)) return;
    await api.deleteChatSession(s.id);
    if (s.id === sid) newChat();
    refresh();
  };

  const send = async (text: string) => {
    const q = text.trim();
    if (q.length < 2 || busy) return;
    setInput(""); setBusy(true);
    setMsgs((ms) => [...ms, { role: "user", text: q }, { role: "bot", text: "", pending: true }]);
    try {
      let id = sid;
      if (id == null) { const s = await api.newChatSession(); id = s.id; setSid(id); localStorage.setItem(lastKey(), String(id)); }
      let res: ChatResult;
      try { res = await chatStream(q, mode, id, (c) => patchLast((m) => ({ ...m, text: m.text + c })), () => undefined); }
      catch { patchLast((m) => ({ ...m, text: "" })); res = await api.chat(q, mode, id); } // respaldo REST
      patchLast((m) => ({ ...m, text: res.answer, res, pending: false }));
      refresh();
    } catch (e) {
      patchLast((m) => ({ ...m, text: `No pude responder: ${(e as Error).message}`, pending: false }));
    } finally { setBusy(false); }
  };

  return (
    <>
      <PageHeader title={t("chat.title")} subtitle="Responde con citas exactas (documento, sección y fragmento), recuerda la conversación y recorre las relaciones control ↔ amenaza ↔ riesgo ↔ activo."
        actions={
          <div role="radiogroup" aria-label="Modo de recuperación" className="flex rounded-xl border border-line/20 p-1 text-sm font-semibold">
            {(["graphrag", "rag"] as const).map((m) => (
              <button key={m} role="radio" aria-checked={mode === m} onClick={() => setMode(m)} className={`rounded-lg px-3 py-1 ${mode === m ? "bg-acc text-white" : "text-mut"}`}>{m === "graphrag" ? "GraphRAG" : "RAG"}</button>
            ))}
          </div>} />
      <div className="grid gap-3 lg:grid-cols-[250px_1fr]">
        <aside className="card flex max-h-48 flex-col !p-3 lg:h-[calc(100vh-15rem)] lg:max-h-none lg:min-h-[420px]" aria-label="Historial de conversaciones">
          <button className="btn mb-2 w-full" style={{ background: "rgb(var(--acc))" }} onClick={newChat} disabled={busy}>＋ Nueva conversación</button>
          <ul className="flex-1 space-y-1 overflow-y-auto">
            {sessions.map((s) => (
              <li key={s.id} className={`group flex items-center gap-1 rounded-lg px-2 py-1.5 text-sm ${s.id === sid ? "bg-acc/15" : "hover:bg-line/10"}`}>
                <button className="min-w-0 flex-1 text-left" onClick={() => !busy && loadSession(s.id)} aria-current={s.id === sid}>
                  <span className="block truncate font-semibold">{s.title}</span>
                  <span className="block text-[11px] text-mut">{when(s.updated_at)} · {Math.ceil(s.n_messages / 2)} preg.</span>
                </button>
                <button className="px-1 text-mut hover:text-acc" onClick={() => rename(s)} aria-label={`Renombrar ${s.title}`} title="Renombrar">✎</button>
                <button className="px-1 text-mut hover:text-bad" onClick={() => remove(s)} aria-label={`Eliminar ${s.title}`} title="Eliminar">🗑</button>
              </li>
            ))}
            {!sessions.length && <li className="p-2 text-xs text-mut">Aún no hay conversaciones. Tus preguntas se guardan aquí para retomarlas.</li>}
          </ul>
        </aside>
        <div className="card flex h-[calc(100vh-15rem)] min-h-[420px] min-w-0 flex-col !p-3 sm:!p-4">
          <div role="log" aria-live="polite" aria-label="Conversación" className="flex-1 space-y-3 overflow-y-auto pr-1">
            {!msgs.length && (
              <div className="grid h-full place-items-center text-center">
                <div className="max-w-lg">
                  <p className="font-display text-2xl font-bold">¿Qué quieres saber de tus controles?</p>
                  <p className="mt-1 text-sm text-mut">Pregunta con tus palabras; si luego dices «¿y eso cómo lo evidencio?», recuerdo de qué hablábamos.</p>
                  <div className="mt-4 flex flex-wrap justify-center gap-2">{SUGGESTIONS.map((s) => <button key={s} className="chip px-3 py-1.5 text-sm hover:bg-acc/20" onClick={() => send(s)}>{s}</button>)}</div>
                </div>
              </div>
            )}
            {msgs.map((m, i) => m.role === "user" ? (
              <div key={i} className="flex justify-end"><div className="max-w-[85%] rounded-2xl rounded-br-md bg-gradient-to-r from-acc to-[#4f8bff] px-4 py-2.5 text-white">{m.text}</div></div>
            ) : (
              <Answer key={i} m={m} onOpen={setOpen} onCite={(n) => setMsgs((ms) => ms.map((x, j) => (j === i ? { ...x, focus: n } : x)))} onGraph={() => setMsgs((ms) => ms.map((x, j) => (j === i ? { ...x, graph: !x.graph } : x)))} onAsk={i === msgs.length - 1 && !busy ? send : undefined} />
            ))}
            <div ref={end} />
          </div>
          <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); send(input); }}>
            <label htmlFor="chat-in" className="sr-only">Pregunta</label>
            <input id="chat-in" className="input" maxLength={1500} placeholder={t("chat.placeholder")} value={input} onChange={(e) => setInput(e.target.value)} disabled={busy} />
            <button className="btn" disabled={busy || input.trim().length < 2}>{busy ? "…" : t("chat.send")}</button>
          </form>
        </div>
      </div>
      {open && <ControlPanel id={open} onClose={() => setOpen(null)} onNavigate={setOpen} />}
    </>
  );
}
