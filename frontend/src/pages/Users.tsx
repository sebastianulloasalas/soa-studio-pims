import { useState } from "react";
import { ErrorBox, Field, PageHeader, Spinner, Toast } from "../components/ui";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useAsync, useToast } from "../lib/hooks";
import { useI18n } from "../lib/i18n";
import { fmtDate } from "../lib/utils";

const ROLES = [["admin", "Administrador"], ["analista", "Analista"], ["auditor", "Auditor (solo lectura)"]] as const;

export default function Users() {
  const { t } = useI18n();
  const { user } = useAuth();
  const { data, error, loading, reload } = useAsync(api.users);
  const { msg, show } = useToast();
  const [f, setF] = useState({ email: "", name: "", password: "", role: "analista" });

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    try { await api.createUser(f); setF({ email: "", name: "", password: "", role: "analista" }); show("Usuario creado"); reload(); } catch (x) { show((x as Error).message); }
  };
  if (loading && !data) return <Spinner />;
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />;

  return (
    <>
      <PageHeader title={t("users.title")} subtitle="Administrador: gestiona usuarios y restaura respaldos. Analista: edita el SoA y los documentos. Auditor: consulta, simula auditorías y exporta." />
      <div className="grid gap-4 lg:grid-cols-[1.5fr_1fr]">
        <section className="card overflow-x-auto !p-0">
          <table className="w-full"><caption className="sr-only">Usuarios</caption><thead><tr>{["Nombre", "Correo", "Rol", "Alta"].map((h) => <th key={h} className="th" scope="col">{h}</th>)}</tr></thead>
            <tbody>{data.map((u) => (
              <tr key={u.id}><td className="td font-semibold">{u.name}</td><td className="td text-mut">{u.email}</td>
                <td className="td"><select className="input !w-auto !py-1" aria-label={`Rol de ${u.name}`} value={u.role} disabled={u.id === user?.id} onChange={async (e) => { try { await api.setRole(u.id, e.target.value); show("Rol actualizado"); reload(); } catch (x) { show((x as Error).message); } }}>
                  {ROLES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></td><td className="td">{fmtDate(u.created_at)}</td></tr>))}</tbody></table>
        </section>
        <section className="card" aria-label="Crear usuario">
          <h2 className="mb-3 font-display text-lg font-bold">Crear usuario</h2>
          <form onSubmit={create} className="space-y-3">
            <Field label="Nombre"><input className="input" required maxLength={80} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
            <Field label="Correo"><input className="input" type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
            <Field label="Contraseña inicial" hint="Mínimo 8 caracteres."><input className="input" type="password" required minLength={8} autoComplete="new-password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></Field>
            <Field label="Rol"><select className="input" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}>{ROLES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></Field>
            <button className="btn w-full">Crear usuario</button>
          </form>
        </section>
      </div>
      <Toast msg={msg} />
    </>
  );
}
