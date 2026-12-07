"""Herramientas que usan los agentes. Todas devuelven {"summary": markdown, "data": {...}}."""
from .. import graph
from ..catalog import BY_ID, CONTROLS, domains
from ..rag import retriever
from ..services import audit, chat, citations, soa

# Controles del Anexo A de ISO/IEC 27001:2022 que sustentan la protección de datos personales (PII).
PRIVACY_IDS = ["5.12", "5.13", "5.14", "5.19", "5.20", "5.31", "5.33", "5.34", "6.6", "7.14", "8.3", "8.10", "8.11", "8.12", "8.24"]
EDITOR_ROLES = ("admin", "analista")


class ToolError(Exception):
    pass


def _norm_domain(d):
    if not d:
        return None
    d = str(d).lower().replace("í", "i").replace("ó", "o").replace("é", "e").replace("á", "a")
    valid = [k for k, _ in domains()]
    if d not in valid:
        raise ToolError(f"Dominio no válido: {d}. Usa uno de: {', '.join(valid)}.")
    return d


def _cid(args) -> str:
    cid = str(args.get("control_id", "")).strip()
    if cid not in BY_ID:
        raise ToolError(f"Control no encontrado: {cid or '(vacío)'}")
    return cid


def _ctrl_source(cid: str, query: str = "") -> list[dict]:
    """La ficha del control (con su ubicación en la plantilla o catálogo) como fuente citable."""
    c = retriever.by_control(cid)
    return [citations.source_payload(1, c, 1.0, query or c["title"])] if c else []


def _rows(domain):
    rs = soa.rows()
    return [r for r in rs if r["domain"] == domain] if domain else rs


async def estado_soa(args, ctx):
    dom = _norm_domain(args.get("domain"))
    rs = _rows(dom)
    app = [r for r in rs if r["applicable"]]
    avg = round(sum(r["maturity"] for r in app) / len(app), 2) if app else 0
    pct = soa.compliance(rs)
    lines = [f"• Controles {'del dominio ' + dom if dom else 'del SoA'}: **{len(rs)}** ({len(app)} aplicables, {len(rs) - len(app)} no aplicables).",
             f"• Madurez promedio de los aplicables: **{avg}/5**. Cumplimiento ponderado frente al objetivo: **{pct}%**.",
             f"• Con evidencia registrada: **{sum(1 for r in app if r['evidence_count'])}** de {len(app)}."]
    return {"summary": "\n".join(lines), "data": {"total": len(rs), "applicable": len(app), "avg_maturity": avg, "compliance": pct}}


async def analizar_brechas(args, ctx):
    dom = _norm_domain(args.get("domain"))
    limit = max(1, min(int(args.get("limit", 5)), 10))
    gaps = [g for g in soa.gap_analysis() if g["gap"] > 0 and (not dom or g["domain"] == dom)]
    top = gaps[:limit]
    if not top:
        return {"summary": "• No hay brechas abiertas en el alcance indicado.", "data": {"ids": [], "items": []}}
    lines = [f"• **{g['id']} {g['name']}** — prioridad **{g['priority']}**, madurez {g['maturity']}→{g['target']}, impacto {g['impact']}. Acción: {g['action']}" for g in top]
    return {"summary": f"{len(gaps)} brechas abiertas; las {len(top)} más importantes:\n" + "\n".join(lines),
            "data": {"ids": [g["id"] for g in top], "items": top, "open": len(gaps)}}


async def controles_privacidad(args, ctx):
    rs = {r["id"]: r for r in soa.rows()}
    own = [r["id"] for r in rs.values() if r["catalog"] == "27701:2025" and r["domain"] == "a1"]  # controles de privacidad del propio proyecto (Anexo A.1)
    items = [rs[i] for i in (own or PRIVACY_IDS) if i in rs]
    gap_ids = [r["id"] for r in sorted(items, key=lambda r: r["maturity"] - r["target"]) if r["applicable"] and r["maturity"] < r["target"]]
    lines = []
    for r in items:
        st = "no aplicable" if not r["applicable"] else f"madurez {r['maturity']}/{r['target']}"
        flag = " ⚠ sin justificación" if (not r["applicable"] and not r["justification"].strip()) else ""
        lines.append(f"• **{r['id']} {r['name']}**: {st}{flag}.")
    return {"summary": f"Controles que sustentan la protección de datos personales ({len(items)}):\n" + "\n".join(lines),
            "data": {"ids": [r["id"] for r in items], "gap_ids": gap_ids}}


async def buscar_normativa(args, ctx):
    q = str(args.get("query", "")).strip()
    if len(q) < 2:
        raise ToolError("La consulta está vacía")
    hits = retriever.search(q, int(args.get("k", 4)))
    ents = [graph.node_dict(n) for n in graph.match_nodes(q)]
    srcs = [citations.source_payload(i, c, s, q) for i, (c, s) in enumerate(hits, 1)]
    lines = [f"• **{s['title']}** — {s['location']}: «{s['excerpt'][:220]}»" for s in srcs] or ["• Sin resultados relevantes."]
    if ents:
        lines.append("• Entidades del grafo detectadas: " + ", ".join(f"{e['label']} ({e['type']})" for e in ents[:5]) + ".")
    return {"summary": "\n".join(lines), "data": {"ids": [c["control_id"] for c, _ in hits if c.get("control_id")], "sources": srcs}}


async def consultar_grafo(args, ctx):
    cid = _cid(args)
    ns = graph.neighbors(cid)
    groups: dict[str, list[str]] = {}
    for n in ns:
        groups.setdefault(n["rel"], []).append(n["label"] if n["type"] != "control" else f"{n['id']} {n['label']}")
    if not groups:
        return {"summary": f"• {cid} {BY_ID[cid]['name']}: sin relaciones en el grafo.", "data": {"relations": {}}}
    lines = [f"• {cid} **{BY_ID[cid]['name']}** — " + "; ".join(f"{graph.REL_LABEL.get(k, k)}: {', '.join(v[:4])}" for k, v in groups.items()) + "."]
    return {"summary": "\n".join(lines), "data": {"relations": groups, "sources": _ctrl_source(cid)}}


async def clausulas_relacionadas(args, ctx):
    ids = args.get("control_ids") or [args.get("control_id")]
    g = graph.get_graph()
    lines, found, sin = [], {}, []
    for cid in [str(i) for i in ids if i]:
        if cid not in BY_ID:
            continue
        cl = [g.nodes[b]["label"] for _, b, d in g.out_edges(cid, data=True) if d["rel"] == "evidencia"]
        found[cid] = cl
        if cl:
            lines.append(f"• **{cid} {BY_ID[cid]['name']}** → " + "; ".join(cl) + ".")
        else:
            sin.append(cid)
    if not found:
        raise ToolError("No se indicó ningún control válido")
    if sin:
        lines.append(f"• Sin vínculo directo en el grafo ({len(sin)}): {', '.join(sin)}. Todos aportan al SoA (cláusula 6.1.3) y a la evidencia de 9.1; confírmalo con la norma.")
    return {"summary": "\n".join(lines), "data": {"clauses": found}}


async def consultar_asistente_rag(args, ctx):
    res = await chat.answer(str(args.get("question", "")).strip()[:1500] or "¿Qué es el SoA?", "graphrag", None, ctx["user"].get("name", ""))
    return {"summary": res["answer"], "data": {"engine": res["engine"], "sources": res["sources"]}}


async def simular_auditoria(args, ctx):
    cid = _cid(args)
    r = await audit.generate(cid)
    qs = "\n".join(f"  – {q}" for q in r["questions"][:3])
    return {"summary": f"• **{cid} {r['control']['name']}** — {r['finding']}\n  Preguntas del auditor:\n{qs}\n  Evidencias a preparar: {'; '.join(r['evidence'][:3])}.",
            "data": {"finding": r["finding"], "engine": r["engine"], "sources": _ctrl_source(cid)}}


async def verificar_soa(args, ctx):
    dom = _norm_domain(args.get("domain"))
    rs = _rows(dom)
    sin_just = [r["id"] for r in rs if not r["applicable"] and not r["justification"].strip()]
    sin_resp = [r["id"] for r in rs if r["applicable"] and r["target"] > 0 and not r["responsible"].strip()]
    sin_evid = [r["id"] for r in rs if r["applicable"] and r["maturity"] >= 3 and not r["evidence_count"]]
    lines = [f"• No aplicables **sin justificación**: {len(sin_just)}" + (f" ({', '.join(sin_just[:8])})" if sin_just else "") + " — incumple 6.1.3.",
             f"• Aplicables **sin responsable**: {len(sin_resp)}" + (f" ({', '.join(sin_resp[:8])})" if sin_resp else "") + " — ver 5.3.",
             f"• Madurez ≥3 **sin evidencia** registrada: {len(sin_evid)}" + (f" ({', '.join(sin_evid[:8])})" if sin_evid else "") + " — riesgo en auditoría (9.2)."]
    return {"summary": "\n".join(lines), "data": {"sin_justificacion": sin_just, "sin_responsable": sin_resp, "sin_evidencia": sin_evid,
                                                  "issues": len(sin_just) + len(sin_resp) + len(sin_evid)}}


async def guardar_version(args, ctx):
    label = (str(args.get("label") or "Versión del agente")[:80]).strip() or "Versión del agente"
    sid = soa.create_snapshot(label, ctx["user"]["email"])
    return {"summary": f"• Versión **#{sid}** guardada: «{label}» por {ctx['user']['email']}.", "data": {"snapshot_id": sid}}


TOOLS: dict[str, dict] = {
    "estado_soa": {"fn": estado_soa, "write": False, "desc": "Resume aplicabilidad, madurez y cumplimiento del SoA (opcional: por dominio)."},
    "analizar_brechas": {"fn": analizar_brechas, "write": False, "desc": "Lista y prioriza brechas (objetivo − madurez) ponderadas por impacto en el grafo."},
    "controles_privacidad": {"fn": controles_privacidad, "write": False, "desc": "Estado de los controles del Anexo A que protegen datos personales (puente hacia PIMS)."},
    "buscar_normativa": {"fn": buscar_normativa, "write": False, "desc": "Búsqueda semántica en controles, guías y documentos del usuario."},
    "consultar_grafo": {"fn": consultar_grafo, "write": False, "desc": "Amenazas, activos y cláusulas relacionados con un control."},
    "clausulas_relacionadas": {"fn": clausulas_relacionadas, "write": False, "desc": "Cláusulas de ISO/IEC 27001 a las que un control aporta evidencia."},
    "consultar_asistente_rag": {"fn": consultar_asistente_rag, "write": False, "desc": "Respuesta con citas usando RAG/GraphRAG (Gemini opcional)."},
    "simular_auditoria": {"fn": simular_auditoria, "write": False, "desc": "Preguntas de auditor, evidencias y hallazgo probable de un control."},
    "verificar_soa": {"fn": verificar_soa, "write": False, "desc": "Controles de calidad: justificaciones, responsables y evidencias faltantes."},
    "guardar_version": {"fn": guardar_version, "write": True, "desc": "Guarda una instantánea del SoA (requiere rol admin/analista)."},
}
