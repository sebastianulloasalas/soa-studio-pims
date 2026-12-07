"""Importador de plantillas: convierte XLSX / DOCX / ZIP en registros de la base de datos del proyecto.

El reconocimiento se hace por la estructura (encabezados), no por el nombre del archivo, de modo que sirve para cualquier
plantilla con el mismo formato. Todo documento (DOCX/PDF/TXT/MD) además se indexa para el asistente (RAG).
"""
import json
import re
import zipfile
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

from .. import catalog, rag
from ..db import db
from ..kb.controls_data import BY_ID as BASE_BY_ID
from ..textutil import strip_accents
from . import kb as kbsvc

MAX_MEMBERS, MAX_FILE = 120, 15 * 1024 * 1024
DOC_EXT = (".docx", ".pdf", ".txt", ".md")
SUPPORTED = (".xlsx", ".zip") + DOC_EXT

# Tipos de registro y columnas con que se muestran en la sección Proyectos.
KINDS: dict[str, tuple[str, list[tuple[str, str]]]] = {
    "treatment": ("Tratamientos (RoPA)", [("key", "ID"), ("name", "Tratamiento"), ("unidad", "Unidad responsable"), ("bancos", "Bancos de datos"),
                  ("finalidades", "Finalidades"), ("datos", "Categorías de datos"), ("sensibles", "¿Sensibles?"), ("menores", "¿Menores?"),
                  ("base_legal", "Base legal"), ("conservacion", "Conservación"), ("controles", "Controles clave"), ("eipd", "¿EIPD?")]),
    "risk": ("Riesgos", [("key", "N.º"), ("treatment_id", "Trat."), ("amenaza", "Amenaza"), ("activo", "Activo"), ("vulnerabilidad", "Vulnerabilidad"),
             ("propietario", "Propietario"), ("co", "CO"), ("ct", "CT"), ("p", "P"), ("nivel", "Nivel"), ("opcion", "Opción de tratamiento"),
             ("controls_701", "Controles 27701"), ("controls_27001", "Controles 27001"), ("plan_actividad", "Plan"), ("nivel_residual", "Residual"),
             ("aprobacion", "Aprobación")]),
    "requirement": ("Requisitos legales", [("key", "N.º"), ("name", "Requisito"), ("documento", "Documento que lo impone"), ("controles", "Controles / cláusulas"),
                    ("responsable", "Responsable"), ("plazos", "Plazos"), ("partes", "Partes interesadas"), ("estado", "Verificación")]),
    "plan": ("Plan de tratamiento", [("key", "N.º"), ("name", "Actividad"), ("riesgos_controles", "Riesgos y controles"), ("responsable", "Responsable"),
             ("plazos", "Plazos"), ("metodo", "Evaluación de resultados"), ("estado", "Estado")]),
    "approval": ("Aprobación de propietarios", [("name", "Propietario del riesgo"), ("riesgos", "Riesgos"), ("aprueba", "Aprueba el plan"), ("acepta", "Acepta el residual")]),
    "threat_cat": ("Catálogo de amenazas", [("name", "Amenaza"), ("origen", "Origen")]),
    "vuln_cat": ("Catálogo de vulnerabilidades", [("name", "Vulnerabilidad"), ("origen", "Origen")]),
    "asset_cat": ("Catálogo de activos", [("categoria", "Categoría"), ("name", "Elemento"), ("origen", "Origen")]),
}
HIDDEN_KINDS = {"clause_link"}

# Familia (organizacional/personas/físico/tecnológico) de los controles A.3 de 27701, usada por el simulador de auditoría.
A3_FAMILY = {**{n: "tecnologico" for n in (8, 9, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31)}, 17: "personas", 18: "personas", 19: "fisico", 20: "fisico", 21: "fisico"}


def norm(s) -> str:
    return re.sub(r"[^a-z0-9]+", " ", strip_accents(str(s or "")).lower()).strip()


def S(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v).strip()
    return "" if s.startswith("=") else s


def _int(v, lo=0, hi=5, default=0) -> int:
    try:
        return max(lo, min(hi, int(float(S(v)))))
    except ValueError:
        return default


def _list(v) -> list[str]:
    return [x.strip() for x in re.split(r"[;,\n]", S(v)) if x.strip() and x.strip() not in ("—", "-")]


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def colmap(header: list, spec: dict[str, list[str]]) -> dict[str, int]:
    """field -> índice de columna; cada alias coincide si es igual al encabezado normalizado o su prefijo de palabra."""
    h = [norm(x) for x in header]
    out: dict[str, int] = {}
    for field, aliases in spec.items():
        for i, t in enumerate(h):
            if i in out.values():
                continue
            if t and any(t == a or t.startswith(a + " ") for a in aliases):
                out[field] = i
                break
    return out


def _get(row, cm, field) -> str:
    i = cm.get(field)
    return S(row[i]) if i is not None and i < len(row) else ""


def nivel(score: int) -> str:
    return "Bajo (aceptable)" if score <= 3 else "Medio (tratar)" if score == 4 else "Alto (tratar con prioridad)"


ID_RE = re.compile(r"\bA\.\d\.\d{1,2}(?:\.\d{1,2})?\b|\b[5-8]\.\d{1,2}\b")


def ids_in(text: str) -> list[str]:
    return list(dict.fromkeys(ID_RE.findall(text or "")))


def src(rep: dict, row_no: int) -> dict:
    """Procedencia exacta de un dato: archivo, hoja (o tabla) y fila del original."""
    return {"file": rep.get("filename", ""), "sheet": rep.get("sheet", ""), "row": row_no}


def upsert_record(c, pid: int, kind: str, key: str, data: dict, source: str, ord_: int = 0) -> None:
    row = c.execute("SELECT data FROM records WHERE project_id=? AND kind=? AND key=?", (pid, kind, key)).fetchone()
    if row:
        cur = json.loads(row[0])
        srcs = {**cur.get("_srcs", {}), **data.get("_srcs", {})}
        cur.update({k: v for k, v in data.items() if v not in ("", None, [])})
        if srcs:
            cur["_srcs"] = srcs
        c.execute("UPDATE records SET data=?, source=? WHERE project_id=? AND kind=? AND key=?", (json.dumps(cur, ensure_ascii=False), source, pid, kind, key))
    else:
        c.execute("INSERT INTO records(project_id,kind,key,ord,data,source) VALUES (?,?,?,?,?,?)",
                  (pid, kind, key, ord_, json.dumps({k: v for k, v in data.items() if v not in ("", None)}, ensure_ascii=False), source))


# ---------- controles y SoA ----------
def _family_for(cid: str, domain: str) -> str:
    m = re.fullmatch(r"A\.3\.(\d+)", cid)
    if m:
        return A3_FAMILY.get(int(m.group(1)), "organizacional")
    return "organizacional" if cid.startswith("A.") else (domain if domain in ("organizacional", "personas", "fisico", "tecnologico") else "organizacional")


def ensure_control(c, pid: int, cid: str, name: str = "", tabla: str = "", summary: str = "", extra: dict | None = None) -> bool:
    """Crea el control si no existe; si existe, solo completa su ficha ('extra'). Devuelve True si lo creó."""
    row = c.execute("SELECT extra, summary FROM project_controls WHERE project_id=? AND control_id=?", (pid, cid)).fetchone()
    extra = {k: v for k, v in (extra or {}).items() if v not in ("", None, [])}
    if row:
        cur = json.loads(row["extra"] or "{}")
        cur.update(extra)
        c.execute("UPDATE project_controls SET extra=?, summary=? WHERE project_id=? AND control_id=?",
                  (json.dumps(cur, ensure_ascii=False), row["summary"] or summary, pid, cid))
        return False
    m = re.match(r"A\.(\d)", tabla or cid)
    if m and cid.startswith("A."):
        domain, label, catalog_name = f"a{m.group(1)}", tabla or f"A.{m.group(1)}", "27701:2025"
    elif cid in BASE_BY_ID:
        b = BASE_BY_ID[cid]
        domain, label, catalog_name, name, summary = b["domain"], b["domain_label"], "27001:2022", name or b["name"], summary or b["summary"]
    else:
        domain, label, catalog_name = (re.sub(r"\W+", "", norm(tabla)) or "general")[:20], tabla or "General", "personalizado"
    ordn = c.execute("SELECT COALESCE(MAX(ord),0)+1 FROM project_controls WHERE project_id=?", (pid,)).fetchone()[0]
    kw = " ".join(x for x in (name, summary, extra.get("objetivo", ""), extra.get("documento", "")) if x)
    c.execute("INSERT INTO project_controls(project_id,control_id,ord,name,domain,domain_label,family,tipo,summary,keywords,refs2013,is_new,catalog,extra) "
              "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
              (pid, cid, ordn, name or cid, domain, label, _family_for(cid, domain), "Anexo A · 27701" if catalog_name == "27701:2025" else "",
               summary, kw, "[]", 0, catalog_name, json.dumps(extra, ensure_ascii=False)))
    c.execute("INSERT OR IGNORE INTO soa(project_id,control_id) VALUES (?,?)", (pid, cid))
    return True


SOA_SPEC = {"id": ["control id"], "tabla": ["tabla"], "objetivo": ["objetivo de control"], "titulo": ["titulo del control"], "aplica": ["applicable"],
            "just": ["justification"], "resp": ["responsible"], "mad": ["maturity"], "target": ["target"], "estado": ["estado de implementacion"],
            "evid": ["evidencia"], "riesgos": ["riesgos vinculados"], "plan": ["actividades del plan"], "exp": ["expediente"],
            "orient": ["orientacion"], "doc": ["documento pims", "documento"], "art": ["articulos"]}


def _sheet_soa(c, pid, rows, hi, code, rep):
    cm = colmap(rows[hi], SOA_SPEC)
    n = new = 0
    for ri, row in enumerate(rows[hi + 1:]):
        cid = _get(row, cm, "id")
        if not cid or norm(cid) in ("control id",):
            continue
        extra = {"tabla": _get(row, cm, "tabla"), "objetivo": _get(row, cm, "objetivo"), "estado": _get(row, cm, "estado"), "evidencia": _get(row, cm, "evid"),
                 "riesgos": _list(_get(row, cm, "riesgos")), "plan": _list(_get(row, cm, "plan")), "expediente": _get(row, cm, "exp"),
                 "orientacion": _get(row, cm, "orient"), "documento": _get(row, cm, "doc"), "articulos": _get(row, cm, "art"), "fuente": code,
                 "_src": src(rep, hi + 2 + ri)}
        extra["_imported_soa"] = {field: _get(row, cm, field)
                                  for field in ("aplica", "just", "resp", "mad", "target")}
        new += ensure_control(c, pid, cid, _get(row, cm, "titulo"), _get(row, cm, "tabla"), _get(row, cm, "objetivo"), extra)
        ap = _get(row, cm, "aplica")
        sets = {"updated_at": _now(), "updated_by": f"plantilla:{code}"}
        if ap:
            sets["applicable"] = 0 if norm(ap) in ("no", "n", "0", "false") else 1
        sets["justification"] = _get(row, cm, "just")
        if _get(row, cm, "resp"):
            sets["responsible"] = _get(row, cm, "resp")
        if _get(row, cm, "mad") != "":
            sets["maturity"] = _int(_get(row, cm, "mad"))
        if _get(row, cm, "target") != "":
            sets["target"] = _int(_get(row, cm, "target"), default=4)
        c.execute(f"UPDATE soa SET {','.join(k + '=?' for k in sets)} WHERE project_id=? AND control_id=?", (*sets.values(), pid, cid))
        n += 1
    rep["items"].append(f"SoA: {n} controles ({new} nuevos)")
    return "SoA", n


def _sheet_controls(c, pid, rows, hi, code, rep):
    cm = colmap(rows[hi], {"id": ["control"], "tabla": ["tabla"], "titulo": ["titulo"], "exp": ["expediente"]})
    n = 0
    for ri, row in enumerate(rows[hi + 1:]):
        cid = _get(row, cm, "id")
        if re.fullmatch(r"A\.\d\.\d+(\.\d+)?|[5-8]\.\d{1,2}", cid):
            ensure_control(c, pid, cid, _get(row, cm, "titulo"), _get(row, cm, "tabla"), "", {"expediente": _get(row, cm, "exp")})
            n += 1
    rep["items"].append(f"Catálogo de controles: {n}")
    return "Catálogo de controles", n


# ---------- tratamientos ----------
ROP_SPEC = {"key": ["id"], "name": ["tratamiento"], "bancos": ["banco s de datos", "banco"], "unidad": ["unidad responsable"], "rol": ["rol de la unsa", "rol"],
            "finalidades": ["finalidades"], "titulares": ["categorias de titulares"], "datos": ["categorias de datos"], "sensibles": ["datos sensibles"],
            "menores": ["menores"], "base_legal": ["base legal"], "destinatarios": ["destinatarios"], "transf_int": ["transferencia internacional"],
            "sistemas": ["sistemas"], "conservacion": ["plazo de conservacion"], "controles": ["controles de seguridad clave"], "eipd": ["evaluacion de impacto"]}


def _sheet_treatments(c, pid, rows, hi, code, rep):
    cm = colmap(rows[hi], ROP_SPEC)
    n = 0
    for i, row in enumerate(rows[hi + 1:]):
        key = _get(row, cm, "key")
        if not re.fullmatch(r"T\d+", key):
            continue
        d = {f: _get(row, cm, f) for f in cm if f != "key"}
        d["controles_ids"] = ids_in(d.get("controles", ""))
        d["_srcs"] = {("rop" if "base_legal" in cm else "min"): src(rep, hi + 2 + i)}
        upsert_record(c, pid, "treatment", key, d, code, i)
        n += 1
    rep["items"].append(f"Tratamientos: {n}")
    return "Inventario de tratamientos", n


# ---------- riesgos ----------
RISK_SPEC = {"key": ["n riesgo"], "treatment_id": ["id trat"], "treatment": ["tratamiento"], "activo": ["activo"], "propietario_activo": ["propietario del activo"],
             "amenaza": ["amenaza"], "vulnerabilidad": ["vulnerabilidad"], "propietario": ["propietario del riesgo"], "categorias": ["categorias de datos"],
             "co": ["consecuencia organizacion"], "ct": ["consecuencia titulares"], "p": ["probabilidad"], "controles_existentes": ["controles existentes"]}


def _sheet_risk_eval(c, pid, rows, hi, code, rep):
    cm = colmap(rows[hi], RISK_SPEC)
    n = 0
    for i, row in enumerate(rows[hi + 1:]):
        key = _get(row, cm, "key")
        if not re.fullmatch(r"R\d+", key):
            continue
        d = {f: _get(row, cm, f) for f in cm if f != "key"}
        co, ct, p = _int(d.get("co"), 1, 3, 1), _int(d.get("ct"), 1, 3, 1), _int(d.get("p"), 1, 3, 1)
        d.update(co=co, ct=ct, p=p, consecuencia=max(co, ct), riesgo=max(co, ct) + p, nivel=nivel(max(co, ct) + p), name=d.get("amenaza", ""),
                 _srcs={"eval": src(rep, hi + 2 + i)})
        upsert_record(c, pid, "risk", key, d, code, i)
        n += 1
    rep["items"].append(f"Riesgos evaluados: {n}")
    return "Evaluación de riesgos", n


def _sheet_risk_treat(c, pid, rows, hi, code, rep):
    h = rows[hi]
    cm = colmap(h, {"key": ["n riesgo"], "opcion": ["opcion de tratamiento"], "c701": ["controles iso iec 27701"], "c27001": ["controles iso iec 27001"],
                    "medios": ["medios de implementacion"], "plan": ["actividad del plan"], "aprob": ["aprobacion del propietario"]})
    pos = {S(x).replace("′", "'").replace("’", "'").upper(): i for i, x in enumerate(h)}
    n = 0
    for i, row in enumerate(rows[hi + 1:]):
        key = _get(row, cm, "key")
        if not re.fullmatch(r"R\d+", key):
            continue
        g = lambda k: S(row[pos[k]]) if k in pos and pos[k] < len(row) else ""  # noqa: E731
        co, ct, p = _int(g("CO'"), 1, 3, 0), _int(g("CT'"), 1, 3, 0), _int(g("P'"), 1, 3, 0)
        d = {"opcion": _get(row, cm, "opcion"), "controls_701": _list(_get(row, cm, "c701")), "controls_27001": _list(_get(row, cm, "c27001")),
             "medios": _get(row, cm, "medios"), "plan_actividad": _get(row, cm, "plan"), "aprobacion": _get(row, cm, "aprob"), "_srcs": {"treat": src(rep, hi + 2 + i)}}
        if co and ct and p:
            d.update(co_r=co, ct_r=ct, p_r=p, riesgo_residual=max(co, ct) + p, nivel_residual=nivel(max(co, ct) + p))
        upsert_record(c, pid, "risk", key, d, code, i)
        n += 1
    rep["items"].append(f"Tratamiento de riesgos: {n}")
    return "Tratamiento de riesgos", n


def _sheet_catalogs(c, pid, rows, hi, code, rep):
    h = [norm(x) for x in rows[hi]]
    ix = lambda name, start=0: next((i for i in range(start, len(h)) if h[i] == name), None)  # noqa: E731
    ia, iv, ic = ix("amenazas"), ix("vulnerabilidades"), ix("categoria de activos")
    n = 0
    for j, row in enumerate(rows[hi + 1:]):
        for kind, i in (("threat_cat", ia), ("vuln_cat", iv)):
            if i is not None and i < len(row) and S(row[i]):
                upsert_record(c, pid, kind, f"{kind[0]}{j:03d}", {"name": S(row[i]), "origen": S(row[i + 1]) if i + 1 < len(row) else ""}, code, j)
                n += 1
        if ic is not None and ic + 1 < len(row) and S(row[ic + 1]):
            upsert_record(c, pid, "asset_cat", f"a{j:03d}", {"categoria": S(row[ic]), "name": S(row[ic + 1]), "origen": S(row[ic + 2]) if ic + 2 < len(row) else ""}, code, j)
            n += 1
    rep["items"].append(f"Catálogos de amenazas, vulnerabilidades y activos: {n}")
    return "Catálogos", n


def _sheet_evidence(c, pid, rows, hi, code, rep):
    cm = colmap(rows[hi], {"cid": ["control id"], "title": ["title", "titulo"], "url": ["url"], "note": ["note", "nota"]})
    n = 0
    for row in rows[hi + 1:]:
        cid, title = _get(row, cm, "cid"), _get(row, cm, "title")
        if not cid or not title or not c.execute("SELECT 1 FROM project_controls WHERE project_id=? AND control_id=?", (pid, cid)).fetchone():
            continue
        if c.execute("SELECT 1 FROM evidence WHERE project_id=? AND control_id=? AND title=?", (pid, cid, title)).fetchone():
            continue
        url = _get(row, cm, "url")
        c.execute("INSERT INTO evidence(project_id,control_id,title,url,note,created_by) VALUES (?,?,?,?,?,?)",
                  (pid, cid, title[:160], url[:500] if url.startswith("http") else "", _get(row, cm, "note")[:500], f"plantilla:{code}"))
        n += 1
    rep["items"].append(f"Evidencias: {n}")
    return "Evidencias", n


def _detect(rows) -> tuple | None:
    for hi, row in enumerate(rows[:15]):
        h = [norm(x) for x in row]
        if not any(h):
            continue
        has = lambda *a: all(x in h for x in a)  # noqa: E731
        if has("control id", "justification"):
            return _sheet_soa, hi
        if has("control id", "title", "url"):
            return _sheet_evidence, hi
        if any(x.startswith("n riesgo") for x in h) and any(x.startswith("opcion de tratamiento") for x in h):
            return _sheet_risk_treat, hi
        if any(x.startswith("n riesgo") for x in h) and "amenaza" in h and any(x.startswith("consecuencia organizacion") for x in h):
            return _sheet_risk_eval, hi
        if has("id", "tratamiento") and any(x.startswith("base legal") for x in h):
            return _sheet_treatments, hi
        if has("id", "tratamiento", "sistemas") and "unidad responsable" in h:
            return _sheet_treatments, hi
        if has("amenazas", "vulnerabilidades"):
            return _sheet_catalogs, hi
        if h[:1] == ["control"] and "tabla" in h and "titulo" in h:
            return _sheet_controls, hi
        if h[:2] == ["control", "titulo"] and len([x for x in h if x]) == 2:
            return _sheet_controls, hi
    return None


def _xlsx(c, pid, name, data, code, rep) -> int:
    from openpyxl import load_workbook

    wb = load_workbook(BytesIO(data), data_only=False, read_only=False)
    total, kinds = 0, []
    for ws in wb.worksheets:
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        det = _detect(rows)
        rep["sheet"] = ws.title
        if det:
            fn, hi = det
            k, n = fn(c, pid, rows, hi, code, rep)
            kinds.append(k)
            total += n
    rep["kind"] = " + ".join(dict.fromkeys(kinds)) or "Sin tablas reconocidas"
    return total


# ---------- documentos ----------
def _tables(c, pid, tables, code, rep) -> int:
    total = 0
    for ti, t in enumerate(tables, 1):
        rep["sheet"] = f"Tabla {ti}"
        rows = [[S(cell) for cell in r] for r in t]
        if not rows:
            continue
        h = [norm(x) for x in rows[0]]
        if "requisito" in h and any(x.startswith("documento que impone") for x in h):
            cm = colmap(rows[0], {"key": ["n"], "name": ["requisito"], "documento": ["documento que impone el requisito"], "controles": ["controles clausulas del pims"],
                                  "responsable": ["persona responsable del cumplimiento"], "plazos": ["plazos"], "partes": ["partes interesadas"], "estado": ["estado de verificacion"]})
            kind, label, keyf = "requirement", "Requisitos legales", "key"
        elif any(x.startswith("descripcion de actividades") for x in h):
            cm = colmap(rows[0], {"key": ["n"], "name": ["descripcion de actividades"], "riesgos_controles": ["riesgos y controles"], "recursos": ["recursos generales"],
                                  "responsable": ["persona responsable"], "plazos": ["plazos de inicio"], "capacitacion": ["programas de capacitacion"],
                                  "metodo": ["metodo para evaluacion"], "estado": ["estado"]})
            kind, label, keyf = "plan", "Plan de tratamiento", "key"
        elif "propietario del riesgo" in h and "riesgos" in h and any(x.startswith("aprueba") for x in h):
            cm = colmap(rows[0], {"name": ["propietario del riesgo"], "riesgos": ["riesgos"], "aprueba": ["aprueba el plan"], "acepta": ["acepta el riesgo residual"]})
            kind, label, keyf = "approval", "Aprobación de propietarios", "name"
        else:
            continue
        n = 0
        for i, row in enumerate(rows[1:]):
            data = {f: _get(row, cm, f) for f in cm}
            key = data.get(keyf, "")
            if not key:
                continue
            data["_srcs"] = {"tbl": src(rep, i + 2)}
            if kind == "plan":
                data["riesgos_ids"] = list(dict.fromkeys(re.findall(r"\bR\d{1,3}\b", data.get("riesgos_controles", ""))))
                data["controles_ids"] = ids_in(data.get("riesgos_controles", ""))
            elif kind == "requirement":
                data["controles_ids"] = ids_in(data.get("controles", ""))
            upsert_record(c, pid, kind, key, data, code, i)
            n += 1
        rep["items"].append(f"{label}: {n}")
        rep["kind"] = (rep.get("kind", "Documento") + " + " if rep.get("kind", "Documento") != "Documento" else "") + label
        total += n
    return total


def _code(filename: str) -> str:
    stem = Path(filename).stem
    tok = stem.split("_")[0]
    return stem if tok.isdigit() else tok


def _document(pid, name, data, user, rep, tables_cb=None) -> int:
    pages = rag.extract_text(name, data)
    doc_id, n = kbsvc.add_document(pid, name, pages, user, "plantilla")
    rep["items"].append(f"Documento indexado: {n} fragmentos")
    return doc_id


def import_file(pid: int, filename: str, data: bytes, user: str, rep_list: list | None = None) -> list[dict]:
    """Importa un archivo (o el contenido de un ZIP). Devuelve un informe por archivo; nunca lanza por un archivo malo."""
    name = re.sub(r"[^\w.\- ()]", "_", Path(filename).name)[:150] or "archivo"
    low = name.lower()
    reports: list[dict] = rep_list if rep_list is not None else []
    if low.endswith(".zip"):
        try:
            zf = zipfile.ZipFile(BytesIO(data))
        except zipfile.BadZipFile:
            reports.append({"filename": name, "ok": False, "kind": "", "items": [], "error": "ZIP dañado"})
            return reports
        infos = [i for i in zf.infolist() if not i.is_dir() and "__MACOSX" not in i.filename and not Path(i.filename).name.startswith(("~$", "."))]
        if len(infos) > MAX_MEMBERS:
            reports.append({"filename": name, "ok": False, "kind": "", "items": [], "error": f"El ZIP tiene más de {MAX_MEMBERS} archivos"})
            return reports
        infos.sort(key=lambda i: (not i.filename.lower().endswith(".xlsx"), i.filename))  # primero las hojas de cálculo (datos), luego documentos
        for i in infos:
            if not i.filename.lower().endswith(SUPPORTED[:1] + DOC_EXT):
                continue
            if i.file_size > MAX_FILE:
                reports.append({"filename": Path(i.filename).name, "ok": False, "kind": "", "items": [], "error": "Archivo demasiado grande"})
                continue
            import_file(pid, Path(i.filename).name, zf.read(i), user, reports)
        return reports
    rep = {"filename": name, "ok": True, "kind": "Documento", "items": [], "records": 0}
    if not low.endswith(SUPPORTED):
        reports.append({**rep, "ok": False, "kind": "", "error": "Formato no soportado (usa XLSX, DOCX, PDF, TXT, MD o ZIP)"})
        return reports
    code = _code(name)
    doc_id = None
    try:
        with db() as c:
            if low.endswith(".xlsx"):
                rep["records"] = _xlsx(c, pid, name, data, code, rep)
                rep["kind"] = rep.get("kind", "XLSX")
                if rep["records"] == 0:
                    rep["kind"] = "Libro de Excel"
            else:
                if low.endswith(".docx"):
                    import docx

                    d = docx.Document(BytesIO(data))
                    rep["records"] = _tables(c, pid, [[[cell.text for cell in r.cells] for r in t.rows] for t in d.tables], code, rep)
        doc_id = _document(pid, name, data, user, rep)
        if rep["ok"]:
            with db() as c:
                c.execute("DELETE FROM project_templates WHERE project_id=? AND filename=?", (pid, name))
                c.execute("INSERT INTO project_templates(project_id,filename,code,kind,detail,n_records,doc_id,uploaded_by) VALUES (?,?,?,?,?,?,?,?)",
                          (pid, name, code, rep["kind"], "; ".join(rep["items"]), rep["records"], doc_id, user))
    except Exception as e:  # noqa: BLE001 - un archivo malo no debe detener el resto
        rep.update(ok=False, error=f"No se pudo leer el archivo ({type(e).__name__})")
    reports.append(rep)
    return reports


def validate_refs(pid: int) -> list[str]:
    """Integridad de la base: avisa de referencias a controles, riesgos o actividades que no existen en el proyecto."""
    warns: list[str] = []
    with db() as c:
        ctl = {r[0] for r in c.execute("SELECT control_id FROM project_controls WHERE project_id=?", (pid,))}
        recs: dict[str, dict[str, dict]] = {}
        for r in c.execute("SELECT kind,key,data FROM records WHERE project_id=?", (pid,)):
            recs.setdefault(r["kind"], {})[r["key"]] = json.loads(r["data"])
        extras = {r["control_id"]: json.loads(r["extra"]) for r in c.execute("SELECT control_id,extra FROM project_controls WHERE project_id=?", (pid,))}

    def chk(kind: str, key: str, label: str, targets: list[str], pool, what: str):
        miss = [t for t in targets if t not in pool]
        if miss:
            warns.append(f"{label} {key} cita {what} que no existen en el proyecto: {', '.join(miss[:5])}.")

    risks, plans, trts = recs.get("risk", {}), recs.get("plan", {}), recs.get("treatment", {})
    for k, r in risks.items():
        chk("risk", k, "El riesgo", r.get("controls_701", []) + r.get("controls_27001", []), ctl, "controles")
        if r.get("plan_actividad") and plans:
            chk("risk", k, "El riesgo", [r["plan_actividad"]], plans, "actividades del plan")
        if r.get("treatment_id") and trts:
            chk("risk", k, "El riesgo", [r["treatment_id"]], trts, "tratamientos")
        for f in ("propietario",):
            if not r.get(f):
                warns.append(f"El riesgo {k} no tiene propietario del riesgo.")
    for cid, x in extras.items():
        if risks:
            chk("control", cid, "El control", x.get("riesgos", []), risks, "riesgos")
        if plans:
            chk("control", cid, "El control", x.get("plan", []), plans, "actividades del plan")
    for k, p in plans.items():
        chk("plan", k, "La actividad", p.get("controles_ids", []), ctl, "controles")
    return warns[:25]


def finalize(pid: int) -> None:
    catalog.invalidate(pid)
    rag.reset(pid)


def import_many(pid: int, files: list[tuple[str, bytes]], user: str) -> list[dict]:
    reports: list[dict] = []
    for fname, data in files:
        import_file(pid, fname, data, user, reports)
    finalize(pid)
    w = validate_refs(pid)
    if w:
        reports.append({"filename": "Revisión de integridad", "ok": True, "kind": "Avisos", "items": w, "records": 0, "warning": True})
    return reports


def import_bundle(pid: int, bundle: str, user: str) -> list[dict]:
    from .projects import TEMPLATES_DIR

    base = TEMPLATES_DIR / bundle
    manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    files = [(f, (base / f).read_bytes()) for f in manifest["files"] if (base / f).exists()]
    reports = import_many(pid, files, user)
    with db() as c:
        for cid, clauses in manifest.get("clause_links", {}).items():
            upsert_record(c, pid, "clause_link", cid, {"clauses": clauses}, manifest["code"])
    finalize(pid)
    return reports
