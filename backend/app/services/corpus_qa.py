"""Inventario y relaciones verificables entre las plantillas del proyecto."""
import re
from collections import Counter
from pathlib import Path

from . import qa


def intent(query: str) -> str | None:
    scope = r"plantillas|documentos|archivos|base de (?:datos|conocimiento)|corpus"
    if re.search(r"\b(sigue\w*|rastrea\w*|traza\w*|recorre\w*|rastreab\w*|trazab\w*|muestra\w*|explica\w*)\b", query) and (
        re.search(r"\bcaso\b", query) or re.search(r"\bdesde\b.+\bhasta\b", query)
    ):
        stages = (r"\binventario\b", r"\briesgos?\b", r"\bmedidas?\b", r"\bplan\b", r"\bsoa\b")
        if sum(bool(re.search(stage, query)) for stage in stages) >= 2:
            return "trace"
    if re.search(r"\b(?:resume|resumen (?:general )?de|analiza|que sabes de|que puedes decir de)\b", query) and re.search(
        r"\b(?:este|mi|el) proyecto\b", query
    ):
        return "overview"
    if re.search(scope, query):
        if re.search(r"\b(relacion\w*|conjunto|conect\w*|complement\w*|cruz\w*|integr\w*|interact\w*|flujo|sirven|analiz\w*|resume\w*|funcion\w*)\b", query):
            return "overview"
        if re.search(r"\b(cuales|que|lista\w*|inventario|cuantos?|muestra\w*)\b", query):
            return "inventory"
    return None


def _record_source(cites, record, tag, title, excerpt):
    source = record["_srcs"][tag]
    return cites.add(title, source["file"], qa._where(source, "registro importado"), excerpt)


def _trace(cites, data, allowed=None, *, complete=False, risk_ids=()):
    """Un ejemplo que une evaluación, tratamiento y ejecución por sus identificadores reales."""
    for key, risk in data.recs.get("risk", {}).items():
        if risk_ids and key not in risk_ids:
            continue
        locations = risk.get("_srcs", {})
        plan_id = risk.get("plan_actividad")
        plan = data.get("plan", plan_id)
        if not plan or not {"eval", "treat"} <= locations.keys() or not plan.get("_srcs", {}).get("tbl"):
            continue
        files = {locations[tag]["file"] for tag in ("eval", "treat")} | {plan["_srcs"]["tbl"]["file"]}
        if locations["eval"]["file"] == locations["treat"]["file"] or (
            allowed and not {locations[tag]["file"] for tag in ("eval", "treat")} <= allowed
        ):
            continue
        chosen = risk.get("controls_701", []) + risk.get("controls_27001", [])
        trt_id = risk.get("treatment_id")
        trt = data.get("treatment", trt_id) or {}
        rop = trt.get("_srcs", {}).get("rop")
        control = next((data.soa[cid] for cid in chosen if cid in data.soa
                        and data.soa[cid]["extra"].get("_src")
                        and (not allowed or data.soa[cid]["extra"]["_src"]["file"] in allowed)), None)
        if complete and (not rop or not control or not risk.get("medios") or
                         (allowed and (not files <= allowed or rop["file"] not in allowed))):
            continue
        level = risk.get("nivel") or "sin nivel indicado"
        option = risk.get("opcion") or "sin registrar"
        owner = plan.get("responsable") or "responsable pendiente de registrar"
        if complete:
            cid = control["id"]
            source = control["extra"]["_src"]
            register = _record_source(cites, trt, "rop", trt_id, trt.get("name", trt_id))
            assessment = _record_source(cites, risk, "eval", key,
                                        f"Tratamiento: {trt_id} · {risk['amenaza']} · nivel {level}")
            treatment = _record_source(cites, risk, "treat", key,
                                       f"Medida prevista: {risk['medios']} · actividad {plan_id} · control {cid}")
            execution = _record_source(cites, plan, "tbl", plan_id, f"{plan.get('name', '')} · {owner}")
            soa_ref = cites.add(cid, source["file"], qa._where(source, "registro importado"),
                                f"{cid} · {control['name']}")
            steps = [
                f"1. **Inventario.** {trt_id} registra {trt.get('name', trt_id)}. {register}",
                f"2. **Evaluación.** Para {trt_id} se identificó **{key}**, «{risk['amenaza']}», con nivel {level}. {assessment}",
                f"3. **Medida prevista.** Para {key}, el cuadro de tratamiento indica: {qa._val(risk['medios'])}. {treatment}",
                f"4. **Plan.** La actividad **{plan_id}** se asigna a **{owner}**. {execution}",
                f"5. **SoA.** Entre los controles elegidos para {key}, **{cid} ({control['name']})** figura en el SoA. {treatment} {soa_ref}",
            ]
            return f"El caso **{trt_id} → {key} → {plan_id} → {cid}** se sigue así.\n\n" + "\n".join(steps), {
                "risk": key, "treatment": trt_id, "plan": plan_id, "control": cid,
            }
        assessment = _record_source(cites, risk, "eval", key, f"{risk['amenaza']} · nivel {level}")
        treatment = _record_source(cites, risk, "treat", key,
                                   f"Opción: {option} · actividad {plan_id} · controles: {', '.join(chosen)}")
        lead = ""
        if rop and (not allowed or rop["file"] in allowed):
            register = _record_source(cites, trt, "rop", trt_id, trt.get("name", trt_id))
            lead = f"el inventario registra **{trt_id}** ({trt.get('name', trt_id)}) {register}. "
        relation = (f"Por ejemplo, {lead}{'La' if lead else 'la'} evaluación identifica **{key}** "
                    f"({risk['amenaza']}) con nivel **{level}** {assessment}. "
                    f"El cuadro de tratamiento registra la opción **{option}** y lo vincula con **{plan_id}** {treatment}.")
        if allowed and not files <= allowed:
            return relation, {}
        execution = _record_source(cites, plan, "tbl", plan_id, f"{plan.get('name', '')} · {owner}")
        relation += f" El plan asigna esa actividad a **{owner}** {execution}."
        case = {"risk": key, "plan": plan_id}
        if lead:
            case["treatment"] = trt_id
        if control:
            cid = control["id"]
            src = control["extra"]["_src"]
            control_ref = cites.add(cid, src["file"], qa._where(src, "registro importado"),
                                    f"{cid} · {control['name']}")
            relation += f" Uno de los controles elegidos para ese riesgo, **{cid}**, figura en el SoA {treatment} {control_ref}."
            case["control"] = cid
        return relation, case
    return "", {}


def overview(templates, pid, goal, selected=False, question=""):
    cites = qa.Cites()
    if not templates:
        return "Este proyecto aún no tiene plantillas importadas.", [], [], {}
    if goal == "trace":
        data = qa.Kb(pid)
        risk_ids = {data.find_num("risk", number) or f"R{number:02d}" for match in qa.RE_RISK.finditer(question)
                    for number in qa._nums(match)}
        trace, case = _trace(cites, data, set(templates), complete=True, risk_ids=risk_ids)
        if not trace:
            scope = f" para **{', '.join(sorted(risk_ids))}**" if risk_ids else ""
            trace = f"No encontré un caso{scope} que pueda seguir con fuentes desde el inventario hasta el SoA."
        return trace, cites.items, [["corpus", "templates"]], case

    entries = {}
    for name, info in templates.items():
        code = info["code"]
        # Los códigos largos de archivos sin identificador formal no aportan una etiqueta adicional.
        prefix = f"**{code}** · " if code and "-" in code and name.startswith(code + "_") else ""
        title = Path(name).stem.removeprefix(code + "_").replace("_", " ")
        count = info["n_records"]
        detail = f"{info['kind']}" + (f" · {count} registros importados" if count else "")
        cite = cites.add(title, name, "inventario de plantillas del proyecto", f"{detail}. {info['detail']}")
        entries[name] = (f"- {prefix}{title} ({Path(name).suffix[1:].upper()}) {cite}", cite)
    total = len(templates)
    formats = Counter(Path(name).suffix[1:].upper() for name in templates)
    subject = "La consulta abarca" if selected else "El proyecto tiene"
    inventory = f"{subject} **{total} plantillas importadas** ({', '.join(f'{n} {ext}' for ext, n in formats.items())})."
    if goal == "inventory":
        return inventory + "\n\n" + "\n".join(line for line, _ in entries.values()), cites.items, [], {}

    roles = [
        ("Definen el alcance, las reglas y el método de evaluación", ("ALC", "POL", "MET")),
        ("Identifican los tratamientos de datos y los requisitos aplicables", ("ROP", "REQ")),
        ("Evalúan riesgos, eligen medidas y asignan actividades para ejecutarlas", ("RSK",)),
        ("Registran los controles, justifican su aplicabilidad y permiten seguir su implementación", ("SOA",)),
        ("Llevan el sistema a la práctica con procedimientos, registros y capacitación", ("DER", "INC", "DOC", "MCO", "CAP")),
    ]
    lines = []
    grouped = set()
    for role, codes in roles:
        group = [(templates[name]["code"], ref) for name, (_, ref) in entries.items()
                 if templates[name]["code"].upper().startswith("PIMS-")
                 and set(templates[name]["code"].upper().split("-")) & set(codes)]
        if group:
            lines.append(f"- {role}. " + ", ".join(f"**{code}** {ref}" for code, ref in group))
            grouped.update(code for code, _ in group)
    data = qa.Kb(pid)
    trace, case = _trace(cites, data, set(templates))
    text = inventory
    if selected:
        stages = [
            ("Evaluación de riesgos", "identifica y prioriza los riesgos por su consecuencia y probabilidad"),
            ("Tratamiento de riesgos", "registra las medidas y controles elegidos y estima el riesgo residual"),
        ]
        comparison = [
            f"**{info['code']}** {role}. {entries[name][1]}"
            for kind, role in stages for name, info in templates.items()
            if kind in info["kind"].split(" + ")
        ]
        if len(comparison) >= 2:
            return "\n\n".join(comparison + ([trace] if trace else [])), cites.items, [], case
    if lines:
        text += "\n\n" + "\n".join(lines)
    if trace:
        text += "\n\n" + trace
    remaining = [line for name, (line, _) in entries.items() if templates[name]["code"] not in grouped]
    if remaining:
        text += "\n\n" + "\n".join(remaining)
    return text, cites.items, [["corpus", "templates"]], case


def risk_overview(name, kinds, data):
    """Interpreta las cifras del cuadro sin confundir evaluación inicial con riesgo residual."""
    if "Evaluación de riesgos" in kinds:
        tag, level_field = "eval", "nivel"
        intro = ("identifica y prioriza los riesgos de privacidad y seguridad de cada tratamiento. "
                 "Relaciona el activo, la amenaza y la vulnerabilidad con el propietario y estima el nivel "
                 "a partir de la consecuencia y la probabilidad")
    elif "Tratamiento de riesgos" in kinds:
        tag, level_field = "treat", "nivel_residual"
        intro = ("registra qué se decide hacer con los riesgos evaluados, qué controles se proponen y qué actividades "
                 "del plan los implementan. También permite revisar el riesgo residual estimado")
    else:
        return None
    rows = [(key, risk) for key, risk in data.recs.get("risk", {}).items()
            if risk.get("_srcs", {}).get(tag, {}).get("file") == name]
    if not rows:
        return None
    counts = Counter(risk[level_field] for _, risk in rows if risk.get(level_field))
    breakdown = ", ".join(f"{n} de nivel «{level}»" for level, n in counts.most_common())
    total = f"{len(rows)} riesgos" + (f" ({breakdown})" if breakdown else "")
    cites = qa.Cites()
    ref = cites.add("Resumen de los riesgos importados", name, "filas importadas de la plantilla", total)
    lines = [f"**{Path(name).stem.split('_')[0]}** {intro}. {ref}", f"El cuadro registra **{total}**. {ref}"]
    key, risk = max(rows, key=lambda pair: pair[1].get("riesgo" if tag == "eval" else "riesgo_residual", 0))
    if tag == "eval" and risk.get("amenaza") and risk.get("nivel"):
        excerpt = f"{risk['amenaza']} · {risk['nivel']} · {risk.get('propietario', '')}"
        example = _record_source(cites, risk, tag, key, excerpt)
        lines.append(f"Por ejemplo, **{key}** evalúa «{risk['amenaza']}» y lo clasifica como **{risk['nivel']}**. {example}")
    linked = {r["_srcs"]["treat"]["file"] for _, r in rows if r.get("_srcs", {}).get("treat")}
    if tag == "eval" and linked:
        linked_files = ", ".join(f"**{Path(file).stem.split('_')[0]}**" for file in sorted(linked))
        sample_key, sample = next((key, r) for key, r in rows if r.get("_srcs", {}).get("treat"))
        assessment = _record_source(cites, sample, "eval", sample_key, f"Identificador de evaluación: {sample_key}")
        relation = _record_source(cites, sample, "treat", sample_key, f"Identificador de tratamiento: {sample_key}")
        lines.append(f"El cuadro sirve para priorizar los riesgos. Sus identificadores permiten consultar en {linked_files} "
                     f"qué medidas se proponen y cuánto riesgo quedaría después. {assessment} {relation}")
    return "\n\n".join(lines), cites.items
