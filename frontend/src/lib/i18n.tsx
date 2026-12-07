import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

const es = {
  "app.name": "SoA Studio", "app.tagline": "Gestión de controles y SoA · ISO/IEC 27001:2022",
  "nav.dashboard": "Panel", "nav.chat": "Asistente", "nav.graph": "Grafo", "nav.soa": "SoA", "nav.gaps": "Brechas",
  "nav.audit": "Auditoría", "nav.compare": "Comparador", "nav.docs": "Documentos", "nav.versions": "Versiones y reportes",
  "nav.agent": "Agente", "nav.projects": "Proyectos", "nav.users": "Usuarios", "nav.search": "Buscar", "nav.skip": "Saltar al contenido", "nav.menu": "Navegación principal",
  "search.placeholder": "Buscar controles, cláusulas, términos…", "search.title": "Búsqueda semántica global",
  "auth.login": "Iniciar sesión", "auth.register": "Crear cuenta", "auth.email": "Correo", "auth.password": "Contraseña",
  "auth.name": "Nombre", "auth.logout": "Salir", "auth.first": "La primera cuenta registrada será administradora.",
  "auth.switchToRegister": "¿Sin cuenta? Regístrate", "auth.switchToLogin": "¿Ya tienes cuenta? Inicia sesión",
  "common.loading": "Cargando…", "common.error": "Ocurrió un error", "common.retry": "Reintentar", "common.save": "Guardar",
  "common.cancel": "Cancelar", "common.close": "Cerrar", "common.delete": "Eliminar", "common.download": "Descargar",
  "common.readonly": "Tu rol es de solo lectura en esta sección.", "common.all": "Todos", "common.search": "Buscar",
  "dash.title": "Panel ejecutivo", "dash.compliance": "Cumplimiento global", "dash.applicable": "Controles aplicables",
  "dash.gaps": "Controles bajo el objetivo", "dash.critical": "Brechas críticas", "dash.byDomain": "Madurez por tema",
  "dash.distribution": "Distribución de madurez", "dash.evolution": "Evolución del cumplimiento", "dash.topGaps": "Prioridades de cierre",
  "chat.title": "Asistente de controles", "chat.placeholder": "Pregunta por un control, una amenaza o un riesgo…", "chat.send": "Preguntar",
  "chat.sources": "Fuentes", "chat.related": "Controles relacionados", "chat.subgraph": "Subgrafo consultado",
  "graph.title": "Grafo de conocimiento", "soa.title": "Declaración de Aplicabilidad (SoA)", "gaps.title": "Análisis de brechas",
  "audit.title": "Simulador de auditoría", "compare.title": "Comparador de versiones y marcos", "docs.title": "Documentos normativos",
  "versions.title": "Versiones y reportes", "users.title": "Usuarios y roles",
  "lang": "Idioma", "theme": "Cambiar tema",
};
export type Key = keyof typeof es;
const en: Partial<Record<Key, string>> = {
  "app.tagline": "Controls & SoA management · ISO/IEC 27001:2022",
  "nav.dashboard": "Dashboard", "nav.chat": "Assistant", "nav.graph": "Graph", "nav.soa": "SoA", "nav.gaps": "Gaps",
  "nav.audit": "Audit", "nav.compare": "Compare", "nav.docs": "Documents", "nav.versions": "Versions & reports",
  "nav.agent": "Agent", "nav.projects": "Projects", "nav.users": "Users", "nav.search": "Search", "nav.skip": "Skip to content", "nav.menu": "Main navigation",
  "search.placeholder": "Search controls, clauses, terms…", "search.title": "Global semantic search",
  "auth.login": "Sign in", "auth.register": "Create account", "auth.email": "Email", "auth.password": "Password",
  "auth.name": "Name", "auth.logout": "Sign out", "auth.first": "The first registered account becomes the administrator.",
  "auth.switchToRegister": "No account? Sign up", "auth.switchToLogin": "Already registered? Sign in",
  "common.loading": "Loading…", "common.error": "Something went wrong", "common.retry": "Retry", "common.save": "Save",
  "common.cancel": "Cancel", "common.close": "Close", "common.delete": "Delete", "common.download": "Download",
  "common.readonly": "Your role is read-only in this section.", "common.all": "All", "common.search": "Search",
  "dash.title": "Executive dashboard", "dash.compliance": "Overall compliance", "dash.applicable": "Applicable controls",
  "dash.gaps": "Controls below target", "dash.critical": "Critical gaps", "dash.byDomain": "Maturity by theme",
  "dash.distribution": "Maturity distribution", "dash.evolution": "Compliance over time", "dash.topGaps": "Closure priorities",
  "chat.title": "Controls assistant", "chat.placeholder": "Ask about a control, a threat or a risk…", "chat.send": "Ask",
  "chat.sources": "Sources", "chat.related": "Related controls", "chat.subgraph": "Queried subgraph",
  "graph.title": "Knowledge graph", "soa.title": "Statement of Applicability (SoA)", "gaps.title": "Gap analysis",
  "audit.title": "Audit simulator", "compare.title": "Version & framework comparison", "docs.title": "Normative documents",
  "versions.title": "Versions & reports", "users.title": "Users & roles", "lang": "Language", "theme": "Toggle theme",
};

type Lang = "es" | "en";
interface Ctx { lang: Lang; setLang: (l: Lang) => void; t: (k: Key) => string }
const I18n = createContext<Ctx>(null!);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setL] = useState<Lang>(() => (localStorage.getItem("soa.lang") as Lang) || (navigator.language.startsWith("en") ? "en" : "es"));
  const setLang = useCallback((l: Lang) => { localStorage.setItem("soa.lang", l); document.documentElement.lang = l; setL(l); }, []);
  const t = useCallback((k: Key) => (lang === "en" ? en[k] : undefined) ?? es[k] ?? k, [lang]);
  const v = useMemo(() => ({ lang, setLang, t }), [lang, setLang, t]);
  return <I18n.Provider value={v}>{children}</I18n.Provider>;
}
export const useI18n = () => useContext(I18n);
