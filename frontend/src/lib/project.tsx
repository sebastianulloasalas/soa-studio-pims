import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, projectStore } from "./api";
import { useAuth } from "./auth";
import type { Preset, Project } from "./types";

interface Ctx {
  projects: Project[]; presets: Preset[]; active: Project | null; loading: boolean;
  select: (id: number) => void; reload: () => Promise<void>;
}
const ProjectCtx = createContext<Ctx>(null!);

/** Lista de proyectos y proyecto activo (se recuerda en el navegador). Al cambiar de proyecto toda la app se vuelve a cargar con sus datos. */
export function ProjectProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const [projects, setProjects] = useState<Project[]>([]);
  const [presets, setPresets] = useState<Preset[]>([]);
  const [activeId, setActiveId] = useState<number | null>(() => Number(projectStore.get()) || null);
  const [loading, setLoading] = useState(true);

  const reload = useCallback(async () => {
    const r = await api.projects();
    setProjects(r.projects); setPresets(r.presets);
    setActiveId((cur) => {
      const id = r.projects.some((p) => p.id === cur) ? cur : r.projects[0]?.id ?? null;
      if (id != null) projectStore.set(id); else projectStore.clear();
      return id;
    });
  }, []);
  useEffect(() => {
    if (!user) { setLoading(false); return; }
    setLoading(true);
    reload().catch(() => undefined).finally(() => setLoading(false));
  }, [user, reload]);

  const select = useCallback((id: number) => { projectStore.set(id); setActiveId(id); }, []);
  const v = useMemo(() => ({ projects, presets, active: projects.find((p) => p.id === activeId) ?? null, loading, select, reload }), [projects, presets, activeId, loading, select, reload]);
  return <ProjectCtx.Provider value={v}>{children}</ProjectCtx.Provider>;
}
export const useProject = () => useContext(ProjectCtx);
