import os
import re

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from ..config import settings
from ..db import db
from ..project import current_id, project_ctx
from ..rag import extract_text, retriever
from ..security import current_user, require_roles
from ..services.kb import add_document, rebuild_index

router = APIRouter(tags=["documents"], dependencies=[Depends(current_user), Depends(project_ctx)])
editor = require_roles("admin", "analista")


@router.get("/documents")
def list_docs():
    with db() as c:
        return [dict(r) for r in c.execute("SELECT id,name,kind,uploaded_by,created_at,n_chunks,source FROM documents WHERE project_id=? ORDER BY id DESC", (current_id(),))]


@router.post("/documents")
async def upload(file: UploadFile = File(...), user: dict = Depends(editor)):
    name = re.sub(r"[^\w.\- ()]", "_", os.path.basename(file.filename or "documento"))[:120]
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, f"El archivo supera {settings.max_upload_bytes // 1024 // 1024} MB")
    try:
        pages = extract_text(name, data)
    except ValueError as e:
        raise HTTPException(415, str(e))
    except Exception:  # noqa: BLE001
        raise HTTPException(422, "No se pudo leer el archivo (¿está dañado o protegido?)")
    try:
        doc_id, n = add_document(current_id(), name, pages, user["email"])
    except ValueError as e:
        raise HTTPException(422, str(e))
    rebuild_index()
    return {"id": doc_id, "name": name, "chunks": n}


@router.delete("/documents/{doc_id}")
def delete(doc_id: int, _: dict = Depends(editor)):
    with db() as c:
        if not c.execute("DELETE FROM documents WHERE id=? AND project_id=?", (doc_id, current_id())).rowcount:
            raise HTTPException(404, "Documento no encontrado")
        c.execute("DELETE FROM project_templates WHERE doc_id=? AND project_id=?", (doc_id, current_id()))
    rebuild_index()
    return {"ok": True}


@router.post("/reindex")
def reindex(_: dict = Depends(editor)):
    return {"chunks": rebuild_index(), "embedder": retriever.embedder_name}


@router.get("/documents/{doc_id}/fragments/{ord_}")
def fragment(doc_id: int, ord_: int):
    """Fragmento exacto de un documento con el contexto anterior y siguiente (para verificar una cita)."""
    with db() as c:
        d = c.execute("SELECT id,name,n_chunks,source FROM documents WHERE id=? AND project_id=?", (doc_id, current_id())).fetchone()
        if not d:
            raise HTTPException(404, "Documento no encontrado")
        rows = {r["ord"]: dict(r) for r in c.execute("SELECT ord,page,section,text FROM doc_chunks WHERE doc_id=? AND ord BETWEEN ? AND ?", (doc_id, ord_ - 1, ord_ + 1))}
    if ord_ not in rows:
        raise HTTPException(404, "Fragmento no encontrado")
    cur = rows[ord_]
    return {"doc_id": d["id"], "name": d["name"], "source": d["source"], "frag": ord_ + 1, "nfrag": d["n_chunks"], "page": cur["page"], "section": cur["section"],
            "text": cur["text"], "before": rows.get(ord_ - 1, {}).get("text"), "after": rows.get(ord_ + 1, {}).get("text")}
