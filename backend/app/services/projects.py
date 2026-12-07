"""Proyectos: cada uno tiene su propia base de datos de plantillas (controles, SoA, tratamientos, riesgos, requisitos, documentos)."""
import json
import re
from pathlib import Path

from .. import catalog
from ..db import db
from ..kb.controls_data import CONTROLS as BASE_CONTROLS

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
BASE_CATALOG = "27001:2022"
BASE_FRAMEWORK = "ISO/IEC 27001:2022"

PRESETS = {
    "iso27001": {"name": "ISO/IEC 27001:2022 · Base", "framework": BASE_FRAMEWORK, "base": True, "bundle": None,
                 "description": "Los 93 controles del Anexo A de ISO/IEC 27001:2022 con el grafo de conocimiento de referencia."},
    "blank": {"name": "Proyecto vacío", "framework": "Plantillas propias", "base": False, "bundle": None,
              "description": "Sin datos: agrega tus plantillas (XLSX, DOCX, ZIP) y todas las secciones se ajustan a ellas."},
}


def bundles() -> dict[str, dict]:
    out = {}
    for m in sorted(TEMPLATES_DIR.glob("*/manifest.json")):
        d = json.loads(m.read_text(encoding="utf-8"))
        out[m.parent.name] = {"name": d["name"], "framework": d["framework"], "base": bool(d.get("include_base_27001")), "bundle": m.parent.name,
                              "description": d["description"], "files": len(d["files"])}
    return out


def presets() -> dict[str, dict]:
    return {**{k: {**v, "id": k} for k, v in PRESETS.items()}, **{k: {**v, "id": k} for k, v in bundles().items()}}


def load_base_controls(c, pid: int) -> int:
    n0 = c.execute("SELECT COALESCE(MAX(ord),0) FROM project_controls WHERE project_id=?", (pid,)).fetchone()[0]
    added = 0
    for i, ctl in enumerate(BASE_CONTROLS, 1):
        cur = c.execute(
            "INSERT OR IGNORE INTO project_controls(project_id,control_id,ord,name,domain,domain_label,family,tipo,summary,keywords,refs2013,is_new,catalog) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (pid, ctl["id"], n0 + i, ctl["name"], ctl["domain"], ctl["domain_label"], ctl["domain"], ctl["tipo"], ctl["summary"], ctl["keywords"],
             json.dumps(ctl["refs2013"]), int(ctl["is_new"]), BASE_CATALOG))
        added += cur.rowcount
        c.execute("INSERT OR IGNORE INTO soa(project_id,control_id) VALUES (?,?)", (pid, ctl["id"]))
    return added


def ensure_default() -> None:
    with db() as c:
        if c.execute("SELECT COUNT(*) FROM projects").fetchone()[0]:
            # bases migradas: el proyecto 1 conserva su SoA y recibe el catálogo si aún no lo tiene
            for (pid,) in c.execute("SELECT id FROM projects WHERE preset='iso27001'").fetchall():
                if not c.execute("SELECT 1 FROM project_controls WHERE project_id=?", (pid,)).fetchone():
                    load_base_controls(c, pid)
            return
        p = PRESETS["iso27001"]
        c.execute("INSERT INTO projects(id,code,name,description,preset,framework,created_by) VALUES (1,'ISO27001-BASE',?,?,?,?,?)",
                  (p["name"], p["description"], "iso27001", p["framework"], "sistema"))
        load_base_controls(c, 1)
    catalog.invalidate(1)


def slug(text: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "-", text.upper()).strip("-")
    return s[:30] or "PROYECTO"


def create(name: str, preset: str, description: str, user: str, code: str = "") -> dict:
    pr = presets().get(preset)
    if not pr:
        raise ValueError("Plantilla base desconocida")
    code = slug(code or name)
    with db() as c:
        base, n = code, 1
        while c.execute("SELECT 1 FROM projects WHERE code=?", (code,)).fetchone():
            n += 1
            code = f"{base}-{n}"
        cur = c.execute("INSERT INTO projects(code,name,description,preset,framework,created_by) VALUES (?,?,?,?,?,?)",
                        (code, name, description or pr["description"], preset, pr["framework"], user))
        pid = cur.lastrowid
        if pr.get("base"):
            load_base_controls(c, pid)
    catalog.invalidate(pid)
    if pr.get("bundle"):
        from . import templates

        templates.import_bundle(pid, pr["bundle"], user)
    return get_summary(pid)


def delete(pid: int) -> None:
    with db() as c:
        if c.execute("SELECT COUNT(*) FROM projects").fetchone()[0] <= 1:
            raise ValueError("No se puede eliminar el único proyecto")
        c.execute("DELETE FROM chat_messages WHERE session_id IN (SELECT id FROM chat_sessions WHERE project_id=?)", (pid,))
        c.execute("DELETE FROM chat_sessions WHERE project_id=?", (pid,))
        c.execute("DELETE FROM doc_chunks WHERE doc_id IN (SELECT id FROM documents WHERE project_id=?)", (pid,))
        for t in ("documents", "evidence", "snapshots", "soa", "records", "project_templates", "project_controls"):
            c.execute(f"DELETE FROM {t} WHERE project_id=?", (pid,))
        c.execute("DELETE FROM projects WHERE id=?", (pid,))
    catalog.invalidate(pid)
    from .. import rag

    rag.reset(pid)


def counts(pid: int) -> dict:
    with db() as c:
        q = lambda sql: c.execute(sql, (pid,)).fetchone()[0]  # noqa: E731
        out = {"controls": q("SELECT COUNT(*) FROM project_controls WHERE project_id=?"),
               "documents": q("SELECT COUNT(*) FROM documents WHERE project_id=?"),
               "evidence": q("SELECT COUNT(*) FROM evidence WHERE project_id=?"),
               "versions": q("SELECT COUNT(*) FROM snapshots WHERE project_id=?"),
               "templates": q("SELECT COUNT(*) FROM project_templates WHERE project_id=?")}
        for k, n in c.execute("SELECT kind, COUNT(*) FROM records WHERE project_id=? GROUP BY kind", (pid,)):
            out[k] = n
    return out


def get_summary(pid: int) -> dict:
    with db() as c:
        r = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    return {**dict(r), "counts": counts(pid)}


def list_all() -> list[dict]:
    with db() as c:
        ids = [r[0] for r in c.execute("SELECT id FROM projects ORDER BY id")]
    return [get_summary(i) for i in ids]
