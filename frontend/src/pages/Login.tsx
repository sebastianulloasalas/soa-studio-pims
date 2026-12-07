import { useState } from "react";
import { useAuth } from "../lib/auth";
import { useI18n } from "../lib/i18n";
import { Field } from "../components/ui";

const DEMO = import.meta.env.VITE_DEMO_HINT === "true";

export default function Login() {
  const { login, register } = useAuth();
  const { t, lang, setLang } = useI18n();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [f, setF] = useState({ email: "", name: "", password: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setErr("");
    try { mode === "login" ? await login(f.email, f.password) : await register(f.email, f.name, f.password); }
    catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  };

  return (
    <main className="grid min-h-screen place-items-center px-4 py-10">
      <div className="grid w-full max-w-5xl items-center gap-10 lg:grid-cols-[1.1fr_1fr]">
        <section>
          <span className="chip border-acc2/50 text-acc2">ISO/IEC 27001 · 27701 · RAG + GraphRAG</span>
          <h1 className="mt-4 font-display text-5xl font-extrabold leading-[1.05] lg:text-6xl">Tu SoA, entendido como un grafo y no como una hoja de cálculo.</h1>
          <p className="mt-5 max-w-lg text-lg text-mut">Pregunta por un control y mira qué amenazas mitiga, qué activos protege y qué evidencias le faltan. Cierra brechas con prioridad y exporta el SoA justificado.</p>
          <ul className="mt-6 flex flex-wrap gap-2 text-sm">
            {["Proyectos con plantillas propias", "Grafo interactivo", "Mapa de brechas", "Simulador de auditoría", "Exporta PDF y XLSX"].map((x) => <li key={x} className="chip">{x}</li>)}
          </ul>
        </section>
        <section className="card !p-7" aria-labelledby="auth-h">
          <div className="mb-4 flex items-center justify-between">
            <h2 id="auth-h" className="font-display text-2xl font-extrabold">{mode === "login" ? t("auth.login") : t("auth.register")}</h2>
            <button type="button" className="btn-ghost !px-3 !py-1" onClick={() => setLang(lang === "es" ? "en" : "es")} aria-label={t("lang")}>{lang === "es" ? "EN" : "ES"}</button>
          </div>
          <form onSubmit={submit} className="space-y-3">
            {mode === "register" && <Field label={t("auth.name")}><input className="input" required maxLength={80} autoComplete="name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>}
            <Field label={t("auth.email")}><input className="input" type="email" required autoComplete="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
            <Field label={t("auth.password")} hint={mode === "register" ? "Mínimo 8 caracteres." : undefined}>
              <input className="input" type="password" required minLength={mode === "register" ? 8 : 1} autoComplete={mode === "login" ? "current-password" : "new-password"} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />
            </Field>
            {err && <p role="alert" className="rounded-lg bg-bad/15 p-2 text-sm text-bad">{err}</p>}
            <button className="btn w-full" disabled={busy}>{busy ? t("common.loading") : mode === "login" ? t("auth.login") : t("auth.register")}</button>
          </form>
          <button type="button" className="mt-4 text-sm font-semibold text-acc hover:underline" onClick={() => { setMode(mode === "login" ? "register" : "login"); setErr(""); }}>
            {mode === "login" ? t("auth.switchToRegister") : t("auth.switchToLogin")}
          </button>
          {mode === "register" && <p className="mt-2 text-xs text-mut">{t("auth.first")}</p>}
          {DEMO && mode === "login" && (
            <div className="mt-5 rounded-xl border border-line/20 p-3 text-xs text-mut">
              <p className="mb-2 font-semibold text-ink">Cuentas de demostración</p>
              <div className="flex flex-wrap gap-2">
                {["admin", "analista", "auditor"].map((r) => <button key={r} type="button" className="chip hover:bg-line/10" onClick={() => setF({ ...f, email: `${r}@demo.local`, password: "Demo12345!" })}>{r}</button>)}
              </div>
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
