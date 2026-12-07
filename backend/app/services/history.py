"""Historial del asistente: conversaciones privadas por usuario y proyecto, guardadas en la base de datos."""
import json

from fastapi import HTTPException

from ..db import db
from ..project import current_id

MAX_SESSIONS, MAX_MESSAGES = 60, 300


def _owned(c, sid: int, email: str):
    r = c.execute("SELECT * FROM chat_sessions WHERE id=? AND project_id=? AND user_email=?", (sid, current_id(), email)).fetchone()
    if not r:
        raise HTTPException(404, "Conversación no encontrada")
    return r


def create(email: str, title: str = "Nueva conversación") -> dict:
    with db() as c:
        cur = c.execute("INSERT INTO chat_sessions(project_id,user_email,title) VALUES (?,?,?)", (current_id(), email, title[:80] or "Nueva conversación"))
        old = c.execute("SELECT id FROM chat_sessions WHERE project_id=? AND user_email=? ORDER BY updated_at DESC, id DESC LIMIT -1 OFFSET ?",
                        (current_id(), email, MAX_SESSIONS)).fetchall()
        for (oid,) in old:  # conserva solo las más recientes
            c.execute("DELETE FROM chat_sessions WHERE id=?", (oid,))
        sid = cur.lastrowid
    return get_meta(email, sid)


def get_meta(email: str, sid: int) -> dict:
    with db() as c:
        r = _owned(c, sid, email)
        n = c.execute("SELECT COUNT(*) FROM chat_messages WHERE session_id=?", (sid,)).fetchone()[0]
    return {"id": r["id"], "title": r["title"], "created_at": r["created_at"], "updated_at": r["updated_at"], "n_messages": n}


def list_sessions(email: str) -> list[dict]:
    with db() as c:
        rows = c.execute("SELECT s.id,s.title,s.created_at,s.updated_at,(SELECT COUNT(*) FROM chat_messages m WHERE m.session_id=s.id) n "
                         "FROM chat_sessions s WHERE s.project_id=? AND s.user_email=? ORDER BY s.updated_at DESC, s.id DESC", (current_id(), email)).fetchall()
    return [{"id": r["id"], "title": r["title"], "created_at": r["created_at"], "updated_at": r["updated_at"], "n_messages": r["n"]} for r in rows]


def get(email: str, sid: int) -> dict:
    with db() as c:
        s = _owned(c, sid, email)
        msgs = c.execute("SELECT id,role,text,payload,created_at FROM chat_messages WHERE session_id=? ORDER BY id", (sid,)).fetchall()
    return {"id": s["id"], "title": s["title"], "updated_at": s["updated_at"],
            "messages": [{"id": m["id"], "role": m["role"], "text": m["text"], "created_at": m["created_at"],
                          "res": json.loads(m["payload"]) if m["payload"] else None} for m in msgs]}


def rename(email: str, sid: int, title: str) -> dict:
    with db() as c:
        _owned(c, sid, email)
        c.execute("UPDATE chat_sessions SET title=? WHERE id=?", (title.strip()[:80] or "Conversación", sid))
    return get_meta(email, sid)


def delete(email: str, sid: int) -> None:
    with db() as c:
        _owned(c, sid, email)
        c.execute("DELETE FROM chat_sessions WHERE id=?", (sid,))


def llm_history(email: str, sid: int, limit: int = 8) -> list[dict]:
    """Últimos turnos para dar contexto a las preguntas de seguimiento."""
    with db() as c:
        _owned(c, sid, email)
        rows = c.execute("SELECT role,text,payload FROM chat_messages WHERE session_id=? ORDER BY id DESC LIMIT ?", (sid, limit)).fetchall()
    out = []
    for r in reversed(rows):
        controls: list[str] = []
        entities: list = []
        case: dict = {}
        if r["payload"]:
            try:
                pl = json.loads(r["payload"])
                controls = [s["control_id"] for s in pl.get("sources", []) if s.get("control_id")][:3]
                entities = pl.get("entities", [])
                case = pl.get("case") or {}
            except Exception:  # noqa: BLE001
                controls = []
        out.append({"role": "user" if r["role"] == "user" else "model", "text": r["text"],
                    "controls": controls, "entities": entities, "case": case})
    return out


def append_turn(email: str, sid: int, question: str, result: dict) -> dict:
    """Guarda pregunta y respuesta; el título de la conversación sale de la primera pregunta."""
    with db() as c:
        s = _owned(c, sid, email)
        n = c.execute("SELECT COUNT(*) FROM chat_messages WHERE session_id=?", (sid,)).fetchone()[0]
        if n >= MAX_MESSAGES:
            raise HTTPException(409, "Esta conversación llegó al límite; empieza una nueva.")
        c.execute("INSERT INTO chat_messages(session_id,role,text) VALUES (?,?,?)", (sid, "user", question))
        c.execute("INSERT INTO chat_messages(session_id,role,text,payload) VALUES (?,?,?,?)", (sid, "bot", result["answer"], json.dumps(result, ensure_ascii=False)))
        title = (question.strip().replace("\n", " ")[:60] if n == 0 and s["title"] == "Nueva conversación" else s["title"])
        c.execute("UPDATE chat_sessions SET title=?, updated_at=datetime('now') WHERE id=?", (title, sid))
    return get_meta(email, sid)
