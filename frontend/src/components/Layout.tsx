import { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useProject } from "../lib/project";
import { Spinner } from "./ui";
import { useI18n, type Key } from "../lib/i18n";
import { useTheme } from "../lib/theme";

const ICON: Record<string, string> = {
  dashboard: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  chat: "M21 12a8 8 0 0 1-11.5 7.2L3 21l1.8-5.5A8 8 0 1 1 21 12z",
  graph: "M6 6l6 6 6-4M12 12v7M6 6m-2 0a2 2 0 1 0 4 0a2 2 0 1 0-4 0M18 8m-2 0a2 2 0 1 0 4 0a2 2 0 1 0-4 0M12 19m-2 0a2 2 0 1 0 4 0a2 2 0 1 0-4 0",
  soa: "M9 3h6v4H9zM6 5H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1V6a1 1 0 0 0-1-1h-1M8 12h8M8 16h5",
  gaps: "M5 20V10M12 20V4M19 20v-7",
  agent: "M12 8V4M8 4h8M5 8h14v9H5zM9 12h.01M15 12h.01M9 21v-4M15 21v-4",
  audit: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM9 12l2 2 4-4",
  compare: "M7 7h12l-3-3M17 17H5l3 3",
  docs: "M7 3h7l5 5v13H7zM14 3v5h5",
  versions: "M12 7v5l3 2M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z",
  projects: "M3 7a1 1 0 0 1 1-1h5l2 2h9a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z",
  users: "M16 8a4 4 0 1 0-8 0 4 4 0 0 0 8 0M4 21a8 8 0 0 1 16 0",
  search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM21 21l-5-5",
};
const Icon = ({ n }: { n: string }) => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d={ICON[n]} /></svg>
);

export default function Layout() {
  const { t, lang, setLang } = useI18n();
  const { user, logout, isAdmin } = useAuth();
  const { theme, toggle } = useTheme();
  const nav = useNavigate();
  const { active, loading: loadingProject } = useProject();
  const [q, setQ] = useState("");
  const [health, setHealth] = useState<{ llm: string; embedder: string } | null>(null);
  useEffect(() => { api.health().then(setHealth).catch(() => setHealth(null)); }, []);

  const items = [
    ["projects", "projects", "nav.projects"], ["", "dashboard", "nav.dashboard"], ["chat", "chat", "nav.chat"], ["agent", "agent", "nav.agent"], ["graph", "graph", "nav.graph"], ["soa", "soa", "nav.soa"],
    ["gaps", "gaps", "nav.gaps"], ["audit", "audit", "nav.audit"], ["compare", "compare", "nav.compare"], ["docs", "docs", "nav.docs"],
    ["versions", "versions", "nav.versions"], ...(isAdmin ? [["users", "users", "nav.users"]] : []),
  ] as unknown as [string, string, Key][];

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[250px_1fr]">
      <a href="#main" className="sr-only-focusable fixed left-3 top-3 z-50 rounded-lg bg-acc px-3 py-2 text-white">{t("nav.skip")}</a>
      <aside className="border-b border-line/15 bg-bg2/50 backdrop-blur lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col lg:border-b-0 lg:border-r">
        <div className="flex items-center gap-3 px-4 pb-2 pt-4">
          <span className="grid h-10 w-10 place-items-center rounded-xl font-display text-lg font-extrabold text-white" style={{ background: "conic-gradient(from 200deg, rgb(var(--acc)), rgb(var(--acc2)), rgb(var(--per)), rgb(var(--acc)))" }} aria-hidden>S</span>
          <div className="leading-tight"><div className="font-display text-lg font-extrabold">{t("app.name")}</div><div className="max-w-[160px] truncate text-[11px] text-mut" title={active?.framework}>{active?.framework ?? "ISO/IEC 27001:2022"}</div></div>
        </div>
        {active && (
          <NavLink to="/projects" className="mx-3 mb-1 block rounded-xl border border-line/20 px-3 py-2 text-xs transition hover:border-acc" title="Cambiar de proyecto">
            <span className="block text-[10px] font-bold uppercase tracking-wide text-mut">Proyecto activo</span>
            <span className="block truncate font-bold">{active.name}</span>
          </NavLink>
        )}
        <nav aria-label={t("nav.menu")} className="flex gap-1 overflow-x-auto px-3 py-2 lg:flex-1 lg:flex-col lg:overflow-y-auto">
          {items.map(([to, icon, key]) => (
            <NavLink key={key} to={`/${to}`} end={to === ""} className={({ isActive }) => `flex flex-none items-center gap-2.5 whitespace-nowrap rounded-xl px-3 py-2 text-sm font-semibold transition ${isActive ? "bg-acc text-white shadow-lg shadow-acc/30" : "text-mut hover:bg-line/10 hover:text-ink"}`}>
              <Icon n={icon} />{t(key)}
            </NavLink>
          ))}
        </nav>
        <div className="hidden space-y-2 border-t border-line/15 p-3 text-sm lg:block">
          {health && <div className="chip" title={`Embeddings: ${health.embedder}`}>IA: {health.llm === "gemini" ? "Gemini" : "modo extractivo"}</div>}
          <div className="truncate font-semibold">{user?.name}</div>
          <div className="text-xs text-mut">{user?.email} · {user?.role}</div>
          <div className="flex gap-2">
            <button className="btn-ghost !px-3 !py-1.5" onClick={() => setLang(lang === "es" ? "en" : "es")} aria-label={t("lang")}>{lang === "es" ? "EN" : "ES"}</button>
            <button className="btn-ghost !px-3 !py-1.5" onClick={toggle} aria-label={t("theme")}>{theme === "dark" ? "☀" : "☾"}</button>
            <button className="btn-ghost !px-3 !py-1.5" onClick={logout}>{t("auth.logout")}</button>
          </div>
        </div>
      </aside>
      <div className="min-w-0">
        <header className="flex flex-wrap items-center gap-2 px-4 py-3 lg:px-8">
          <form role="search" className="flex min-w-[220px] flex-1 gap-2" onSubmit={(e) => { e.preventDefault(); if (q.trim().length > 1) nav(`/search?q=${encodeURIComponent(q.trim())}`); }}>
            <label htmlFor="gs" className="sr-only">{t("search.title")}</label>
            <span className="relative flex-1"><span className="absolute left-3 top-2.5 text-mut"><Icon n="search" /></span>
              <input id="gs" className="input !pl-10" placeholder={t("search.placeholder")} value={q} onChange={(e) => setQ(e.target.value)} maxLength={200} /></span>
          </form>
          <div className="flex gap-2 lg:hidden">
            <button className="btn-ghost !px-3 !py-1.5" onClick={() => setLang(lang === "es" ? "en" : "es")} aria-label={t("lang")}>{lang === "es" ? "EN" : "ES"}</button>
            <button className="btn-ghost !px-3 !py-1.5" onClick={toggle} aria-label={t("theme")}>{theme === "dark" ? "☀" : "☾"}</button>
            <button className="btn-ghost !px-3 !py-1.5" onClick={logout}>{t("auth.logout")}</button>
          </div>
        </header>
        <main id="main" tabIndex={-1} className="mx-auto max-w-[1250px] px-4 pb-16 pt-2 outline-none lg:px-8">{loadingProject ? <Spinner /> : <Outlet key={active?.id ?? 0} />}</main>
      </div>
    </div>
  );
}
