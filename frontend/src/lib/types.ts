export type Role = "admin" | "auditor" | "analista";
export interface User { id: number; email: string; name: string; role: Role }
export type DomainKey = string; // depende del proyecto: organizacional, personas… o A.1/A.2/A.3 en un PIMS

export interface SoaRow {
  id: string; name: string; domain: DomainKey; domain_label: string; tipo: string; summary: string;
  refs2013: string[]; is_new: boolean; applicable: boolean; justification: string; responsible: string;
  maturity: number; target: number; evidence_count: number; updated_at?: string | null; updated_by?: string | null;
  catalog?: string; extra?: ControlExtra;
}
export interface ControlExtra { tabla?: string; objetivo?: string; estado?: string; evidencia?: string; riesgos?: string[]; plan?: string[]; expediente?: string; orientacion?: string; documento?: string; articulos?: string; fuente?: string }
export interface Evidence { id: number; control_id: string; title: string; url: string; note: string; created_by: string; created_at: string }
export interface GraphNode { id: string; label: string; type: "control" | "amenaza" | "riesgo" | "activo" | "clausula"; domain?: DomainKey | null; domain_label?: string | null; maturity?: number; applicable?: boolean }
export interface GraphEdge { source: string; target: string; rel: string }
export interface Source {
  label: string; kind: "control" | "guide" | "doc"; title: string; ref: string; control_id: string | null; summary: string; snippet: string; score: number;
  doc?: string; location?: string; section?: string; page?: number | null; frag?: number | null; nfrag?: number | null; doc_id?: number | null; ord?: number | null;
  excerpt?: string; terms?: string[]; text?: string;
}
export interface ChatSession { id: number; title: string; created_at: string; updated_at: string; n_messages: number }
export interface StoredMessage { id: number; role: "user" | "bot"; text: string; created_at: string; res: ChatResult | null }
export interface Fragment { doc_id: number; name: string; source: string; frag: number; nfrag: number; page: number | null; section: string; text: string; before: string | null; after: string | null }
export interface ChatResult {
  answer: string; sources: Source[]; related_controls: { id: string; name: string }[];
  graph: { nodes: GraphNode[]; edges: GraphEdge[] }; engine: "gemini" | "extractive" | "structured" | "none"; mode: string; cached: boolean; degraded: boolean;
  followups?: string[]; contextual?: boolean; entities?: string[][]; session?: ChatSession;
}
export interface Gap { id: string; name: string; domain: DomainKey; domain_label: string; maturity: number; target: number; gap: number; impact: number; score: number; priority: "critica" | "alta" | "media" | "baja" | "ok"; action: string; evidence_count: number }
export interface Snapshot { id: number; label: string; created_by: string; created_at: string; compliance: number }
export interface Dashboard {
  compliance: number; total: number; applicable: number; not_applicable: number; without_justification: number; with_evidence: number;
  gaps_open: number; critical: number; distribution: number[]; top_gaps: Gap[]; evolution: Snapshot[];
  domains: { key: DomainKey; label: string; total: number; applicable: number; avg_maturity: number; compliance: number }[];
}
export interface AuditResult { control: { id: string; name: string; domain_label: string }; maturity: number; target: number; finding: string; engine: string; questions: string[]; evidence: string[] }
export interface DocItem { id: number; name: string; kind: string; uploaded_by: string; created_at: string; n_chunks: number; source?: string }
export interface DiffItem { control_id: string; name: string; changes: Record<string, [unknown, unknown]> }
export interface SearchResult { results: { kind: string; title: string; ref: string; control_id: string | null; snippet: string; score: number }[]; entities: GraphNode[] }

export interface AgentDef { id: string; name: string; objective: string; data: string; context: string; tools: string[] }
export interface SkillDef { name: string; title: string; description: string; triggers: string[]; params: Record<string, unknown>; steps: { id: string; title: string; agent: string | null; tool: string | null; skill: string | null; for_each: string | null }[] }
export interface AgentCatalog { orchestrator: { name: string; objective: string; policy: string[] }; agents: AgentDef[]; tools: { name: string; description: string; write: boolean }[]; skills: SkillDef[] }
export interface TraceStep { step: string; title: string; agent: string; tool: string; args: Record<string, unknown>; status: "ok" | "error" | "denegado" | "omitido"; summary: string; ms: number; group?: boolean }
export interface AgentRunResult { skill: string; title: string; why: string; params: Record<string, unknown>; trace: TraceStep[]; summary: string; report: string; engine: string; ms: number; sources?: Source[] }

export interface ProjectCounts { controls: number; documents: number; evidence: number; versions: number; templates: number; [kind: string]: number }
export interface Project { id: number; code: string; name: string; description: string; preset: string; framework: string; created_by: string | null; created_at: string; counts: ProjectCounts }
export interface Preset { id: string; name: string; framework: string; description: string; base: boolean; bundle: string | null; files?: number }
export interface ProjectTemplate { id: number; filename: string; code: string; kind: string; detail: string; n_records: number; uploaded_by: string; created_at: string }
export interface ProjectDetail extends Project { templates: ProjectTemplate[]; kinds: { kind: string; label: string; count: number }[] }
export interface ImportReport { filename: string; ok: boolean; kind: string; items: string[]; records?: number; error?: string; warning?: boolean }
export interface RecordsResult { kind: string; label: string; columns: { key: string; label: string }[]; rows: Record<string, string | number>[] }
