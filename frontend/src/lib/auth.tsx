import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, tokenStore } from "./api";
import type { User } from "./types";

interface Ctx {
  user: User | null; loading: boolean; canEdit: boolean; isAdmin: boolean;
  login: (e: string, p: string) => Promise<void>; register: (e: string, n: string, p: string) => Promise<void>; logout: () => void;
}
const AuthCtx = createContext<Ctx>(null!);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(!!tokenStore.get());
  useEffect(() => {
    if (!tokenStore.get()) return;
    api.me().then(setUser).catch(() => tokenStore.clear()).finally(() => setLoading(false));
  }, []);
  const login = useCallback(async (e: string, p: string) => { const r = await api.login(e, p); tokenStore.set(r.token); setUser(r.user); }, []);
  const register = useCallback(async (e: string, n: string, p: string) => { const r = await api.register(e, n, p); tokenStore.set(r.token); setUser(r.user); }, []);
  const logout = useCallback(() => { tokenStore.clear(); setUser(null); }, []);
  const v = useMemo(() => ({ user, loading, login, register, logout, canEdit: user?.role === "admin" || user?.role === "analista", isAdmin: user?.role === "admin" }), [user, loading, login, register, logout]);
  return <AuthCtx.Provider value={v}>{children}</AuthCtx.Provider>;
}
export const useAuth = () => useContext(AuthCtx);
