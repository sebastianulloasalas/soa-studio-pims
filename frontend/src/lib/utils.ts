import type { DomainKey } from "./types";

export const DOMAIN: Record<string, { label: string; cssVar: string }> = {
  organizacional: { label: "Organizacional", cssVar: "--org" },
  personas: { label: "Personas", cssVar: "--per" },
  fisico: { label: "Físico", cssVar: "--fis" },
  tecnologico: { label: "Tecnológico", cssVar: "--tec" },
};
const EXTRA_VARS = ["--acc", "--per", "--tec", "--fis", "--org", "--acc2"];
/** Color de un tema: los cuatro de ISO 27001 son fijos; los de otros proyectos (A.1, A.2…) se asignan de forma estable. */
export const domainVar = (d: DomainKey) => DOMAIN[d]?.cssVar ?? EXTRA_VARS[[...d].reduce((a, c) => a + c.charCodeAt(0), 0) % EXTRA_VARS.length];
export const domainColor = (d?: DomainKey | null) => (d ? `rgb(var(${domainVar(d)}))` : "rgb(var(--mut))");
/** Temas presentes en un conjunto de controles, en su orden de aparición (los lee del proyecto activo). */
export function domainsOf(rows: { domain: DomainKey; domain_label: string }[]): { key: DomainKey; label: string }[] {
  const seen = new Map<string, string>();
  rows.forEach((r) => seen.has(r.domain) || seen.set(r.domain, r.domain_label));
  return [...seen].map(([key, label]) => ({ key, label }));
}
export const MATURITY = ["Inexistente", "Inicial", "Repetible", "Definido", "Gestionado", "Optimizado"];
/** Color de calor 0 (rojo) → 5 (verde azulado). Texto blanco siempre legible. */
export const heat = (m: number) => `hsl(${[2, 22, 38, 92, 140, 170][m] ?? 0}, ${m === 2 ? 80 : 62}%, ${m >= 3 ? 30 : 38}%)`;
export const PRIORITY: Record<string, { label: string; cls: string }> = {
  critica: { label: "Crítica", cls: "bg-bad/20 text-bad border-bad/40" },
  alta: { label: "Alta", cls: "bg-fis/20 text-fis border-fis/40" },
  media: { label: "Media", cls: "bg-acc/15 text-acc border-acc/40" },
  baja: { label: "Baja", cls: "bg-mut/15 text-mut border-mut/40" },
  ok: { label: "Cumple", cls: "bg-ok/15 text-ok border-ok/40" },
};
export const cn = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(" ");
export const fmtDate = (s: string) => new Date(s.replace(" ", "T") + (s.includes("Z") ? "" : "Z")).toLocaleDateString("es-PE", { day: "2-digit", month: "short", year: "numeric" });
export const FIELD_LABEL: Record<string, string> = { applicable: "Aplicable", justification: "Justificación", responsible: "Responsable", maturity: "Madurez", target: "Objetivo" };
export const fmtVal = (v: unknown) => (typeof v === "boolean" ? (v ? "Sí" : "No") : v === "" || v == null ? "—" : String(v));
