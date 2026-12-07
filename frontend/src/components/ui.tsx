import type { ReactNode } from "react";
import { cn, heat } from "../lib/utils";

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="font-display text-3xl font-extrabold leading-tight">{title}</h1>
        {subtitle && <p className="mt-1 max-w-2xl text-sm text-mut">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}
export const Spinner = ({ label = "Cargando…" }: { label?: string }) => (
  <div role="status" className="flex items-center gap-3 p-6 text-mut">
    <span className="h-5 w-5 animate-spin rounded-full border-2 border-acc border-t-transparent" aria-hidden />{label}
  </div>
);
export function ErrorBox({ error, onRetry }: { error: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="card border-bad/50 text-sm">
      <p className="font-semibold text-bad">No se pudo completar la acción</p>
      <p className="mt-1 text-mut">{error}</p>
      {onRetry && <button className="btn-ghost mt-3" onClick={onRetry}>Reintentar</button>}
    </div>
  );
}
export const Badge = ({ children, className, title }: { children: ReactNode; className?: string; title?: string }) => <span title={title} className={cn("chip", className)}>{children}</span>;
export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-semibold">{label}</span>{children}
      {hint && <span className="mt-1 block text-xs text-mut">{hint}</span>}
    </label>
  );
}
export function Toast({ msg }: { msg: string | null }) {
  return <div role="status" aria-live="polite" className="pointer-events-none fixed bottom-5 left-1/2 z-50 -translate-x-1/2">{msg && <div className="rounded-xl bg-ink px-4 py-2 text-sm font-semibold text-bg shadow-xl">{msg}</div>}</div>;
}
export function MaturityPill({ m }: { m: number }) {
  return <span className="inline-flex h-6 min-w-[1.6rem] items-center justify-center rounded-md px-1.5 text-xs font-bold text-white" style={{ background: heat(m) }}>{m}</span>;
}
