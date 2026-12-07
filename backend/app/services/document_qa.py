"""Consultas del chat limitadas al archivo solicitado."""
import re
from collections import Counter, defaultdict
from pathlib import Path

from ..db import db
from ..project import current_id
from ..textutil import find_control_ids, strip_accents, tokenize
from . import citations, corpus_qa, kb, qa, soa

SOA_TITLE = re.compile(r"\bdeclaraci[oó]?n\s+de\s+aplicabilidad\b", re.I)
DOCUMENT_CODE = re.compile(r"\b[A-Z][A-Z0-9]*-[A-Z][A-Z0-9]*-(?:\d{2,}|[A-Z]{2,})(?:-[A-Z0-9]+)*\b", re.I)
OVERVIEW = re.compile(r"de que trata|resume|resumen|explica(?:me)?|describe|conclusion|puedes decir|hablame|analiza")


def _words(text: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", strip_accents(text.casefold())))


def _result(answer, sources=(), entities=(), **extra):
    return {"answer": answer, "sources": list(sources), "entities": list(entities),
            "controls": [], "followups": [], **extra}


def _context(chunks, question):
    return [citations.source_payload(i, ch, 1.0, question) for i, ch in enumerate(chunks, 1)]


def _soa_fields(name, rows, control_ids, question, code):
    """Consulta la fila importada, incluso si luego editaron el SoA en la aplicación."""
    fields = {
        "responsable": ("resp", "Responsable"),
        "aplicabilidad": ("aplica", "Aplicabilidad"),
        "justificación": ("just", "Justificación"),
        "madurez": ("mad", "Madurez"),
        "objetivo": ("target", "Objetivo de madurez"),
        "estado": ("estado", "Estado de implementación"),
        "evidencia": ("evidencia", "Evidencia / fuente"),
    }
    requested = set(qa.attrs_of(question))
    wanted = set()
    if "responsable" in requested:
        wanted.add("responsable")
    if "why" in requested:
        wanted.update(("aplicabilidad", "justificación"))
    if "status" in requested:
        wanted.update(("madurez", "objetivo", "estado"))
    if "evidence" in requested:
        wanted.add("evidencia")
    if not wanted:
        return None
    indexed = {row["id"]: row for row in rows}
    cites = qa.Cites()
    lines = []
    for cid in control_ids:
        row = indexed.get(cid)
        if row is None:
            lines.append(f"No encontré el control **{cid}** en el SoA importado de **{name}**.")
            continue
        extra = row["extra"]
        values = extra.get("_imported_soa")
        if values is None:
            values = {}
            if row["updated_by"] == f"plantilla:{code}":
                values = {"resp": row["responsible"], "aplica": "Sí" if row["applicable"] else "No",
                          "just": row["justification"], "mad": str(row["maturity"]), "target": str(row["target"])}
        loc = qa._where(extra["_src"], f"control {cid}")
        for field, (key, label) in fields.items():
            if field not in wanted:
                continue
            value = values.get(key, extra.get(key))
            if value:
                ref = cites.add(f"SoA · {cid}", name, loc, f"{label}: {value}", cid)
                lines.append(f"**{cid} · {label}.** {value} {ref}")
            else:
                lines.append(f"Para **{cid}**, no pude confirmar el campo «{label}» en la fila importada de **{name}**.")
    return _result("\n\n".join(lines), cites.items, [["document", name]])


def _overview_soa(file, rows):
    applicable = sum(row["applicable"] for row in rows)
    below_target = sum(row["applicable"] and row["maturity"] < row["target"] for row in rows)
    def group_of(row):
        return row["extra"].get("tabla") or row["domain_label"]

    groups = Counter(map(group_of, rows))
    active_groups = Counter(group_of(row) for row in rows if row["applicable"])
    statuses = Counter(row["extra"]["estado"] for row in rows if row["applicable"] and row["extra"].get("estado"))
    cites = qa.Cites()
    totals = f"{len(rows)} controles: {applicable} aplicables y {len(rows) - applicable} no aplicables"
    distribution = ", ".join(f"{group} ({active_groups[group]} de {count} aplicables)" for group, count in groups.items())
    progress = f"{below_target} de los {applicable} controles aplicables están por debajo de su objetivo de madurez"
    cite = cites.add("Declaración de Aplicabilidad", file, "controles importados en el SoA del proyecto",
                     f"{totals}. {distribution}. {progress}.")
    introduction = (
        f"**{Path(file).stem.split('_')[0]}** documenta qué controles de seguridad y privacidad se aplican "
        f"al proyecto, por qué se incluyen o excluyen y cómo se sigue su implementación. {cite}"
    )
    lines = [introduction, f"El SoA registra **{totals}**. El desglose es {distribution}. {cite}"]

    # Una exclusión concreta da contexto a la decisión que resume el total del grupo.
    example = next((row for row in rows if not active_groups[group_of(row)]
                    and row["justification"].strip()), None)
    if example:
        justification = example["justification"].strip()
        source = example["extra"].get("_src")
        loc = qa._where(source, f"control {example['id']}")
        ref = cites.add(f"Exclusión de {example['id']}", file, loc, justification, example["id"])
        lines.append(f"Por ejemplo, **{example['id']}** figura excluido con esta justificación: {justification} {ref}")

    status = ""
    if statuses:
        breakdown = ", ".join(f"{count} «{label}»" for label, count in statuses.most_common())
        ref = cites.add("Estado de implementación importado", file, "estado de los controles aplicables",
                        breakdown)
        status = f" La plantilla registra {breakdown}. {ref}"
    lines.append(f"**Conclusión.** {progress[0].upper() + progress[1:]}. {cite}{status}")
    return _result("\n\n".join(lines), cites.items, [["document", file]])


def draft(question, history):
    if qa.case_followup_intent(question, history):
        return None
    pid = current_id()
    with db() as conn:
        templates = {r["filename"]: dict(r) for r in conn.execute(
            "SELECT filename,code,kind,doc_id,n_records,detail FROM project_templates WHERE project_id=? ORDER BY id", (pid,))}
        files = {r["name"]: r["id"] for r in conn.execute(
            "SELECT name,id FROM documents WHERE project_id=? ORDER BY id", (pid,))}
    names = files.keys() | templates.keys()
    query = _words(question)
    matches = []
    for name in names:
        stem = _words(Path(name).stem)
        code = _words(templates.get(name, {}).get("code") or stem)
        for alias in {stem, code, _words(name)}:
            if alias:
                matches.extend((m.start(), m.end(), name)
                               for m in re.finditer(rf"(?<!\S){re.escape(alias)}(?!\S)", query))
    options = sorted({name for start, end, name in matches
                      if not any(a <= start and end <= b and (a, b) != (start, end)
                                 for a, b, _ in matches)})
    is_soa = bool(SOA_TITLE.search(question))
    if not options and is_soa:
        options = sorted(name for name in names if SOA_TITLE.search(_words(name)) or
                         "SoA" in templates.get(name, {}).get("kind", "").split(" + "))
    goal = corpus_qa.intent(query)
    if goal != "trace" and (
        find_control_ids(question) or qa.RE_RISK.search(question) or qa.RE_TRT.search(question) or qa.RE_PLAN.search(question)
    ):
        goal = None
    known = {_words(info["code"]) for info in templates.values()}
    unknown = [m.group() for m in DOCUMENT_CODE.finditer(question) if _words(m.group()) not in known
               and not any(_words(m.group()) in _words(name) for name in options)]
    if unknown:
        return _result(f"No encontré **{', '.join(dict.fromkeys(unknown))}** entre las plantillas o documentos de este proyecto.")
    contextual = False
    if not options:
        previous = next((h for h in reversed(history or []) if h["role"] == "model"), {})
        if re.match(r"^(?:y |tambien |ademas |como se relacionan|como se complementan|que tienen en comun)", query):
            previous_entities = previous.get("entities", [])
            if ["corpus", "templates"] in previous_entities and re.search(
                r"relacion|complement|conect|conjunto|sirven|funcion|aport|resumen|integr|en comun", query
            ):
                goal = "overview"
                contextual = True
            elif not goal:
                options = [name for kind, name in previous_entities if kind == "document" and name in names]
                contextual = bool(options)
    if not options:
        if not goal:
            return None
        answer, sources, entities, case = corpus_qa.overview(templates, pid, goal, question=question)
        if goal == "inventory" and templates:
            entities = [["corpus", "templates"]]
        context = []
        if goal == "overview" and templates:
            chunks = _corpus_passages(pid, templates)
            context = sources + [{**s, "label": f"S{i}"} for i, s in enumerate(
                _context(chunks, question), len(sources) + 1)]
        return _result(answer, sources, entities, context=context, contextual=contextual, case=case)
    if len(options) > 1:
        if len({(start, end) for start, end, name in matches if name in options}) <= 1:
            return _result("Encontré varios archivos que coinciden: " + ", ".join(f"**{name}**" for name in options)
                           + ". Indica el nombre completo del que quieres consultar.")
        selected = {name: templates[name] for name in options if name in templates}
        answer, sources, _, case = corpus_qa.overview(selected, pid, "overview", selected=True)
        chunks = _corpus_passages(pid, options)
        return _result(answer if selected else "Encontré los archivos " + ", ".join(options) + ".",
                       sources, [["document", name] for name in options], case=case,
                       context=sources + [{**s, "label": f"S{i}"} for i, s in enumerate(
                           _context(chunks, question), len(sources) + 1)])
    name = options[0]
    template = templates.get(name, {})
    terms = set(tokenize(question))
    terms -= set(tokenize(f"{Path(name).stem} {template.get('code', '')}"))
    overview = bool(OVERVIEW.search(query)) or not terms or (is_soa and
        not re.search(r"cuantos?|cuales?|quien|evidencia|justific|madurez|excluid", query))
    kinds = template.get("kind", "").split(" + ")
    if "SoA" in kinds:
        rows = [r for r in soa.rows() if r["extra"].get("_src", {}).get("file") == name]
        control_ids = find_control_ids(question)
        if control_ids and (specific := _soa_fields(name, rows, control_ids, question, template["code"])):
            return specific
        if rows and not control_ids and (overview or re.search(r"cuantos? controles", query)):
            return _overview_soa(name, rows)
    if overview and {"Evaluación de riesgos", "Tratamiento de riesgos"}.intersection(kinds):
        if summary := corpus_qa.risk_overview(name, kinds, qa.Kb(pid)):
            return _result(*summary, [["document", name]])

    doc_id = template.get("doc_id") or files.get(name)
    chunks = [ch for ch in kb.build_chunks(pid)
              if (ch["doc_id"] == doc_id if doc_id else ch["doc"] == name)]
    if not chunks:
        return _result(f"Encontré **{name}**, pero no hay texto consultable para responder sobre su contenido.")
    chunks.sort(key=lambda ch: ch["ord"] if ch["ord"] is not None else 0)
    if control_ids := find_control_ids(question):
        chunks = [ch for ch in chunks if set(control_ids).intersection(find_control_ids(ch["text"]))]
        overview = False
    relevant = [(len(terms & set(tokenize(ch["text"]))), ch) for ch in chunks]
    if not overview:
        relevant.sort(key=lambda item: item[0], reverse=True)
        chunks = [ch for score, ch in relevant if score]
        if not chunks:
            return _result(f"No encontré ese dato en **{name}**.", entities=[["document", name]])

    sections = defaultdict(list)
    for ch in chunks:
        sections[ch["section"] or ch["page"] or ch["title"]].append(ch)
    examples = [items[0] for items in sections.values()]
    if overview:
        examples.sort(key=lambda ch: not re.search(r"\b(objetivo|proposito|finalidad|introduccion)\b",
                                                   _words(ch["section"])))
    if len(examples) <= 4:
        examples.extend(ch for ch in chunks if ch not in examples)
    sources = [citations.source_payload(i, ch, 1.0, question)
               for i, ch in enumerate(examples[:4], 1)]
    intro = f"**{name}**" + (" incluye estas secciones o temas:" if overview else " contiene estos pasajes sobre tu consulta:")
    if overview and sources and re.search(r"\b(objetivo|proposito|finalidad)\b", _words(sources[0]["section"])):
        purpose = sources[0]
        body = purpose["text"].removeprefix(purpose["section"]).lstrip(" .:-")
        if body:
            intro = f"El propósito de **{name}** se describe así: {citations.best_excerpt(body, '', 350)} [{purpose['label']}]"
    lines = [intro]
    for source in sources[1:] if not intro.startswith("**") else sources:
        location = source["section"] or (f"Página {source['page']}" if source["page"] else "")
        excerpt = source["excerpt"]
        lines.append(f"- {f'**{location}**. ' if location else ''}{excerpt} [{source['label']}]")
    # Para síntesis, recorrer todas las secciones antes de añadir más pasajes de una misma sección.
    context_chunks = []
    for offset in range(max(map(len, sections.values()))):
        context_chunks.extend(items[offset] for items in sections.values() if offset < len(items))
    context = _context(context_chunks, question)
    return _result(lines[0] + "\n\n" + "\n".join(lines[1:]), sources, [["document", name]], context=context,
                   contextual=contextual)


def _corpus_passages(pid, filenames):
    by_file = defaultdict(list)
    for chunk in kb.build_chunks(pid):
        if chunk["kind"] == "doc" and chunk["doc"] in filenames:
            by_file[chunk["doc"]].append(chunk)
    passages = []
    for name in filenames:
        group = by_file[name]
        original = [chunk for chunk in group if chunk["doc_id"]]
        passages.extend(original or group)
    return passages
