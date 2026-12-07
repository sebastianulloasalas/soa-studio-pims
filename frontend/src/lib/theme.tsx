import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

type Theme = "dark" | "light";
/** Paleta en JS para gráficos (SVG/canvas no resuelven bien variables CSS al cambiar de tema). */
export const PALETTE = {
  dark: { acc: "#7c5cff", acc2: "#22d3ee", mut: "#9aa3c7", ink: "#eef1ff", bg: "#0a0e1f", line: "#ffffff", bad: "#f87171", ok: "#4ade80", fis: "#fbbf24", org: "#a78bfa", per: "#f472b6", tec: "#22d3ee" },
  light: { acc: "#6240e8", acc2: "#0e7490", mut: "#555c8a", ink: "#14173a", bg: "#f3f4ff", line: "#141450", bad: "#dc2626", ok: "#15803d", fis: "#b45309", org: "#7c3aed", per: "#db2777", tec: "#0e7490" },
} as const;

const Ctx = createContext<{ theme: Theme; toggle: () => void }>(null!);

function initial(): Theme {
  const t = (localStorage.getItem("soa.theme") as Theme) || (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");
  document.documentElement.dataset.theme = t; // síncrono: evita parpadeo y lecturas con el tema anterior
  return t;
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<Theme>(initial);
  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem("soa.theme", theme); }, [theme]);
  const toggle = useCallback(() => setTheme((t) => (t === "dark" ? "light" : "dark")), []);
  const v = useMemo(() => ({ theme, toggle }), [theme, toggle]);
  return <Ctx.Provider value={v}>{children}</Ctx.Provider>;
}
export const useTheme = () => useContext(Ctx);
export const useColors = () => PALETTE[useTheme().theme];
