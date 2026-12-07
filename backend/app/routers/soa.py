import json

from fastapi import APIRouter, Depends, HTTPException

from ..db import db
from ..catalog import BY_ID
from ..project import current_id, project_ctx
from ..models import EvidenceIn, SnapshotIn, SoaUpdate
from ..security import current_user, require_roles
from ..services import soa

router = APIRouter(tags=["soa"], dependencies=[Depends(current_user), Depends(project_ctx)])
editor = require_roles("admin", "analista")


@router.get("/soa")
def get_soa():
    return {"rows": soa.rows(), "maturity_scale": soa.MATURITY}


@router.put("/soa/{cid}")
def put_soa(cid: str, body: SoaUpdate, user: dict = Depends(editor)):
    try:
        return soa.update(cid, body.model_dump(), user["email"])
    except KeyError:
        raise HTTPException(404, "Control no encontrado")
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.get("/soa/{cid}/evidence")
def list_evidence(cid: str):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM evidence WHERE project_id=? AND control_id=? ORDER BY id DESC", (current_id(), cid))]


@router.post("/soa/{cid}/evidence")
def add_evidence(cid: str, body: EvidenceIn, user: dict = Depends(editor)):
    if cid not in BY_ID:
        raise HTTPException(404, "Control no encontrado")
    with db() as c:
        cur = c.execute("INSERT INTO evidence(project_id,control_id,title,url,note,created_by) VALUES (?,?,?,?,?,?)",
                        (current_id(), cid, body.title, body.url, body.note, user["email"]))
        return dict(c.execute("SELECT * FROM evidence WHERE id=?", (cur.lastrowid,)).fetchone())


@router.delete("/soa/evidence/{eid}")
def del_evidence(eid: int, _: dict = Depends(editor)):
    with db() as c:
        if not c.execute("DELETE FROM evidence WHERE id=? AND project_id=?", (eid, current_id())).rowcount:
            raise HTTPException(404, "Evidencia no encontrada")
    return {"ok": True}


@router.get("/soa-versions")
def versions():
    return soa.list_snapshots()


@router.post("/soa-versions")
def snapshot(body: SnapshotIn, user: dict = Depends(editor)):
    return {"id": soa.create_snapshot(body.label, user["email"])}


@router.get("/soa-diff")
def soa_diff(a: str, b: str = "current"):
    try:
        return {"a": a, "b": b, "changes": soa.diff(a, b)}
    except (KeyError, ValueError):
        raise HTTPException(404, "Versión no encontrada")


@router.get("/dashboard")
def dashboard():
    return soa.dashboard()


@router.get("/gaps")
def gaps():
    return soa.gap_analysis()


@router.get("/backup")
def backup(_: dict = Depends(editor)):
    with db() as c:
        ev = [dict(r) for r in c.execute("SELECT control_id,title,url,note,created_by,created_at FROM evidence WHERE project_id=?", (current_id(),))]
        snaps = [dict(r) for r in c.execute("SELECT label,created_by,created_at,data FROM snapshots WHERE project_id=? ORDER BY id", (current_id(),))]
    return {"version": 1, "project": current_id(), "exported_at": soa.now(), "rows": soa.rows(), "evidence": ev, "snapshots": snaps}


@router.post("/restore")
def restore(payload: dict, user: dict = Depends(require_roles("admin"))):
    if payload.get("version") != 1 or not isinstance(payload.get("rows"), list):
        raise HTTPException(422, "Archivo de respaldo no válido")
    n = 0
    with db() as c:
        for r in payload["rows"]:
            cid = str(r.get("id", ""))
            if cid in BY_ID:
                m, t = max(0, min(5, int(r.get("maturity", 0)))), max(0, min(5, int(r.get("target", 4))))
                c.execute("UPDATE soa SET applicable=?,justification=?,responsible=?,maturity=?,target=?,updated_at=?,updated_by=? WHERE project_id=? AND control_id=?",
                          (int(bool(r.get("applicable", True))), str(r.get("justification", ""))[:1000], str(r.get("responsible", ""))[:120], m, t, soa.now(), user["email"], current_id(), cid))
                n += 1
        for e in payload.get("evidence", [])[:2000]:
            if str(e.get("control_id")) in BY_ID:
                c.execute("INSERT INTO evidence(project_id,control_id,title,url,note,created_by) VALUES (?,?,?,?,?,?)",
                          (current_id(), e["control_id"], str(e.get("title", ""))[:160], str(e.get("url", ""))[:500] if str(e.get("url", "")).startswith("http") else "", str(e.get("note", ""))[:500], user["email"]))
        for s in payload.get("snapshots", [])[:200]:
            try:
                json.loads(s["data"])
                c.execute("INSERT INTO snapshots(project_id,label,created_by,created_at,data) VALUES (?,?,?,?,?)", (current_id(), str(s["label"])[:100], s.get("created_by"), s.get("created_at"), s["data"]))
            except Exception:  # noqa: BLE001
                continue
    return {"restored_controls": n}
