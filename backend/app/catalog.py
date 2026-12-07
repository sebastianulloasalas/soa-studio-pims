"""Catálogo de controles del proyecto activo (cargado desde su base de datos de plantillas).

`CONTROLS` y `BY_ID` se comportan como la lista/diccionario estáticos de antes, pero leen el proyecto actual.
"""
import json
from collections.abc import Mapping, Sequence

from .db import db
from .project import current_id

_cache: dict[int, list[dict]] = {}
_idx: dict[int, dict[str, dict]] = {}


def load(pid: int) -> list[dict]:
    if pid not in _cache:
        with db() as c:
            rows = c.execute("SELECT * FROM project_controls WHERE project_id=? ORDER BY ord, rowid", (pid,)).fetchall()
        _cache[pid] = [{
            "id": r["control_id"], "name": r["name"], "domain": r["domain"], "domain_label": r["domain_label"], "family": r["family"],
            "tipo": r["tipo"], "summary": r["summary"], "keywords": r["keywords"], "refs2013": json.loads(r["refs2013"] or "[]"),
            "is_new": bool(r["is_new"]), "catalog": r["catalog"], "extra": json.loads(r["extra"] or "{}"),
        } for r in rows]
    return _cache[pid]


def index(pid: int) -> dict[str, dict]:
    if pid not in _idx or pid not in _cache:
        _idx[pid] = {c["id"]: c for c in load(pid)}
    return _idx[pid]


def invalidate(pid: int | None = None) -> None:
    from . import graph  # el grafo depende del catálogo

    if pid is None:
        _cache.clear()
        _idx.clear()
    else:
        _cache.pop(pid, None)
        _idx.pop(pid, None)
    graph.invalidate(pid)


def domains(pid: int | None = None) -> list[tuple[str, str]]:
    seen: dict[str, str] = {}
    for c in load(pid if pid is not None else current_id()):
        seen.setdefault(c["domain"], c["domain_label"])
    return list(seen.items())


class _Controls(Sequence):
    def __getitem__(self, i):
        return load(current_id())[i]

    def __len__(self):
        return len(load(current_id()))


class _ById(Mapping):
    def __getitem__(self, k):
        return index(current_id())[k]

    def __iter__(self):
        return iter(index(current_id()))

    def __len__(self):
        return len(load(current_id()))

    def __contains__(self, k):
        return k in index(current_id())


CONTROLS = _Controls()
BY_ID = _ById()
