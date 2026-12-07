"""Consultas estructuradas sobre la base de datos del proyecto.

Entiende referencias como «riesgo 24», «tratamiento 5», «PL-03» o «A.1.2.2», cruza las tablas (riesgo → controles → responsables → plan)
y redacta la respuesta diciendo en qué archivo, hoja y fila está cada dato.
"""
import json
import re

from .. import graph, project
from ..catalog import BY_ID
from ..db import db
from ..textutil import find_control_ids, strip_accents, tokenize
from . import soa

# ---------- reconocimiento de entidades y de lo que se pregunta ----------
NUM = r"(?:n[º°o.]*\s*)?"
RE_RISK = re.compile(r"\briesgos?\s*" + NUM + r"(\d{1,3}(?:\s*(?:,|y|e|and|-)\s*\d{1,3})*)\b|\bR[-\s]?(\d{1,3})\b", re.I)
RE_TRT = re.compile(r"\btratamientos?\s*" + NUM + r"(\d{1,2})\b|\bT[-\s]?(\d{1,2})\b", re.I)
RE_PLAN = re.compile(r"\bPL[-\s]?(\d{1,2})\b|\bactividad(?:es)?\s*(?:del plan\s*)?" + NUM + r"(\d{1,2})\b", re.I)
RE_REQ = re.compile(r"\brequisitos?\s*" + NUM + r"(\d{1,2})\b", re.I)

ATTRS = {
    "responsable": r"respons[ai]b|encargad|due[nñ]o|propietari|a cargo|\bquien(?:es)?\b|\bowner\b|lidera",
    "controls": r"\bcontrol(es)?\b|mitig|medidas?|se aplica|aplican|\btrata(r|n|se)?\b|reduc|contrarrest",
    "plan": r"\bplan\b|actividad|plazo|cronograma|cuando|fecha|calendario",
    "legal": r"base legal|licitud|fundamento|\bley\b|legal|normativ|articulo",
    "risk": r"\briesgos?\b",
    "threat": r"amenaza|vulnerabilidad",
    "asset": r"\bactivo",
    "level": r"\bnivel\b|residual|probabilidad|impacto|consecuencia|severidad",
    "evidence": r"evidencia|registro|prueba|soporte",
    "status": r"\bestado\b|avance|madurez|implementad|cumpl",
    "why": r"por que|motivo|razon|justific|aplicable|excluid",
    "doc": r"documento|expediente|procedimiento|politica",
    "retention": r"conserva|retenci|plazo de",
    "data": r"\bdatos\b|categorias|titulares",
    "purpose": r"finalidad",
}


def _norm(t: str) -> str:
    return strip_accents(t.lower())


def _nums(m: re.Match) -> list[int]:
    out: list[int] = []
    for g in m.groups():
        if g:
            out += [int(x) for x in re.findall(r"\d+", g)]
    return out


def attrs_of(q: str) -> list[str]:
    n = _norm(q)
    return [a for a, rx in ATTRS.items() if re.search(rx, n)]


def expand_refs(q: str) -> str:
    """«riesgo 24» → «R24», «tratamiento 5» → «T05», «actividad 3» → «PL-03»: ayuda a la búsqueda de texto."""
    extra = [f"R{n:02d}" for m in RE_RISK.finditer(q) for n in _nums(m)] + [f"T{n:02d}" for m in RE_TRT.finditer(q) for n in _nums(m)] \
        + [f"PL-{n:02d}" for m in RE_PLAN.finditer(q) for n in _nums(m)]
    return (q + " " + " ".join(dict.fromkeys(extra))).strip() if extra else q


# ---------- acceso a los datos ----------
class Kb:
    def __init__(self, pid: int):
        self.pid = pid
        with db() as c:
            self.recs: dict[str, dict[str, dict]] = {}
            for r in c.execute("SELECT kind,key,data,source FROM records WHERE project_id=? ORDER BY ord,id", (pid,)):
                self.recs.setdefault(r["kind"], {})[r["key"]] = {**json.loads(r["data"]), "_code": r["source"]}
            self.files = {r["code"]: r["filename"] for r in c.execute("SELECT code,filename FROM project_templates WHERE project_id=?", (pid,))}
            self.ev: dict[str, list[dict]] = {}
            for r in c.execute("SELECT control_id,title,url,note FROM evidence WHERE project_id=? ORDER BY id", (pid,)):
                self.ev.setdefault(r["control_id"], []).append(dict(r))
        self.soa = {r["id"]: r for r in soa.rows()}
        self.brief = False

    def get(self, kind: str, key: str) -> dict | None:
        return self.recs.get(kind, {}).get(key)

    def find_num(self, kind: str, n: int) -> str | None:
        for k in self.recs.get(kind, {}):
            digits = re.sub(r"\D", "", k)
            if digits and int(digits) == n and (kind != "plan" or k.upper().startswith("PL")):
                return k
        return None

    def file_of(self, rec: dict) -> str:
        return self.files.get(rec.get("_code", ""), rec.get("_code") or "Plantilla del proyecto")


def _name_matches(q: str, kb: Kb) -> list[tuple[str, str]]:
    """Entidades nombradas con palabras (p. ej. «gestión académica de estudiantes») cuando no hay número."""
    qt = set(tokenize(q))
    out: list[tuple[float, str, str]] = []
    for kind, field in (("treatment", "name"), ("plan", "name"), ("requirement", "name")):
        for k, r in kb.recs.get(kind, {}).items():
            nt = set(tokenize(r.get(field, "")))
            hit = len(qt & nt)
            if nt and hit >= 2 and hit / len(nt) >= 0.6:
                out.append((hit / len(nt) + hit / 10, kind, k))
    for cid, ctl in BY_ID.items():
        nt = set(tokenize(ctl["name"]))
        hit = len(qt & nt)
        if nt and hit >= 2 and hit / len(nt) >= 0.8:
            out.append((hit / len(nt) + hit / 10, "control", cid))
    out.sort(reverse=True)
    return [(k, v) for _, k, v in out[:2]]


def resolve(q: str, kb: Kb, history: list[dict] | None) -> tuple[list[tuple[str, str]], list[str], list[str]]:
    """(entidades, atributos, avisos de referencias inexistentes)."""
    ents: list[tuple[str, str]] = []
    missing: list[str] = []
    for kind, rx, label in (("risk", RE_RISK, "riesgo R"), ("treatment", RE_TRT, "tratamiento T"), ("plan", RE_PLAN, "actividad PL-"), ("requirement", RE_REQ, "requisito ")):
        for m in rx.finditer(q):
            for n in _nums(m):
                k = kb.find_num(kind, n)
                if k:
                    ents.append((kind, k))
                elif kb.recs.get(kind):
                    missing.append(f"{label}{n:02d}" if kind != "requirement" else f"{label}{n}")
    for cid in find_control_ids(q):
        if cid in BY_ID:
            ents.append(("control", cid))
    attrs = attrs_of(q)
    if not ents and not missing and attrs:  # por nombre solo cuando se pide un dato concreto (responsable, plazo, base legal…)
        ents = _name_matches(q, kb)
    ents = list(dict.fromkeys(ents))
    if not ents and not missing and history and (attrs or len(tokenize(q)) <= 5):
        prev = next((h.get("entities") for h in reversed(history) if h["role"] == "model" and h.get("entities")), None)
        if prev and attrs:
            ents = [(k, v) for k, v in prev][:2]
    return ents, attrs, list(dict.fromkeys(missing))


# ---------- fuentes con procedencia exacta ----------
class Cites:
    def __init__(self):
        self.items: list[dict] = []
        self._seen: dict[tuple, int] = {}

    def add(self, title: str, file: str, where: str, excerpt: str, control_id: str | None = None) -> str:
        key = (file, where)
        ex = re.sub(r"\s+", " ", excerpt).strip()
        if key not in self._seen:
            n = len(self.items) + 1
            section = where.replace("hoja «", "").replace("»", "").replace(", ", " · ")
            self.items.append({"label": f"S{n}", "kind": "doc", "title": title, "ref": f"{file} › {where}", "control_id": control_id, "summary": ex, "snippet": ex[:320],
                               "score": 1.0, "doc": file, "location": f"{file} › {where}", "section": section, "page": None, "frag": None, "nfrag": None,
                               "doc_id": None, "ord": None, "excerpt": ex[:600], "terms": [], "text": ex[:1400]})
            self._seen[key] = n
        else:  # misma fila del mismo archivo: se acumula lo citado en un solo extracto
            it = self.items[self._seen[key] - 1]
            if ex not in it["excerpt"]:
                it["excerpt"] = (it["excerpt"] + " · " + ex)[:700]
                it["summary"], it["snippet"], it["text"] = it["excerpt"], it["excerpt"][:320], it["excerpt"]
        return f"[S{self._seen[key]}]"


def _where(s: dict | None, fallback: str) -> str:
    if not s:
        return fallback
    return (f"hoja «{s['sheet']}», " if s.get("sheet") and not s["sheet"].startswith("Tabla") else f"{s['sheet'].lower()}, " if s.get("sheet") else "") + f"fila {s['row']}"


def _rec_cite(cites: Cites, kb: Kb, rec: dict, tag: str, title: str, label: str, value) -> str:
    s = rec.get("_srcs", {}).get(tag)
    file = (s or {}).get("file") or kb.file_of(rec)
    v = ", ".join(value) if isinstance(value, list) else str(value)
    return cites.add(title, file, _where(s, "registro de la plantilla"), f"{label}: {v}")


def _risk_owner(question: str, kb: Kb) -> dict | None:
    query = _norm(question)
    numbers = {n for match in RE_RISK.finditer(query) for n in _nums(match)}
    if len(numbers) != 1 or "responsable" not in attrs_of(query) or re.search(
        r"\b(controles?|mitiga\w*|evidencias?|aprueb\w*|residual|plazos?)\b", query
    ):
        return None
    number = numbers.pop()
    key = kb.find_num("risk", number) or f"R{number:02d}"
    risk = kb.get("risk", key) or {}
    plans = [(code, plan) for code, plan in kb.recs.get("plan", {}).items()
             if plan.get("responsable") and
             (key in plan.get("riesgos_ids", []) or risk.get("plan_actividad") == code)]
    asks_owner = bool(re.search(r"\bpropietari\w*\b", query))
    asks_execution = bool(re.search(r"\b(trata\w*|plan|ejecu\w*|implement\w*)\b", query))
    cites = Cites()
    owner_lines = []
    if owner := risk.get("propietario"):
        cite = _rec_cite(cites, kb, risk, "eval", f"Riesgo {key}", "Propietario del riesgo", owner)
        owner_lines.append(f"El propietario del riesgo **{key}** es **{owner}**. {cite}")
    elif asks_owner:
        owner_lines.append(f"No encontré un propietario registrado para **{key}**.")
    plan_lines = []
    if asks_execution or not asks_owner:
        for code, plan in plans:
            owner = plan["responsable"]
            cite = _rec_cite(cites, kb, plan, "tbl", f"Plan {code}", "Responsable", f"{owner} · {key}")
            plan_lines.append(f"**{owner}** ejecuta la actividad **{code}** del plan de tratamiento para **{key}**. {cite}")
    if asks_execution and not plan_lines:
        plan_lines.append(f"No encontré quién ejecuta el tratamiento de **{key}** en el plan del proyecto.")
    lines = plan_lines + owner_lines if asks_execution else owner_lines + plan_lines
    if not lines:
        lines.append(f"No encontré un responsable registrado para el riesgo **{key}** en las plantillas estructuradas de este proyecto.")
    entities = [["risk", key]] if risk else []
    return {"answer": "\n\n".join(lines), "sources": cites.items, "entities": entities, "controls": [],
            "followups": followups_for(entities), "verbatim": True, "focused": True}


def _ctl_label(cid: str) -> str:
    return f"**{cid}** {BY_ID[cid]['name']}" if cid in BY_ID else f"**{cid}**"


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " y " + items[-1]


def _val(v) -> str:
    v = str(v).strip().rstrip(".")
    return v


# ---------- redacción por tipo de entidad ----------
def _soa_cite(cites: Cites, kb: Kb, cid: str, label: str, value: str) -> str:
    x = (BY_ID[cid]["extra"] if cid in BY_ID else {}).get("_src")
    file = (x or {}).get("file") or kb.files.get("PIMS-SOA-001") or "SoA del proyecto"
    return cites.add(f"SoA · {cid}", file, _where(x, f"control {cid}"), f"{cid} · {label}: {value}", cid)


def case_followup_intent(question, history):
    query = _norm(question)
    attrs = set(attrs_of(question))
    evidence = bool({"evidence", "status"} & attrs or re.search(r"\bverific\w*\b", query))
    if find_control_ids(question) or any(rx.search(question) for rx in (RE_RISK, RE_TRT, RE_PLAN)):
        return None
    if not re.search(r"\b(mismo caso|ese caso|este caso|esa actividad|esa medida|ese control|del ejemplo|^y )", query):
        return None
    previous = next((turn for turn in reversed(history or []) if turn["role"] == "model"), {})
    case = previous.get("case") or {}
    if case and (evidence or "plan" in attrs):
        return case, "evidence" if evidence else "schedule"
    if evidence and re.search(r"\b(mismo caso|ese caso|este caso|del ejemplo)\b", query):
        return {}, "evidence"
    return None


def _case_followup(question, history, kb):
    intent = case_followup_intent(question, history)
    if not intent:
        return None
    case, goal = intent
    if not case:
        return {"answer": "Aún no tengo un caso identificado en el turno anterior. Indica el riesgo o pide primero "
                          "que siga un caso desde el inventario hasta el SoA.",
                "sources": [], "entities": [], "controls": [], "followups": [],
                "verbatim": True, "focused": True}
    risk_id, plan_id, cid = (case.get(key) for key in ("risk", "plan", "control"))
    risk, plan = kb.get("risk", risk_id), kb.get("plan", plan_id)
    if not risk or not plan or risk.get("plan_actividad") != plan_id:
        return None
    cites = Cites()
    status = plan.get("estado") or "sin estado registrado"
    if goal == "schedule":
        dates = plan.get("plazos") or "sin plazo registrado"
        ref = _rec_cite(cites, kb, plan, "tbl", plan_id, "Plazo y estado", f"{dates} · {status}")
        return {"answer": f"El plazo de **{plan_id}** para **{risk_id}** es **{dates}**. Su estado es **{status}**. {ref}",
                "sources": cites.items, "entities": [["risk", risk_id]], "controls": [], "followups": [],
                "case": case, "contextual": True, "verbatim": True, "focused": True}
    measure = plan.get("name") or "sin descripción registrada"
    expected = plan.get("metodo")
    plan_ref = _rec_cite(cites, kb, plan, "tbl", plan_id, "Medida y estado",
                         f"{measure} · {status}" + (f" · Método de evaluación: {expected}" if expected else ""))
    lines = [f"Para **{risk_id}**, la actividad **{plan_id}** figura como **{status}**. "
             f"El plan describe esta medida: {_val(measure)}. {plan_ref}"]
    if cid and (control := kb.soa.get(cid)):
        recorded_status = control["extra"].get("estado")
        if recorded_status:
            ref = _soa_cite(cites, kb, cid, "Estado de implementación importado", recorded_status)
            lines.append(f"El SoA registra **{cid} ({control['name']})** como **{recorded_status}**. {ref}")
        imported = control["extra"].get("evidencia")
        evidence = kb.ev.get(cid, [])
        if imported:
            ref = _soa_cite(cites, kb, cid, "Evidencia / fuente consignada", imported)
            lines.append(f"**Fuente consignada en el SoA.** {_val(imported)}. {ref}")
        if evidence:
            for record in evidence:
                detail = " · ".join(record[key] for key in ("title", "note", "url") if record.get(key))
                ref = cites.add(record["title"], "Registro de evidencias del proyecto", f"control {cid}",
                                detail, cid)
                lines.append(f"- **Evidencia registrada para {cid}.** {detail} {ref}")
            lines.append(f"El registro vincula esas referencias al control **{cid}**. Con el registro solo no puedo confirmar la ejecución de **{plan_id}**.")
        else:
            lines.append(f"**Pendiente de verificar.** No encontré un registro de evidencia asociado a **{cid}** que confirme la ejecución de **{plan_id}**.")
    else:
        lines.append(f"**Pendiente de verificar.** El plan indica la medida prevista. Falta identificar un control y su evidencia para confirmar la ejecución de **{plan_id}**.")
    if expected:
        lines.append(f"El método de evaluación previsto es: {_val(expected)}. {plan_ref}")
    return {"answer": "\n\n".join(lines), "sources": cites.items, "entities": [["risk", risk_id]],
            "controls": [], "followups": [], "case": case, "contextual": True, "verbatim": True, "focused": True}


def _controls_by_owner(cites, kb, cids: list[str]) -> list[str]:
    groups: dict[str, list[str]] = {}
    for cid in cids:
        r = kb.soa.get(cid)
        if r and r["responsible"].strip():
            groups.setdefault(r["responsible"].strip(), []).append(cid)
    out = []
    for owner, ids in groups.items():
        cite = _soa_cite(cites, kb, ids[0], "responsible", owner)
        out.append(f"{_join(ids)} → **{owner}** {cite}")
    sin = [c for c in cids if c in kb.soa and not kb.soa[c]["responsible"].strip()]
    if sin:
        out.append(f"{_join(sin)} → todavía sin responsable asignado en el SoA")
    return out


def _risk(kb: Kb, key: str, attrs: list[str], cites: Cites) -> tuple[list[str], list[str], list[str]]:
    r = kb.get("risk", key)
    want = set(attrs) or {"controls", "responsable", "level"}
    loc = lambda tag, t, lbl, v: _rec_cite(cites, kb, r, tag, f"Riesgo {key} · {t}", lbl, v)  # noqa: E731
    linked = [cid for cid, ctl in BY_ID.items() if key in ctl["extra"].get("riesgos", [])]
    c701, c27 = r.get("controls_701", []), r.get("controls_27001", [])
    allc = list(dict.fromkeys(c701 + c27 + linked))
    head = (f"{'Sobre' if kb.brief else 'Te cuento sobre'} el **riesgo {key}**: «{r.get('amenaza', '')}», por la vulnerabilidad «{_val(r.get('vulnerabilidad', ''))}»"
            f"{(' en «' + r['activo'] + '»') if r.get('activo') else ''}"
            f"{(', dentro del tratamiento ' + r['treatment_id'] + ' ' + r['treatment']) if r.get('treatment_id') else ''} " + loc("eval", "descripción", "Amenaza / vulnerabilidad", f"{r.get('amenaza', '')} / {r.get('vulnerabilidad', '')}") + ".")
    parts, why = ([f"Sobre el **riesgo {key}** («{r.get('amenaza', '')}»):"] if kb.brief else [head]), []
    if want & {"controls", "risk", "why"} or not attrs:
        if allc:
            a = [_ctl_label(c) for c in c701]
            b = [_ctl_label(c) for c in c27]
            s = (f"**Controles que lo mitigan.** Según **{(r.get('_srcs', {}).get('treat') or {}).get('file') or kb.file_of(r)}** ({_where(r.get('_srcs', {}).get('treat'), 'registro')}), "
                 f"se tratan con {len(c701 + c27)} controles " + loc("treat", "controles", "Controles de tratamiento", ", ".join(c701 + c27)) + ":")
            s += (f"\n• Anexo A de ISO/IEC 27701: {'; '.join(a)}" if a else "") + (f"\n• ISO/IEC 27001:2022: {'; '.join(b)}" if b else "")
            extra = [c for c in linked if c not in c701 + c27]
            if extra:
                s += f" El SoA además vincula con este riesgo a {_join([_ctl_label(c) for c in extra])}."
            parts.append(s)
        else:
            parts.append("**Controles.** En la plantilla este riesgo todavía no tiene controles asignados.")
    if want & {"responsable"} or not attrs:
        who = r.get("propietario", "")
        s = f"**Responsable.** El responsable del riesgo es **{who or 'sin asignar'}**, que figura como propietario del riesgo " + loc("eval", "propietario", "Propietario del riesgo", who or "—")
        if r.get("propietario_activo") and r["propietario_activo"] != who:
            s += f"; el activo «{r.get('activo', '')}» pertenece a {r['propietario_activo']}"
        s += "."
        if r.get("aprobacion"):
            s += f" La aprobación del propietario está **{r['aprobacion'].lower()}** " + loc("treat", "aprobación", "Aprobación del propietario", r["aprobacion"]) + "."
        parts.append(s)
        owners = _controls_by_owner(cites, kb, allc[:12])
        if owners:
            parts.append("**Quién lidera cada control (SoA):**\n" + "\n".join(f"• {o}" for o in owners))
        pl = kb.get("plan", r.get("plan_actividad", ""))
        if pl:
            ps = pl.get("_srcs", {}).get("tbl")
            c = cites.add(f"Plan {r['plan_actividad']}", (ps or {}).get("file") or kb.file_of(pl), _where(ps, "plan"), f"Responsable: {pl.get('responsable', '—')}; plazos: {pl.get('plazos', '—')}")
            parts.append(f"**Plan de tratamiento.** La actividad **{r['plan_actividad']}** ({pl.get('name', '')}) la ejecuta **{pl.get('responsable', 'sin responsable')}**, con plazos {pl.get('plazos', 'por definir')} y estado «{pl.get('estado', '—')}» {c}.")
    if want & {"plan"} and not (want & {"responsable"}):
        pl = kb.get("plan", r.get("plan_actividad", ""))
        if pl:
            ps = pl.get("_srcs", {}).get("tbl")
            c = cites.add(f"Plan {r['plan_actividad']}", (ps or {}).get("file") or kb.file_of(pl), _where(ps, "plan"), f"{pl.get('name', '')}. Plazos: {pl.get('plazos', '—')}")
            parts.append(f"**Plan.** Se atiende con la actividad **{r['plan_actividad']}** ({pl.get('name', '')}), responsable {pl.get('responsable', '—')}, plazos {pl.get('plazos', '—')}, estado «{pl.get('estado', '—')}» {c}.")
    if want & {"level", "controls", "why", "responsable"} or not attrs:
        if r.get("nivel"):
            s = f"El riesgo está en nivel **{r['nivel']}** (consecuencia {r.get('consecuencia')}, probabilidad {r.get('p')}) " + loc("eval", "nivel", "Nivel de riesgo", r["nivel"])
            if r.get("nivel_residual"):
                s += f" y, con los controles, bajaría a **{r['nivel_residual']}** " + loc("treat", "residual", "Riesgo residual", r["nivel_residual"])
            why.append(s + ".")
    if r.get("opcion") and want & {"controls", "why", "responsable"}:
        why.append(f"La opción de tratamiento elegida es «{r['opcion']}» " + loc("treat", "opción", "Opción de tratamiento", r["opcion"]) + ".")
    if r.get("medios") and want & {"controls", "why", "responsable"}:
        why.append(f"Los medios previstos son: «{_val(r['medios'])}» " + loc("treat", "medios", "Medios de implementación", r["medios"]) + ".")
    if r.get("controles_existentes") and want & {"why", "controls"}:
        why.append(f"Hoy ya existe: {_val(r['controles_existentes'])} " + loc("eval", "controles existentes", "Controles existentes", r["controles_existentes"]) + ".")
    for cid in linked[:2]:
        j = (kb.soa.get(cid) or {}).get("justification", "").strip()
        if j and want & {"why", "controls", "responsable"}:
            why.append(f"El SoA justifica {cid} así: «{_val(j)}» " + _soa_cite(cites, kb, cid, "justification", j) + ".")
    return parts, why, allc


def _control(kb: Kb, cid: str, attrs: list[str], cites: Cites) -> tuple[list[str], list[str], list[str]]:
    c, r = BY_ID[cid], kb.soa.get(cid)
    x = c["extra"]
    want = set(attrs) or {"status", "responsable", "risk"}
    parts, why = [f"Sobre el control {_ctl_label(cid)}" + (f": {_val(x['objetivo'])}" if x.get("objetivo") else (f": {_val(c['summary'])}" if c["summary"] else "")) + "."], []
    if r and want & {"status", "responsable", "why"} or not attrs:
        if r:
            if not r["applicable"]:
                parts.append("En el SoA figura como **no aplicable** " + _soa_cite(cites, kb, cid, "applicable", "No") + ".")
            else:
                s = f"En el SoA está **aplicable**, con madurez {r['maturity']}/5 y objetivo {r['target']} " + _soa_cite(cites, kb, cid, "maturity/target", f"{r['maturity']}/{r['target']}")
                if x.get("estado"):
                    s += f"; la plantilla lo marca como «{x['estado']}»"
                parts.append(s + ".")
    if want & {"responsable", "status"} or not attrs:
        if r:
            who = r["responsible"].strip()
            parts.append(f"**Responsable.** " + (f"El responsable es **{who}**, según el SoA " + _soa_cite(cites, kb, cid, "responsible", who) + "." if who else "Todavía no tiene responsable asignado en el SoA."))
    if r and r["justification"].strip() and want & {"why", "responsable", "status"}:
        why.append(f"La justificación del SoA dice: «{_val(r['justification'])}» " + _soa_cite(cites, kb, cid, "justification", r["justification"]) + ".")
    risks = x.get("riesgos", [])
    if risks and want & {"risk", "controls", "why"} or (risks and not attrs):
        items = []
        for k in risks:
            rr = kb.get("risk", k)
            items.append(f"**{k}**" + (f" ({rr.get('amenaza', '')}; nivel {rr.get('nivel', '—')}; propietario {rr.get('propietario', '—')})" if rr else ""))
        parts.append("**Riesgos que ayuda a tratar:** " + _join(items) + " " + _soa_cite(cites, kb, cid, "Riesgos vinculados", ", ".join(risks)) + ".")
    if x.get("plan") and want & {"plan", "risk", "responsable"}:
        its = []
        for k in x["plan"]:
            pl = kb.get("plan", k)
            its.append(f"**{k}**" + (f" ({pl.get('name', '')}; responsable {pl.get('responsable', '—')}; plazos {pl.get('plazos', '—')})" if pl else ""))
        parts.append("**Actividades del plan:** " + _join(its) + " " + _soa_cite(cites, kb, cid, "Actividades del plan", ", ".join(x["plan"])) + ".")
    if want & {"evidence", "status"}:
        ev = x.get("evidencia")
        if ev:
            parts.append(f"**Evidencia.** {_val(ev)} " + _soa_cite(cites, kb, cid, "Evidencia / fuente", ev) + ".")
        for e in kb.ev.get(cid, [])[:3]:
            parts.append(f"• Evidencia registrada: «{e['title']}»" + (f" ({e['url']})" if e["url"] else "") + ".")
        if not ev and not kb.ev.get(cid):
            parts.append("**Evidencia.** Aún no hay evidencia registrada para este control.")
    if want & {"doc"} and (x.get("documento") or x.get("expediente") or x.get("articulos")):
        bits = [b for b in (f"documento del sistema **{x['documento']}**" if x.get("documento") else "", f"expediente {x['expediente']}" if x.get("expediente") else "", f"base normativa {x['articulos']}" if x.get("articulos") else "") if b]
        parts.append("**Documentación.** Se desarrolla en " + _join(bits) + " " + _soa_cite(cites, kb, cid, "Documento / expediente", ", ".join(bits)) + ".")
    return parts, why, [cid]


TRT_FIELDS = [("legal", "base_legal", "Base legal"), ("data", "datos", "Categorías de datos"), ("purpose", "finalidades", "Finalidades"), ("retention", "conservacion", "Plazo de conservación"),
              ("responsable", "unidad", "Unidad responsable")]


def _treatment(kb: Kb, key: str, attrs: list[str], cites: Cites) -> tuple[list[str], list[str], list[str]]:
    t = kb.get("treatment", key)
    want = set(attrs) or {"responsable", "purpose", "legal", "risk"}
    s = t.get("_srcs", {}).get("rop") or t.get("_srcs", {}).get("min")
    cite = lambda lbl, v: cites.add(f"Tratamiento {key}", (s or {}).get("file") or kb.file_of(t), _where(s, "registro"), f"{lbl}: {v}")  # noqa: E731
    parts = [f"Sobre el tratamiento **{key} {t.get('name', '')}** (banco de datos: {t.get('bancos', '—')}) {cite('Tratamiento', t.get('name', ''))}."]
    if "responsable" in want and t.get("unidad"):
        parts.append(f"**Responsable.** Lo gestiona **{t['unidad']}**, que actúa como {t.get('rol', 'responsable')} del tratamiento {cite('Unidad responsable', t['unidad'])}.")
    if "purpose" in want and t.get("finalidades"):
        parts.append(f"**Finalidades.** {_val(t['finalidades'])} {cite('Finalidades', t['finalidades'])}.")
    if "legal" in want and t.get("base_legal"):
        parts.append(f"**Base legal.** {_val(t['base_legal'])} {cite('Base legal', t['base_legal'])}.")
    if "data" in want and t.get("datos"):
        parts.append(f"**Datos tratados.** {_val(t['datos'])}; titulares: {t.get('titulares', '—')}; sensibles: {t.get('sensibles', '—')}; menores: {t.get('menores', '—')} {cite('Categorías de datos', t['datos'])}.")
    if "retention" in want and t.get("conservacion"):
        parts.append(f"**Conservación.** {_val(t['conservacion'])} {cite('Plazo de conservación', t['conservacion'])}.")
    if want & {"controls"} and t.get("controles_ids"):
        parts.append(f"**Controles clave.** {_join([_ctl_label(c) for c in t['controles_ids']])} {cite('Controles de seguridad clave', t.get('controles', ''))}.")
    if want & {"risk", "level", "threat"}:
        rs = [(k, r) for k, r in kb.recs.get("risk", {}).items() if r.get("treatment_id") == key]
        if rs:
            lines = [f"• **{k}** {r.get('amenaza', '')} — nivel {r.get('nivel', '—')}, propietario {r.get('propietario', '—')} " + _rec_cite(cites, kb, r, "eval", f"Riesgo {k}", "Amenaza / nivel", f"{r.get('amenaza', '')} — {r.get('nivel', '')}") for k, r in rs]
            parts.append(f"**Riesgos de este tratamiento ({len(rs)}):**\n" + "\n".join(lines))
    if want & {"doc", "status"} and t.get("eipd"):
        parts.append(f"**Evaluación de impacto:** {_val(t['eipd'])} {cite('Evaluación de impacto', t['eipd'])}.")
    if "responsable" in want and t.get("sistemas"):
        parts.append(f"Los sistemas involucrados son {_val(t['sistemas'])}.")
    return parts, [], t.get("controles_ids", [])


def _plan(kb: Kb, key: str, attrs: list[str], cites: Cites) -> tuple[list[str], list[str], list[str]]:
    p = kb.get("plan", key)
    s = p.get("_srcs", {}).get("tbl")
    cite = lambda lbl, v: cites.add(f"Plan {key}", (s or {}).get("file") or kb.file_of(p), _where(s, "plan"), f"{lbl}: {v}")  # noqa: E731
    parts = [f"La actividad del plan **{key}** consiste en: {_val(p.get('name', ''))} {cite('Actividad', p.get('name', ''))}.",
             f"Su responsable es **{p.get('responsable', 'sin asignar')}**, con plazos {p.get('plazos', 'por definir')} y estado «{p.get('estado', '—')}» "
             + cite("Responsable / plazos", f"{p.get('responsable', '—')} / {p.get('plazos', '—')}") + "."]
    if p.get("riesgos_controles"):
        parts.append(f"Atiende los riesgos {_join(p.get('riesgos_ids', []) or ['—'])} y los controles {_join(p.get('controles_ids', []) or ['—'])} {cite('Riesgos y controles', p['riesgos_controles'])}.")
    if p.get("metodo"):
        parts.append(f"Se evalúa con: {_val(p['metodo'])}.")
    return parts, [], p.get("controles_ids", [])


def _requirement(kb: Kb, key: str, attrs: list[str], cites: Cites) -> tuple[list[str], list[str], list[str]]:
    q = kb.get("requirement", key)
    s = q.get("_srcs", {}).get("tbl")
    cite = lambda lbl, v: cites.add(f"Requisito {key}", (s or {}).get("file") or kb.file_of(q), _where(s, "requisitos"), f"{lbl}: {v}")  # noqa: E731
    parts = [f"El **requisito {key}** dice: {_val(q.get('name', ''))} {cite('Requisito', q.get('name', ''))}.",
             f"Lo impone {_val(q.get('documento', '—'))}; el responsable de cumplirlo es **{q.get('responsable', 'sin asignar')}**, con plazos {q.get('plazos', 'por definir')} {cite('Responsable', q.get('responsable', ''))}."]
    if q.get("controles"):
        parts.append(f"Se cumple con: {_val(q['controles'])}.")
    return parts, [], q.get("controles_ids", [])


HANDLERS = {"risk": _risk, "control": _control, "treatment": _treatment, "plan": _plan, "requirement": _requirement}
STRUCT_FIRST = {"risk", "treatment", "plan", "requirement"}


def followups_for(ents: list[tuple[str, str]]) -> list[str]:
    if not ents:
        return []
    k, v = ents[0]
    return {"risk": [f"¿Qué actividades del plan atienden el riesgo {v}?", f"¿Qué tratamiento de datos afecta al riesgo {v}?", f"¿Quién aprueba el riesgo residual de {v}?"],
            "control": [f"¿Qué evidencia necesito para {v}?", f"¿Qué riesgos ayuda a tratar {v}?", f"¿Qué dice el SoA para justificar {v}?"],
            "treatment": [f"¿Qué riesgos tiene el tratamiento {v}?", f"¿Cuál es la base legal del tratamiento {v}?", f"¿Cuánto tiempo se conservan los datos de {v}?"],
            "plan": [f"¿Qué riesgos cubre la actividad {v}?", f"¿Quién es el responsable de {v}?"],
            "requirement": [f"¿Qué controles cumplen el requisito {v}?"]}.get(k, [])[:3]


def draft(question: str, history: list[dict] | None, user_name: str, pid: int | None = None) -> dict | None:
    """Respuesta estructurada (borrador + fuentes) o None si la pregunta no apunta a datos concretos del proyecto."""
    pid = pid if pid is not None else project.current_id()
    kb = Kb(pid)
    if followup := _case_followup(question, history, kb):
        return followup
    if owner := _risk_owner(question, kb):
        return owner
    if not any(kb.recs.get(k) for k in HANDLERS):
        return None
    ents, attrs, missing = resolve(question, kb, history)
    kb.brief = bool(history) and not any(f"{k}" in question.upper() for _, k in ents)  # seguimiento sobre la misma entidad: sin repetir la presentación
    if missing and not ents:
        known = {k: sorted(kb.recs.get(k, {}))[:1] + sorted(kb.recs.get(k, {}))[-1:] for k in ("risk", "treatment") if kb.recs.get(k)}
        rng = "; ".join(f"{('riesgos', 'tratamientos')[k == 'treatment']} {v[0]}–{v[-1]}" for k, v in known.items())
        return {"answer": f"No encontré **{', '.join(missing)}** en este proyecto. Lo que sí tengo cargado: {rng}. ¿Quieres que lo busque por tema o por el nombre del riesgo?",
                "sources": [], "entities": [], "controls": [], "followups": [], "unresolved": True}
    ents = [e for e in ents if e[0] in STRUCT_FIRST or (e[0] == "control" and set(attrs) & {"responsable", "risk", "plan", "evidence", "status", "why", "doc"})]
    if not ents:
        return None
    cites = Cites()
    if all(kind == "risk" for kind, _ in ents) and re.search(
        r"\b(de que trat\w*|en que consist\w*|que son)\b", _norm(question)
    ) and set(attrs) <= {"risk", "controls"} and not re.search(r"\bcontrol(?:es)?\b", _norm(question)):
        lines = []
        for _, key in ents:
            risk = kb.get("risk", key)
            if not risk.get("amenaza"):
                lines.append(f"- **{key}**. No encontré una descripción en el cuadro de evaluación.")
                continue
            level = risk.get("nivel")
            cause = risk.get("vulnerabilidad")
            description = risk["amenaza"] + (f". Vulnerabilidad asociada: {_val(cause)}" if cause else "")
            if level:
                description += f". Nivel inicial: {level}"
            cite = _rec_cite(cites, kb, risk, "eval", f"Riesgo {key}", "Evaluación", description)
            lines.append(f"- **{key}**. {_val(description)}. {cite}")
        if missing:
            lines.append(f"No encontré **{', '.join(missing)}** en el proyecto.")
        return {"answer": "\n".join(lines), "sources": cites.items, "entities": [list(e) for e in ents],
                "controls": [], "followups": followups_for(ents), "verbatim": True}
    blocks, whys, ctrls = [], [], []
    for kind, key in ents:
        parts, why, cs = HANDLERS[kind](kb, key, attrs, cites)
        if why and len(ents) > 1:
            parts.append("**Por qué:**\n" + "\n".join(f"• {line}" for line in why))
        else:
            whys += why
        blocks.append("\n\n".join(parts))
        ctrls += cs
    first = (user_name or "").strip().split(" ")[0].split("@")[0]
    greet = "" if history else (f"Hola, {first[:1].upper() + first[1:]}. " if first else "Hola. ")
    text = greet + "\n\n".join(blocks)
    if missing:
        text += f"\n\nNo encontré **{', '.join(missing)}** en el proyecto."
    if whys:
        text += "\n\n**Por qué:**\n" + "\n".join(f"• {w}" for w in whys[:5])
    cid = next((c for c in ctrls if c in BY_ID), None)
    text += "\n\n" + (f"¿Quieres que prepare las preguntas de auditoría para {cid} o revisamos qué evidencia tienes?" if cid else "¿Te ayudo a bajar esto a una acción concreta?")
    return {"answer": text, "sources": cites.items, "entities": [list(e) for e in ents],
            "controls": list(dict.fromkeys(ctrls))[:8], "followups": followups_for(ents),
            "verbatim": len(ents) > 1}
