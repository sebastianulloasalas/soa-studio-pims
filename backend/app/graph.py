"""Grafo de conocimiento (NetworkX): controles, amenazas, riesgos, activos y cláusulas."""
import json

import networkx as nx

from . import catalog
from .db import db
from .kb import graph_seed as S
from .project import current_id
from .textutil import find_control_ids, tokenize

REL_LABEL = {"mitiga": "mitiga", "protege": "protege", "amenaza_a": "amenaza a", "origina": "origina",
             "depende_de": "depende de", "relacionado_con": "se relaciona con", "evidencia": "aporta evidencia a"}


_graphs: dict[int, nx.DiGraph] = {}
_idfs: dict[int, dict[str, float]] = {}


def invalidate(pid: int | None = None) -> None:
    if pid is None:
        _graphs.clear()
        _idfs.clear()
    else:
        _graphs.pop(pid, None)
        _idfs.pop(pid, None)


def _records(pid: int, kind: str) -> list[dict]:
    with db() as c:
        return [{"key": r["key"], **json.loads(r["data"])} for r in c.execute("SELECT key,data FROM records WHERE project_id=? AND kind=? ORDER BY ord,id", (pid, kind))]


def build_graph(pid: int) -> nx.DiGraph:
    """Grafo del proyecto: controles de su catálogo + (referencia 27001 o riesgos/tratamientos de sus plantillas)."""
    g = nx.DiGraph()
    ctrls = catalog.load(pid)
    ids = {c["id"] for c in ctrls}
    for c in ctrls:
        g.add_node(c["id"], label=c["name"], type="control", domain=c["domain"], domain_label=c["domain_label"], kw=c["keywords"])
    risks = _records(pid, "risk")
    for nid, name in S.CLAUSES:
        g.add_node(nid, label=name, type="clausula", kw=name)
    if not risks:  # sin riesgos propios: grafo de referencia de ISO/IEC 27001:2022
        for nid, name, kw in S.THREATS:
            g.add_node(nid, label=name, type="amenaza", kw=kw)
        for nid, name, kw in S.RISKS:
            g.add_node(nid, label=name, type="riesgo", kw=kw)
        for nid, name, kw in S.ASSETS:
            g.add_node(nid, label=name, type="activo", kw=kw)
        for th, cs in S.MITIGA.items():
            for c in cs:
                if c in ids:
                    g.add_edge(c, th, rel="mitiga")
        for a, cs in S.PROTEGE.items():
            for c in cs:
                if c in ids:
                    g.add_edge(c, a, rel="protege")
        for th, assets in S.AMENAZA_ACTIVO.items():
            for a in assets:
                g.add_edge(th, a, rel="amenaza_a")
        for th, rs in S.AMENAZA_RIESGO.items():
            for r in rs:
                g.add_edge(th, r, rel="origina")
    else:  # riesgos, amenazas y activos tomados de la base de datos de plantillas del proyecto
        th_ids: dict[str, str] = {}
        as_ids: dict[str, str] = {}
        linked: dict[str, set[str]] = {}
        for c in ctrls:
            for r in c["extra"].get("riesgos", []):
                linked.setdefault(r, set()).add(c["id"])
        for r in risks:
            rid = r["key"]
            amen, act = r.get("amenaza", ""), r.get("activo", "")
            tr = f" ({r['treatment_id']})" if r.get("treatment_id") else ""
            g.add_node(rid, label=f"{rid}{tr} {amen}"[:90], type="riesgo",
                       kw=" ".join(str(r.get(k, "")) for k in ("amenaza", "vulnerabilidad", "activo", "treatment", "categorias", "propietario")))
            if amen:
                if amen not in th_ids:
                    th_ids[amen] = f"TP-{len(th_ids) + 1:02d}"
                    g.add_node(th_ids[amen], label=amen, type="amenaza", kw=f"{amen} {r.get('vulnerabilidad', '')}")
                g.add_edge(th_ids[amen], rid, rel="origina")
            if act:
                if act not in as_ids:
                    as_ids[act] = f"AP-{len(as_ids) + 1:02d}"
                    g.add_node(as_ids[act], label=act, type="activo", kw=act)
                if amen:
                    g.add_edge(th_ids[amen], as_ids[act], rel="amenaza_a")
            for c in set(r.get("controls_701", []) + r.get("controls_27001", [])) | linked.get(rid, set()):
                if c in ids:
                    g.add_edge(c, rid, rel="mitiga")
                    if act:
                        g.add_edge(c, as_ids[act], rel="protege")
    for a, b in S.DEPENDE_DE:
        if a in ids and b in ids:
            g.add_edge(a, b, rel="depende_de")
    for a, b in S.RELACIONADO:
        if a in ids and b in ids:
            g.add_edge(a, b, rel="relacionado_con")
    for c, cl in S.EVIDENCIA_CLAUSULA:
        if c in ids:
            g.add_edge(c, cl, rel="evidencia")
    for r in _records(pid, "clause_link"):
        if r["key"] in ids:
            for cl in r.get("clauses", []):
                if cl in g:
                    g.add_edge(r["key"], cl, rel="evidencia")
    return g


def get_graph() -> nx.DiGraph:
    pid = current_id()
    if pid not in _graphs:
        _graphs[pid] = build_graph(pid)
    return _graphs[pid]


def node_dict(nid: str) -> dict:
    d = get_graph().nodes[nid]
    return {"id": nid, "label": d["label"], "type": d["type"], "domain": d.get("domain"), "domain_label": d.get("domain_label")}


def export(types: set[str] | None = None, domain: str | None = None, center: str | None = None, depth: int = 1) -> dict:
    g = get_graph()
    keep = set(g.nodes)
    if center and center in g:
        und = g.to_undirected(as_view=True)
        keep = set(nx.single_source_shortest_path_length(und, center, cutoff=max(1, min(depth, 3))))
    if types:
        keep = {n for n in keep if g.nodes[n]["type"] in types or n == center}
    if domain:
        keep = {n for n in keep if g.nodes[n]["type"] != "control" or g.nodes[n]["domain"] == domain or n == center}
    nodes = [node_dict(n) for n in keep]
    edges = [{"source": a, "target": b, "rel": d["rel"]} for a, b, d in g.edges(data=True) if a in keep and b in keep]
    return {"nodes": nodes, "edges": edges}


def neighbors(nid: str) -> list[dict]:
    g = get_graph()
    out = []
    for a, b, d in g.out_edges(nid, data=True):
        out.append({**node_dict(b), "rel": d["rel"], "direction": "out"})
    for a, b, d in g.in_edges(nid, data=True):
        out.append({**node_dict(a), "rel": d["rel"], "direction": "in"})
    return out


def _idf() -> dict[str, float]:
    import math
    from collections import Counter

    pid = current_id()
    if pid not in _idfs:
        g = get_graph()
        df = Counter(t for _, d in g.nodes(data=True) for t in set(tokenize(d["label"] + " " + d.get("kw", ""))))
        _idfs[pid] = {t: math.log(len(g) / n) for t, n in df.items()}
    return _idfs[pid]


def match_nodes(query: str, limit: int = 4) -> list[str]:
    """Entidades del grafo mencionadas en la consulta: ids explícitos o solapamiento ponderado por rareza (IDF)."""
    g = get_graph()
    idf = _idf()
    q = set(tokenize(query))
    ids = [i for i in find_control_ids(query) if i in g]
    scored = []
    for nid, d in g.nodes(data=True):
        if d["type"] == "control":
            continue
        s = sum(idf.get(t, 0) for t in q & set(tokenize(d["label"] + " " + d.get("kw", ""))))
        if s > 0:
            scored.append((s, nid))
    scored.sort(reverse=True)
    top = scored[0][0] if scored else 0
    keep = [n for s, n in scored if s >= 0.6 * top and s >= 1.2]
    return (ids + keep)[:limit]


def expand(seeds: list[str], max_nodes: int = 24) -> dict:
    """Expansión a 2 saltos priorizando vecinos directos. Devuelve nodos y aristas inducidas."""
    g = get_graph()
    und = g.to_undirected(as_view=True)
    seen: dict[str, int] = {}
    frontier = [s for s in seeds if s in g]
    for s in frontier:
        seen[s] = 0
    for hop in (1, 2):
        nxt = []
        for n in frontier:
            for m in sorted(und.neighbors(n), key=lambda x: -und.degree(x)):
                if m not in seen and len(seen) < max_nodes:
                    if hop == 2 and g.nodes[n]["type"] == "control" and g.nodes[m]["type"] == "control":
                        continue
                    seen[m] = hop
                    nxt.append(m)
        frontier = nxt
    nodes = list(seen)
    edges = [(a, b, d["rel"]) for a, b, d in g.subgraph(nodes).edges(data=True)]
    return {"nodes": nodes, "edges": edges, "hops": seen}


def impact(control_id: str) -> int:
    """Cuántas amenazas y activos cubre un control (proxy de su impacto)."""
    g = get_graph()
    return sum(1 for _, b, d in g.out_edges(control_id, data=True) if d["rel"] in ("mitiga", "protege"))


def describe_edge(a: str, b: str, rel: str) -> str:
    g = get_graph()
    la = f"{a} {g.nodes[a]['label']}" if g.nodes[a]["type"] == "control" else g.nodes[a]["label"]
    lb = f"{b} {g.nodes[b]['label']}" if g.nodes[b]["type"] == "control" else g.nodes[b]["label"]
    return f"{la} {REL_LABEL.get(rel, rel)} {lb}"


def controls_for(entities: list[str], limit: int = 4) -> list[str]:
    """Controles vinculados a amenazas, riesgos o activos mencionados (orden de importancia de la semilla)."""
    g = get_graph()
    out: list[str] = []

    def add(ids):
        for i in ids:
            if i not in out and g.nodes[i]["type"] == "control":
                out.append(i)

    for e in entities:
        t = g.nodes[e]["type"]
        if t in ("amenaza", "activo"):
            add([a for a, _, d in g.in_edges(e, data=True) if d["rel"] in ("mitiga", "protege")][:3])
        if t == "amenaza":
            for rk in [b for _, b, d in g.out_edges(e, data=True) if d["rel"] == "origina"][:3]:
                add([a for a, _, d in g.in_edges(rk, data=True) if d["rel"] == "mitiga"][:2])
        elif t == "riesgo":
            add([a for a, _, d in g.in_edges(e, data=True) if d["rel"] == "mitiga"][:4])
            for th in [a for a, _, d in g.in_edges(e, data=True) if d["rel"] == "origina"][:3]:
                add([a for a, _, d in g.in_edges(th, data=True) if d["rel"] == "mitiga"][:2])
    return out[:limit]
