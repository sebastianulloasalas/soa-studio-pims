"""Proyectos: selección, alta y base de datos de plantillas (cada proyecto ajusta todas las demás secciones)."""
import json

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile

from ..db import db
from ..models import ProjectIn, ProjectPatch
from ..project import resolve
from ..security import current_user, require_roles
from ..services import projects as svc
from ..services import templates as tpl

router = APIRouter(tags=["projects"], dependencies=[Depends(current_user)])
editor = require_roles("admin", "analista")
admin_only = require_roles("admin")
MAX_TEMPLATE_BYTES = 25 * 1024 * 1024


def _pid(pid: int) -> int:
    return resolve(str(pid))


@router.get("/projects")
def list_projects():
    return {"projects": svc.list_all(), "presets": list(svc.presets().values())}


@router.post("/projects")
def create_project(body: ProjectIn, user: dict = Depends(editor)):
    try:
        return svc.create(body.name, body.preset, body.description, user["email"], body.code)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.get("/projects/{pid}")
def get_project(pid: int):
    pid = _pid(pid)
    with db() as c:
        temps = [dict(r) for r in c.execute("SELECT id,filename,code,kind,detail,n_records,uploaded_by,created_at FROM project_templates WHERE project_id=? ORDER BY id", (pid,))]
    s = svc.get_summary(pid)
    kinds = [{"kind": k, "label": lbl, "count": s["counts"].get(k, 0)} for k, (lbl, _) in tpl.KINDS.items() if s["counts"].get(k, 0)]
    return {**s, "templates": temps, "kinds": kinds}


@router.patch("/projects/{pid}")
def patch_project(pid: int, body: ProjectPatch, _: dict = Depends(editor)):
    pid = _pid(pid)
    with db() as c:
        if body.name is not None:
            c.execute("UPDATE projects SET name=? WHERE id=?", (body.name, pid))
        if body.description is not None:
            c.execute("UPDATE projects SET description=? WHERE id=?", (body.description, pid))
    return svc.get_summary(pid)


@router.delete("/projects/{pid}")
def delete_project(pid: int, _: dict = Depends(admin_only)):
    pid = _pid(pid)
    try:
        svc.delete(pid)
    except ValueError as e:
        raise HTTPException(409, str(e))
    return {"ok": True}


@router.post("/projects/{pid}/templates")
async def add_templates(pid: int, files: list[UploadFile] = File(...), user: dict = Depends(editor)):
    pid = _pid(pid)
    if not files or len(files) > 40:
        raise HTTPException(422, "Sube entre 1 y 40 archivos")
    payload = []
    for f in files:
        data = await f.read(MAX_TEMPLATE_BYTES + 1)
        if len(data) > MAX_TEMPLATE_BYTES:
            raise HTTPException(413, f"«{f.filename}» supera {MAX_TEMPLATE_BYTES // 1024 // 1024} MB")
        payload.append((f.filename or "archivo", data))
    import asyncio

    reports = await asyncio.to_thread(tpl.import_many, pid, payload, user["email"])
    return {"reports": reports, "ok": sum(1 for r in reports if r["ok"] and not r.get("warning")), "failed": sum(1 for r in reports if not r["ok"]), "project": svc.get_summary(pid)}


@router.get("/projects/{pid}/records")
def records(pid: int, kind: str = Query(max_length=30), q: str = Query("", max_length=100)):
    pid = _pid(pid)
    if kind not in tpl.KINDS:
        raise HTTPException(404, "Tipo de registro desconocido")
    label, cols = tpl.KINDS[kind]
    with db() as c:
        rows = [{"key": r["key"], "source": r["source"], **json.loads(r["data"])} for r in c.execute("SELECT key,data,source FROM records WHERE project_id=? AND kind=? ORDER BY ord,id", (pid, kind))]
    if q:
        ql = q.lower()
        rows = [r for r in rows if ql in json.dumps(r, ensure_ascii=False).lower()]
    flat = [{k: (", ".join(v) if isinstance(v, list) else v) for k, v in r.items()} for r in rows]
    return {"kind": kind, "label": label, "columns": [{"key": k, "label": l} for k, l in cols], "rows": flat}
