"""Contexto de proyecto: cada petición trabaja sobre un proyecto (cabecera X-Project o ?project=)."""
from contextlib import contextmanager
from contextvars import ContextVar

from fastapi import Header, HTTPException, Request

from .db import db

_pid: ContextVar[int | None] = ContextVar("project_id", default=None)


def default_id() -> int:
    with db() as c:
        r = c.execute("SELECT MIN(id) FROM projects").fetchone()
    return int(r[0] or 1)


def current_id() -> int:
    pid = _pid.get()
    return pid if pid is not None else default_id()


def get(pid: int | None = None) -> dict:
    with db() as c:
        r = c.execute("SELECT * FROM projects WHERE id=?", (pid if pid is not None else current_id(),)).fetchone()
    if not r:
        raise HTTPException(404, "Proyecto no encontrado")
    return dict(r)


@contextmanager
def using(pid: int):
    tok = _pid.set(pid)
    try:
        yield
    finally:
        _pid.reset(tok)


def resolve(raw: str | None) -> int:
    if raw in (None, ""):
        return default_id()
    try:
        pid = int(raw)
    except ValueError:
        raise HTTPException(422, "Proyecto no válido")
    with db() as c:
        if not c.execute("SELECT 1 FROM projects WHERE id=?", (pid,)).fetchone():
            raise HTTPException(404, "Proyecto no encontrado")
    return pid


async def project_ctx(request: Request, x_project: str | None = Header(default=None)) -> int:
    """Dependencia (async a propósito: el ContextVar debe fijarse en la misma tarea que ejecuta el endpoint)."""
    pid = resolve(x_project or request.query_params.get("project"))
    _pid.set(pid)
    return pid
