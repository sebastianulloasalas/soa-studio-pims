import type { ChatSession, Fragment, StoredMessage, ImportReport, Preset, Project, ProjectDetail, RecordsResult, AgentCatalog, AgentRunResult, AuditResult, ChatResult, Dashboard, DiffItem, DocItem, Evidence, Gap, GraphEdge, GraphNode, SearchResult, Snapshot, SoaRow, User } from "./types";

export const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");
const KEY = "soa.token";
const PKEY = "soa.project";
export const tokenStore = { get: () => localStorage.getItem(KEY), set: (t: string) => localStorage.setItem(KEY, t), clear: () => localStorage.removeItem(KEY) };

/** Proyecto activo: se envía en cada petición (cabecera X-Project) y todas las secciones trabajan sobre él. */
export const projectStore = {
  get: () => localStorage.getItem(PKEY),
  set: (id: number) => localStorage.setItem(PKEY, String(id)),
  clear: () => localStorage.removeItem(PKEY),
};

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

async function parse(res: Response) {
  if (res.ok) return res;
  let msg = `Error ${res.status}`;
  try {
    const j = await res.json();
    msg = typeof j.detail === "string" ? j.detail : Array.isArray(j.detail) ? j.detail.map((d: { msg: string }) => d.msg).join("; ") : msg;
  } catch { /* sin cuerpo JSON */ }
  if (res.status === 401) tokenStore.clear();
  throw new ApiError(res.status, msg);
}

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) };
  const t = tokenStore.get();
  if (t) headers.Authorization = `Bearer ${t}`;
  const p = projectStore.get();
  if (p) headers["X-Project"] = p;
  if (init.body && !(init.body instanceof FormData)) headers["Content-Type"] = "application/json";
  let res: Response;
  try { res = await fetch(`${API_URL}/api${path}`, { ...init, headers }); }
  catch { throw new ApiError(0, "No se pudo conectar con el servidor. Si usa un plan gratuito, puede estar despertando: reintenta en unos segundos."); }
  await parse(res);
  return res.json() as Promise<T>;
}
const json = (method: string, body?: unknown): RequestInit => ({ method, body: body === undefined ? undefined : JSON.stringify(body) });

export async function download(path: string, filename: string) {
  const res = await fetch(`${API_URL}/api${path}`, { headers: { Authorization: `Bearer ${tokenStore.get()}`, ...(projectStore.get() ? { "X-Project": projectStore.get()! } : {}) } });
  await parse(res);
  const url = URL.createObjectURL(await res.blob());
  const a = Object.assign(document.createElement("a"), { href: url, download: filename });
  document.body.append(a); a.click(); a.remove(); URL.revokeObjectURL(url);
}

export const api = {
  health: () => req<{ status: string; embedder: string; llm: string; controls: number }>("/health"),
  login: (email: string, password: string) => req<{ token: string; user: User }>("/auth/login", json("POST", { email, password })),
  register: (email: string, name: string, password: string) => req<{ token: string; user: User }>("/auth/register", json("POST", { email, name, password })),
  me: () => req<User>("/auth/me"),
  users: () => req<(User & { created_at: string })[]>("/users"),
  createUser: (b: { email: string; name: string; password: string; role: string }) => req<User>("/users", json("POST", b)),
  setRole: (id: number, role: string) => req<{ ok: boolean }>(`/users/${id}/role`, json("PATCH", { role })),
  soa: () => req<{ rows: SoaRow[]; maturity_scale: string[] }>("/soa"),
  updateSoa: (id: string, patch: Partial<Pick<SoaRow, "applicable" | "justification" | "responsible" | "maturity" | "target">>) => req<SoaRow>(`/soa/${id}`, json("PUT", patch)),
  evidence: (id: string) => req<Evidence[]>(`/soa/${id}/evidence`),
  addEvidence: (id: string, b: { title: string; url: string; note: string }) => req<Evidence>(`/soa/${id}/evidence`, json("POST", b)),
  delEvidence: (id: number) => req<{ ok: boolean }>(`/soa/evidence/${id}`, json("DELETE")),
  dashboard: () => req<Dashboard>("/dashboard"),
  gaps: () => req<Gap[]>("/gaps"),
  graph: (q = "") => req<{ nodes: GraphNode[]; edges: GraphEdge[] }>(`/graph${q}`),
  control: (id: string) => req<SoaRow & { neighbors: (GraphNode & { rel: string; direction: string })[]; frameworks: { nist: string | null; nist_name: string | null; cis: { id: string; name: string }[] } }>(`/controls/${id}`),
  chat: (message: string, mode: string, session_id?: number | null) => req<ChatResult>("/chat", json("POST", { message, mode, session_id: session_id ?? null })),
  chatSessions: () => req<ChatSession[]>("/chat/sessions"),
  newChatSession: (title = "Nueva conversación") => req<ChatSession>("/chat/sessions", json("POST", { title })),
  chatSession: (id: number) => req<{ id: number; title: string; messages: StoredMessage[] }>(`/chat/sessions/${id}`),
  renameChatSession: (id: number, title: string) => req<ChatSession>(`/chat/sessions/${id}`, json("PATCH", { title })),
  deleteChatSession: (id: number) => req<{ ok: boolean }>(`/chat/sessions/${id}`, json("DELETE")),
  fragment: (docId: number, ord: number) => req<Fragment>(`/documents/${docId}/fragments/${ord}`),
  search: (q: string) => req<SearchResult>(`/search?q=${encodeURIComponent(q)}`),
  agentCatalog: () => req<AgentCatalog>("/agent/catalog"),
  agentRun: (goal: string, skill?: string) => req<AgentRunResult>("/agent/run", json("POST", { goal, skill: skill || null })),
  audit: (control_id: string) => req<AuditResult>("/audit", json("POST", { control_id })),
  versions: () => req<Snapshot[]>("/soa-versions"),
  snapshot: (label: string) => req<{ id: number }>("/soa-versions", json("POST", { label })),
  diff: (a: string, b: string) => req<{ changes: DiffItem[] }>(`/soa-diff?a=${a}&b=${b}`),
  docs: () => req<DocItem[]>("/documents"),
  upload: (f: File) => { const fd = new FormData(); fd.append("file", f); return req<{ id: number; chunks: number }>("/documents", { method: "POST", body: fd }); },
  delDoc: (id: number) => req<{ ok: boolean }>(`/documents/${id}`, json("DELETE")),
  compareVersions: () => req<{ summary: { controls2022: number; refs2013: number; new: number; merged: number }; rows: { id: string; name: string; domain_label: string; refs2013: string[]; is_new: boolean }[]; reverse: { ref2013: string; controls2022: string[] }[] }>("/compare/versions"),
  compareFrameworks: () => req<{ note: string; mapped: number; total: number; rows: { id: string; name: string; domain_label: string; nist: string | null; nist_name: string | null; cis: string[] }[]; cis_catalog: Record<string, string> }>("/compare/frameworks"),
  backup: () => req<unknown>("/backup"),
  restore: (data: unknown) => req<{ restored_controls: number }>("/restore", json("POST", data)),
  projects: () => req<{ projects: Project[]; presets: Preset[] }>("/projects"),
  createProject: (b: { name: string; preset: string; description?: string; code?: string }) => req<Project>("/projects", json("POST", b)),
  project: (id: number) => req<ProjectDetail>(`/projects/${id}`),
  updateProject: (id: number, b: { name?: string; description?: string }) => req<Project>(`/projects/${id}`, json("PATCH", b)),
  deleteProject: (id: number) => req<{ ok: boolean }>(`/projects/${id}`, json("DELETE")),
  addTemplates: (id: number, files: File[]) => { const fd = new FormData(); files.forEach((f) => fd.append("files", f)); return req<{ reports: ImportReport[]; ok: number; failed: number; project: Project }>(`/projects/${id}/templates`, { method: "POST", body: fd }); },
  records: (id: number, kind: string, q = "") => req<RecordsResult>(`/projects/${id}/records?kind=${encodeURIComponent(kind)}&q=${encodeURIComponent(q)}`),
};

/** Chat por WebSocket con transmisión progresiva; si falla, el llamador usa REST. */
export function chatStream(message: string, mode: string, sessionId: number | null, onChunk: (t: string) => void, onStatus: (s: string) => void): Promise<ChatResult> {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(`${API_URL.replace(/^http/, "ws")}/ws/chat?token=${encodeURIComponent(tokenStore.get() || "")}&project=${projectStore.get() ?? ""}`);
    let opened = false;
    const timeout = () => setTimeout(() => { ws.close(); reject(new Error("timeout")); }, 45000);
    let timer = timeout();
    ws.onopen = () => { opened = true; ws.send(JSON.stringify({ message, mode, session_id: sessionId })); };
    ws.onmessage = (e) => {
      clearTimeout(timer);
      timer = timeout();
      const m = JSON.parse(e.data);
      if (m.type === "status") onStatus(m.text);
      else if (m.type === "chunk") onChunk(m.text);
      else if (m.type === "done") { clearTimeout(timer); ws.close(); resolve(m.payload as ChatResult); }
      else if (m.type === "error") { clearTimeout(timer); ws.close(); reject(new Error(m.detail)); }
    };
    ws.onerror = () => { clearTimeout(timer); reject(new Error(opened ? "ws" : "no-ws")); };
  });
}
