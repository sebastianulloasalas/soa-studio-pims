"""Lógica del SoA: filas, métricas, instantáneas, diff, brechas y dashboard."""
import json
from datetime import datetime, timezone

from .. import graph
from ..db import db
from ..catalog import BY_ID, CONTROLS
from ..catalog import domains as project_domains
from ..project import current_id

MATURITY = ["Inexistente", "Inicial", "Repetible", "Definido", "Gestionado", "Optimizado"]
ACTIONS = {
    0: "Definir un responsable y una política mínima; levantar el estado actual del control.",
    1: "Documentar y aprobar el procedimiento; ejecutarlo al menos una vez y guardar el registro.",
    2: "Estandarizar el proceso, capacitar al responsable y programar la ejecución periódica.",
    3: "Definir indicadores de eficacia y recopilar evidencias recientes para auditoría.",
    4: "Mantener revisiones periódicas y buscar automatización para llegar a optimizado.",
    5: "Sostener la mejora continua y revisar el control tras cambios relevantes.",
}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def rows() -> list[dict]:
    pid = current_id()
    with db() as c:
        soa = {r["control_id"]: dict(r) for r in c.execute("SELECT * FROM soa WHERE project_id=?", (pid,))}
        ev = {r["control_id"]: r["n"] for r in c.execute("SELECT control_id, COUNT(*) n FROM evidence WHERE project_id=? GROUP BY control_id", (pid,))}
    out = []
    for ctl in CONTROLS:
        r = soa.get(ctl["id"], {})
        out.append({
            "id": ctl["id"], "name": ctl["name"], "domain": ctl["domain"], "domain_label": ctl["domain_label"],
            "tipo": ctl["tipo"], "summary": ctl["summary"], "refs2013": ctl["refs2013"], "is_new": ctl["is_new"],
            "catalog": ctl["catalog"], "extra": ctl["extra"],
            "applicable": bool(r.get("applicable", 1)), "justification": r.get("justification", ""),
            "responsible": r.get("responsible", ""), "maturity": r.get("maturity", 0), "target": r.get("target", 4),
            "evidence_count": ev.get(ctl["id"], 0), "updated_at": r.get("updated_at"), "updated_by": r.get("updated_by"),
        })
    return out


def compliance(rs: list[dict]) -> float:
    app = [r for r in rs if r["applicable"] and r["target"] > 0]
    tot = sum(r["target"] for r in app)
    return round(100 * sum(min(r["maturity"], r["target"]) for r in app) / tot, 1) if tot else 0.0


def update(control_id: str, patch: dict, user: str) -> dict:
    if control_id not in BY_ID:
        raise KeyError(control_id)
    with db() as c:
        pid = current_id()
        cur = dict(c.execute("SELECT * FROM soa WHERE project_id=? AND control_id=?", (pid, control_id)).fetchone())
        new = {**cur, **{k: v for k, v in patch.items() if v is not None}}
        if not new["applicable"] and not new["justification"].strip():
            raise ValueError("Un control no aplicable requiere una justificación")
        c.execute("UPDATE soa SET applicable=?,justification=?,responsible=?,maturity=?,target=?,updated_at=?,updated_by=? WHERE project_id=? AND control_id=?",
                  (int(new["applicable"]), new["justification"], new["responsible"], new["maturity"], new["target"], now(), user, pid, control_id))
    return next(r for r in rows() if r["id"] == control_id)


def _slim(rs: list[dict]) -> dict:
    return {r["id"]: {k: r[k] for k in ("applicable", "justification", "responsible", "maturity", "target")} for r in rs}


def create_snapshot(label: str, user: str, created_at: str | None = None) -> int:
    with db() as c:
        cur = c.execute("INSERT INTO snapshots(project_id,label,created_by,created_at,data) VALUES (?,?,?,?,?)",
                        (current_id(), label, user, created_at or now(), json.dumps(_slim(rows()))))
        return cur.lastrowid


def list_snapshots() -> list[dict]:
    with db() as c:
        out = []
        for r in c.execute("SELECT id,label,created_by,created_at,data FROM snapshots WHERE project_id=? ORDER BY id", (current_id(),)):
            data = json.loads(r["data"])
            rs = [{"id": k, **v} for k, v in data.items()]
            out.append({"id": r["id"], "label": r["label"], "created_by": r["created_by"], "created_at": r["created_at"],
                        "compliance": compliance(rs)})
    return out


def snapshot_data(ref: str) -> dict:
    if ref == "current":
        return _slim(rows())
    with db() as c:
        r = c.execute("SELECT data FROM snapshots WHERE id=? AND project_id=?", (int(ref), current_id())).fetchone()
    if not r:
        raise KeyError(ref)
    return json.loads(r["data"])


def diff(a: str, b: str) -> list[dict]:
    da, db_ = snapshot_data(a), snapshot_data(b)
    out = []
    for cid, nb in db_.items():
        na = da.get(cid)
        if not na:
            continue
        ch = {k: [na[k], nb[k]] for k in nb if na.get(k) != nb[k]}
        if ch:
            out.append({"control_id": cid, "name": BY_ID[cid]["name"] if cid in BY_ID else cid, "changes": ch})
    return out


def dashboard() -> dict:
    rs = rows()
    app = [r for r in rs if r["applicable"]]
    domains = []
    for key, label in project_domains():
        d = [r for r in rs if r["domain"] == key]
        da = [r for r in d if r["applicable"]]
        domains.append({"key": key, "label": label, "total": len(d), "applicable": len(da),
                        "avg_maturity": round(sum(r["maturity"] for r in da) / len(da), 2) if da else 0,
                        "compliance": compliance(d)})
    dist = [sum(1 for r in app if r["maturity"] == m) for m in range(6)]
    gaps = gap_analysis()
    return {
        "compliance": compliance(rs), "total": len(rs), "applicable": len(app), "not_applicable": len(rs) - len(app),
        "without_justification": sum(1 for r in rs if not r["applicable"] and not r["justification"]),
        "with_evidence": sum(1 for r in app if r["evidence_count"] > 0),
        "gaps_open": sum(1 for g in gaps if g["gap"] > 0), "critical": sum(1 for g in gaps if g["priority"] == "critica"),
        "domains": domains, "distribution": dist, "top_gaps": gaps[:8], "evolution": list_snapshots(),
    }


def _plan_hint(r: dict) -> str:
    """Si la plantilla del proyecto vincula actividades del plan o riesgos al control, se citan en la acción sugerida."""
    x = r.get("extra") or {}
    bits = [f"actividades del plan {', '.join(x['plan'])}" for _ in [0] if x.get("plan")] + [f"riesgos {', '.join(x['riesgos'])}" for _ in [0] if x.get("riesgos")]
    return f" (Vinculado a {' y '.join(bits)}.)" if bits else ""


def gap_analysis() -> list[dict]:
    out = []
    for r in rows():
        if not r["applicable"]:
            continue
        gap = max(0, r["target"] - r["maturity"])
        imp = graph.impact(r["id"])
        score = round(gap * (1 + 0.15 * imp), 2)
        if gap == 0:
            pr = "ok"
        elif r["maturity"] <= 1 and gap >= 3:
            pr = "critica"
        elif gap >= 3 or (gap >= 2 and imp >= 4):
            pr = "alta"
        elif gap >= 2:
            pr = "media"
        else:
            pr = "baja"
        out.append({"id": r["id"], "name": r["name"], "domain": r["domain"], "domain_label": r["domain_label"],
                    "maturity": r["maturity"], "target": r["target"], "gap": gap, "impact": imp, "score": score,
                    "priority": pr, "action": ACTIONS[r["maturity"]] + _plan_hint(r), "evidence_count": r["evidence_count"]})
    out.sort(key=lambda g: (-g["score"], g["id"]))
    return out


def compare_versions() -> dict:
    rev: dict[str, list[str]] = {}
    CONTROLS_ = [c for c in CONTROLS if c["catalog"] == "27001:2022"]  # solo los del Anexo A 2022 tienen equivalencia con 2013
    for c in CONTROLS_:
        for ref in c["refs2013"]:
            rev.setdefault(ref, []).append(c["id"])
    merged = [c for c in CONTROLS_ if len(c["refs2013"]) > 1]
    return {
        "summary": {"controls2022": len(CONTROLS_), "refs2013": len(rev), "new": sum(c["is_new"] for c in CONTROLS_),
                    "merged": len(merged)},
        "rows": [{"id": c["id"], "name": c["name"], "domain_label": c["domain_label"], "refs2013": c["refs2013"],
                  "is_new": c["is_new"]} for c in CONTROLS_],
        "reverse": [{"ref2013": k, "controls2022": v} for k, v in sorted(rev.items(), key=lambda kv: [int(x) if x.isdigit() else 0 for x in kv[0][2:].split(".")])],
    }
