import asyncio
import re

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect

from .. import graph, llm
from ..kb import frameworks
from ..catalog import BY_ID, CONTROLS
from .. import project as projectmod
from ..project import project_ctx
from ..models import AuditIn, ChatIn, SessionIn
from ..rag import retriever
from ..security import current_user, rate_limit, user_from_token
from ..services import audit, chat, history, soa

router = APIRouter(tags=["knowledge"], dependencies=[Depends(current_user), Depends(project_ctx)])


@router.get("/controls")
def controls(domain: str | None = None, q: str | None = None):
    rs = soa.rows()
    if domain:
        rs = [r for r in rs if r["domain"] == domain]
    if q:
        ql = q.lower()
        rs = [r for r in rs if ql in r["id"] or ql in r["name"].lower()]
    return rs


@router.get("/controls/{cid}")
def control(cid: str):
    if cid not in BY_ID:
        raise HTTPException(404, "Control no encontrado")
    row = next(r for r in soa.rows() if r["id"] == cid)
    nist, cis = frameworks.MAP.get(cid, (None, []))
    return {**row, "neighbors": graph.neighbors(cid),
            "frameworks": {"nist": nist, "nist_name": frameworks.NIST.get(nist), "cis": [{"id": c, "name": frameworks.CIS[c]} for c in cis]}}


@router.get("/graph")
def graph_view(types: str | None = None, domain: str | None = None, center: str | None = None, depth: int = Query(1, ge=1, le=3)):
    data = graph.export(set(types.split(",")) if types else None, domain, center, depth)
    m = {r["id"]: r for r in soa.rows()}
    for n in data["nodes"]:
        if n["id"] in m:
            n["maturity"], n["applicable"] = m[n["id"]]["maturity"], m[n["id"]]["applicable"]
    return data


async def _chat_turn(body: ChatIn, user: dict) -> dict:
    """Responde usando el historial de la conversación (si hay sesión) y guarda el turno."""
    hist = history.llm_history(user["email"], body.session_id) if body.session_id else None
    res = await chat.answer(body.message, body.mode, hist, user.get("name", ""))
    if body.session_id and res.get("sources") is not None:
        res["session"] = history.append_turn(user["email"], body.session_id, body.message, res)
    return res


@router.post("/chat", dependencies=[Depends(rate_limit("chat", 30))])
async def chat_endpoint(body: ChatIn, user: dict = Depends(current_user)):
    return await _chat_turn(body, user)


@router.get("/chat/sessions")
def chat_sessions(user: dict = Depends(current_user)):
    return history.list_sessions(user["email"])


@router.post("/chat/sessions")
def chat_session_new(body: SessionIn, user: dict = Depends(current_user)):
    return history.create(user["email"], body.title)


@router.get("/chat/sessions/{sid}")
def chat_session_get(sid: int, user: dict = Depends(current_user)):
    return history.get(user["email"], sid)


@router.patch("/chat/sessions/{sid}")
def chat_session_rename(sid: int, body: SessionIn, user: dict = Depends(current_user)):
    return history.rename(user["email"], sid, body.title)


@router.delete("/chat/sessions/{sid}")
def chat_session_delete(sid: int, user: dict = Depends(current_user)):
    history.delete(user["email"], sid)
    return {"ok": True}


@router.get("/search")
def search(q: str = Query(min_length=2, max_length=200), k: int = Query(8, ge=1, le=20)):
    hits = retriever.search(q, k)
    ctrl_ids = set(re.findall(r"\b[5-8]\.\d{1,2}\b", q))
    nodes = [graph.node_dict(n) for n in graph.match_nodes(q) if n in graph.get_graph()]
    return {"results": [{"kind": c["kind"], "title": c["title"], "ref": c["ref"], "control_id": c["control_id"],
                         "snippet": c["summary"][:240], "score": round(s, 3)} for c, s in hits],
            "entities": [n for n in nodes if n["type"] != "control" or n["id"] in ctrl_ids]}


@router.post("/audit")
async def audit_endpoint(body: AuditIn):
    if body.control_id not in BY_ID:
        raise HTTPException(404, "Control no encontrado")
    return await audit.generate(body.control_id)


@router.get("/compare/versions")
def compare_versions():
    return soa.compare_versions()


@router.get("/compare/frameworks")
def compare_frameworks():
    rows = []
    for c in [c for c in CONTROLS if c["catalog"] == "27001:2022"]:  # el mapeo NIST/CIS es de los controles ISO 27001:2022
        nist, cis = frameworks.MAP.get(c["id"], (None, []))
        rows.append({"id": c["id"], "name": c["name"], "domain_label": c["domain_label"], "nist": nist,
                     "nist_name": frameworks.NIST.get(nist), "cis": cis})
    mapped = [r for r in rows if r["nist"]]
    return {"note": "Correspondencias referenciales; valídalas antes de usarlas en una auditoría.",
            "mapped": len(mapped), "total": len(rows), "rows": rows,
            "cis_catalog": frameworks.CIS, "nist_catalog": frameworks.NIST}


ws_router = APIRouter()


@ws_router.websocket("/ws/chat")
async def ws_chat(ws: WebSocket, token: str = "", project: str = ""):
    user = user_from_token(token)
    if not user:
        await ws.close(code=4401)
        return
    try:
        projectmod._pid.set(projectmod.resolve(project))  # el WebSocket trabaja sobre el proyecto activo del cliente
    except Exception:  # noqa: BLE001
        await ws.close(code=4404)
        return
    await ws.accept()
    try:
        while True:
            data = await ws.receive_json()
            try:
                body = ChatIn(message=str(data.get("message", "")), mode=data.get("mode", "graphrag"), session_id=data.get("session_id"))
            except Exception:  # noqa: BLE001
                await ws.send_json({"type": "error", "detail": "Mensaje no válido"})
                continue
            await ws.send_json({"type": "status", "text": "Buscando en el corpus y recorriendo el grafo…"})
            task = asyncio.create_task(_chat_turn(body, user))
            try:
                while not task.done():
                    done, _ = await asyncio.wait({task}, timeout=10)
                    if not done:
                        await ws.send_json({"type": "status", "text": "Analizando la documentación del proyecto…"})
                res = await task
            except HTTPException as e:
                await ws.send_json({"type": "error", "detail": e.detail})
                continue
            finally:
                if not task.done():
                    task.cancel()
            words = res["answer"].split(" ")
            for i in range(0, len(words), 6):
                await ws.send_json({"type": "chunk", "text": " ".join(words[i:i + 6]) + " "})
                await asyncio.sleep(0.015)
            await ws.send_json({"type": "done", "payload": res})
    except WebSocketDisconnect:
        return
