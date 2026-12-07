"""Construcción del índice de conocimiento del proyecto (controles + guías + base de plantillas + documentos)."""
import json

from .. import rag
from ..catalog import load
from ..chunking import record_text
from ..db import db
from ..kb.guides import GUIDES
from ..project import current_id


REC_LABEL = {"treatment": "Tratamiento", "risk": "Riesgo", "requirement": "Requisito", "plan": "Actividad del plan", "approval": "Aprobación"}


def _meta(**kw) -> dict:
    base = {"doc": "", "location": "", "section": "", "page": None, "frag": None, "nfrag": None, "doc_id": None, "ord": None}
    return {**base, **kw}


def build_chunks(pid: int) -> list[dict]:
    with db() as conn:
        files = {r["code"]: r["filename"] for r in conn.execute("SELECT code,filename FROM project_templates WHERE project_id=?", (pid,))}
    chunks = []
    for c in load(pid):
        if c["catalog"] == "27001:2022" or not c["catalog"]:
            eq = ", ".join(c["refs2013"]) if c["refs2013"] else "control nuevo en 2022"
            text = (f"Control {c['id']} {c['name']}. Tema: {c['domain_label']}. Tipo: {c['tipo']}. "
                    f"{c['summary']} Equivalencia 2013: {eq}. {c['keywords']}")
            loc = f"Catálogo de controles del proyecto › {c['domain_label']} › control {c['id']}"
        else:  # controles que vienen de plantillas del proyecto (p. ej. Anexo A de ISO/IEC 27701)
            x = c["extra"]
            parts = [f"Control {c['id']} {c['name']}. Tema: {c['domain_label']}.", c["summary"],
                     f"Riesgos vinculados: {', '.join(x['riesgos'])}." if x.get("riesgos") else "",
                     f"Actividades del plan: {', '.join(x['plan'])}." if x.get("plan") else "",
                     f"Estado: {x['estado']}." if x.get("estado") else "", f"Evidencia: {x['evidencia']}" if x.get("evidencia") else "",
                     f"Documento PIMS: {x['documento']}." if x.get("documento") else "", f"Artículos: {x['articulos']}." if x.get("articulos") else "",
                     c["keywords"]]
            text = " ".join(p for p in parts if p)
            loc = f"{files.get(x.get('fuente', ''), x.get('fuente') or 'Plantilla del proyecto')} › {c['domain_label']} › control {c['id']}"
        chunks.append({"id": f"ctrl-{c['id']}", "kind": "control", "title": f"{c['id']} {c['name']}",
                       "ref": f"Anexo A · {c['id']}", "control_id": c["id"], "text": text, "summary": c["summary"] or c["name"],
                       **_meta(doc=loc.split(" › ")[0], location=loc, section=c["domain_label"])})
    for i, (title, body, kw) in enumerate(GUIDES):
        chunks.append({"id": f"guide-{i}", "kind": "guide", "title": title, "ref": "Guía interna",
                       "control_id": None, "text": f"{title}. {body} {kw}", "summary": body,
                       **_meta(doc="Guía interna de SoA Studio", location=f"Guía interna de SoA Studio › {title}", section=title)})
    with db() as conn:
        recs = conn.execute("SELECT id,kind,key,data,source FROM records WHERE project_id=? AND kind NOT IN ('clause_link','threat_cat','vuln_cat','asset_cat')", (pid,)).fetchall()
        rows = conn.execute("SELECT c.id,c.doc_id,c.page,c.text,c.ord,c.section,d.name,d.n_chunks FROM doc_chunks c JOIN documents d ON d.id=c.doc_id WHERE d.project_id=?", (pid,)).fetchall()
    for r in recs:
        title, text = record_text(r["kind"], r["key"], json.loads(r["data"]))
        fname = files.get(r["source"], r["source"] or "Plantilla")
        chunks.append({"id": f"rec-{r['id']}", "kind": "doc", "title": title, "ref": f"{r['source'] or 'Plantilla'} · {r['key']}",
                       "control_id": None, "text": text, "summary": text,
                       **_meta(doc=fname, location=f"{fname} › {REC_LABEL.get(r['kind'], r['kind'])} {r['key']}", section=f"{REC_LABEL.get(r['kind'], r['kind'])} {r['key']}")})
    for r in rows:
        page = f" · p. {r['page']}" if r["page"] else ""
        sec = f" · {r['section']}" if r["section"] else ""
        parts = [r["name"]] + ([f"sección «{r['section']}»"] if r["section"] else []) + ([f"p. {r['page']}"] if r["page"] else []) + [f"fragmento {r['ord'] + 1} de {r['n_chunks']}"]
        chunks.append({"id": f"doc-{r['id']}", "kind": "doc", "title": r["name"], "ref": f"{r['name']}{sec}{page}",
                       "control_id": None, "text": r["text"], "summary": r["text"],
                       **_meta(doc=r["name"], location=" › ".join(parts), section=r["section"], page=r["page"], frag=r["ord"] + 1, nfrag=r["n_chunks"], doc_id=r["doc_id"], ord=r["ord"])})
    return chunks


rag.set_builder(build_chunks)


def rebuild_index() -> int:
    """Reconstruye el índice del proyecto activo."""
    pid = current_id()
    rag.reset(pid)
    return len(rag.get_retriever(pid).chunks)


def add_document(pid: int, name: str, pages, user: str, source: str = "usuario") -> tuple[int, int]:
    chunks = [(p, sec, t) for p, text in pages for sec, t in rag.chunk_sections(text)]
    if not chunks:
        raise ValueError("No se encontró texto extraíble (los PDF escaneados requieren OCR)")
    with db() as c:
        if source == "plantilla":  # reimportar la misma plantilla reemplaza la anterior
            c.execute("DELETE FROM documents WHERE project_id=? AND name=? AND source='plantilla'", (pid, name))
        cur = c.execute("INSERT INTO documents(project_id,name,kind,uploaded_by,n_chunks,source) VALUES (?,?,?,?,?,?)",
                        (pid, name, name.rsplit(".", 1)[-1].lower(), user, len(chunks), source))
        doc_id = cur.lastrowid
        c.executemany("INSERT INTO doc_chunks(doc_id,ord,page,text,section) VALUES (?,?,?,?,?)", [(doc_id, i, p, t, sec) for i, (p, sec, t) in enumerate(chunks)])
    return doc_id, len(chunks)
