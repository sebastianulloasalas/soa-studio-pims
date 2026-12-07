"""Proyectos: cada uno con su base de datos de plantillas; el resto de secciones se ajusta sin cambiar su funcionalidad."""
import io
import sqlite3
import zipfile
from pathlib import Path

import pytest
from openpyxl import Workbook

TPL = Path(__file__).resolve().parent.parent / "app" / "templates" / "pims_unsa"


@pytest.fixture(scope="module")
def pims(client, admin):
    r = client.post("/api/projects", headers=admin, json={"name": "PIMS UNSA", "preset": "pims_unsa"})
    assert r.status_code == 200, r.text
    return r.json()


def H(admin, p):
    return {**admin, "X-Project": str(p["id"])}


def test_default_project_and_presets(client, admin):
    d = client.get("/api/projects", headers=admin).json()
    assert d["projects"][0]["id"] == 1 and d["projects"][0]["counts"]["controls"] == 93
    assert {"iso27001", "blank", "pims_unsa"} <= {p["id"] for p in d["presets"]}


def test_pims_preset_loads_template_database(pims):
    c = pims["counts"]
    assert c["controls"] == 93 + 78 and c["treatment"] == 16 and c["risk"] == 32 and c["requirement"] == 33 and c["plan"] == 21
    assert c["documents"] == 18 and c["templates"] == 18 and pims["framework"].startswith("ISO/IEC 27701")


def test_soa_adjusts_to_project_and_is_isolated(client, admin, analyst, pims):
    rows = client.get("/api/soa", headers=H(admin, pims)).json()["rows"]
    a = {r["id"]: r for r in rows}
    assert len(rows) == 171 and sum(1 for r in rows if r["id"].startswith("A.") and r["applicable"]) == 59
    assert a["A.1.3.11"]["applicable"] is False and "automatizad" in a["A.1.3.11"]["justification"]
    assert a["A.3.24"]["maturity"] == 0 and a["A.3.24"]["target"] == 4 and a["A.3.24"]["extra"]["riesgos"] == ["R01", "R18", "R28"]
    assert client.get("/api/soa", headers=admin).json()["rows"].__len__() == 93  # el proyecto base no cambia
    up = client.put("/api/soa/A.3.24", headers=H(analyst, pims), json={"maturity": 3})
    assert up.status_code == 200
    base = {r["id"]: r for r in client.get("/api/soa", headers=admin).json()["rows"]}
    assert "A.3.24" not in base and base["8.13"]["maturity"] != 99
    assert client.put("/api/soa/A.3.24", headers=admin, json={"maturity": 1}).status_code == 404  # no existe en el proyecto base


def test_dashboard_gaps_heatmap_domains(client, admin, pims):
    d = client.get("/api/dashboard", headers=H(admin, pims)).json()
    assert d["total"] == 171 and {x["key"] for x in d["domains"]} >= {"a1", "a2", "a3", "organizacional"}
    g = client.get("/api/gaps", headers=H(admin, pims)).json()
    assert any(x["id"].startswith("A.") for x in g) and any("PL-" in x["action"] for x in g)


def test_graph_uses_project_risks(client, admin, pims):
    g = client.get("/api/graph", headers=H(admin, pims)).json()
    types = {n["type"] for n in g["nodes"]}
    assert "riesgo" in types and any(n["id"] == "R01" for n in g["nodes"]) and not any(n["id"].startswith("RS-") for n in g["nodes"])
    c = client.get("/api/controls/A.3.24", headers=H(admin, pims)).json()
    assert any(n["id"] == "R01" for n in c["neighbors"]) and c["extra"]["plan"]


def test_chat_and_audit_use_project_data(client, admin, pims):
    r = client.post("/api/chat", headers=H(admin, pims), json={"message": "explícame el control A.3.24", "mode": "graphrag"}).json()
    assert r["sources"][0]["control_id"] == "A.3.24"
    r2 = client.post("/api/chat", headers=H(admin, pims), json={"message": "base legal de la gestión académica de estudiantes", "mode": "rag"}).json()
    assert any("T01" in s["title"] or "PIMS" in s["ref"] for s in r2["sources"])
    a = client.post("/api/audit", headers=H(admin, pims), json={"control_id": "A.3.24"}).json()
    assert any("R01" in q for q in a["questions"]) and any("PL-" in e for e in a["evidence"])


def test_compare_only_27001_controls(client, admin, pims):
    assert client.get("/api/compare/versions", headers=H(admin, pims)).json()["summary"]["controls2022"] == 93


def test_records_and_exports(client, admin, pims):
    r = client.get(f"/api/projects/{pims['id']}/records?kind=risk", headers=admin).json()
    assert len(r["rows"]) == 32 and r["rows"][0]["key"] == "R01" and r["rows"][0]["controls_701"].startswith("A.3.24")
    d = client.get(f"/api/projects/{pims['id']}", headers=admin).json()
    assert len(d["templates"]) == 18 and any(k["kind"] == "treatment" for k in d["kinds"])
    x = client.get("/api/export/soa.xlsx", headers=H(admin, pims))
    assert x.status_code == 200 and "PIMS-UNSA" in x.headers["content-disposition"]


def test_versions_and_evidence_per_project(client, admin, analyst, pims):
    n0 = len(client.get("/api/soa-versions", headers=H(admin, pims)).json())
    client.post("/api/soa-versions", headers=H(analyst, pims), json={"label": "Base PIMS"})
    assert len(client.get("/api/soa-versions", headers=H(admin, pims)).json()) == n0 + 1
    assert all(v["label"] != "Base PIMS" for v in client.get("/api/soa-versions", headers=admin).json())
    ev = client.get("/api/soa/A.1.3.4/evidence", headers=H(admin, pims)).json()
    assert ev and "Política de Privacidad" in ev[0]["title"]


def test_documents_scoped_and_websocket(client, admin, pims):
    docs = client.get("/api/documents", headers=H(admin, pims)).json()
    assert len(docs) == 18 and all(d["source"] == "plantilla" for d in docs)
    assert sum(d["kind"] == "xlsx" for d in docs) == 4
    assert client.get("/api/documents", headers=admin).json().__len__() <= 1 or all(d["source"] != "plantilla" for d in client.get("/api/documents", headers=admin).json())
    token = admin["Authorization"].split()[1]
    with client.websocket_connect(f"/ws/chat?token={token}&project={pims['id']}") as ws:
        ws.send_json({"message": "A.3.24 copias de seguridad", "mode": "graphrag"})
        while True:
            m = ws.receive_json()
            if m["type"] == "done":
                break
    assert any(s["control_id"] == "A.3.24" for s in m["payload"]["sources"])
    with client.websocket_connect(f"/ws/chat?token={token}&project={pims['id']}") as ws:
        ws.send_json({"message": "que me puedes decir del documento PIMS-SOA-001", "mode": "graphrag"})
        while (message := ws.receive_json())["type"] in ("status", "chunk"):
            pass
        assert message["type"] == "done", message
        result = message["payload"]
        assert result["answer"].startswith("**PIMS-SOA-001** documenta qué controles")
        assert "78 controles: 59 aplicables y 19 no aplicables" in result["answer"]
        assert "A.2 Encargado (0 de 18 aplicables)" in result["answer"]
        assert "Conclusión" in result["answer"] and "no actúa como encargada" in result["answer"]
        assert all(s["doc"].startswith("PIMS-SOA-001") for s in result["sources"])
        assert not result["related_controls"] and not result["graph"]["nodes"]


def test_import_custom_templates_zip_into_blank_project(client, admin, analyst, auditor):
    p = client.post("/api/projects", headers=analyst, json={"name": "Mi proyecto", "preset": "blank"}).json()
    assert p["counts"]["controls"] == 0
    wb = Workbook()
    ws = wb.active
    ws.title = "SoA"
    ws.append(["control_id", "Tabla", "Título del control", "applicable (Sí/No)", "justification", "responsible", "maturity (0-5)", "target (0-5)"])
    ws.append(["X.1", "X Propio", "Control propio uno", "Sí", "Necesario", "Gerencia", 2, 4])
    ws.append(["X.2", "X Propio", "Control propio dos", "No", "No aplica por alcance", "", 0, 0])
    buf = io.BytesIO()
    wb.save(buf)
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as z:
        z.writestr("carpeta/mi-soa.xlsx", buf.getvalue())
        z.writestr("carpeta/politica.txt", "Política propia: la clave Zafiro se rota cada 90 días por el equipo.\n\n" * 3)
        z.writestr("carpeta/virus.exe", b"MZ")
    r = client.post(f"/api/projects/{p['id']}/templates", headers=analyst, files=[("files", ("lote.zip", zbuf.getvalue(), "application/zip"))])
    assert r.status_code == 200 and r.json()["ok"] == 2
    rows = client.get("/api/soa", headers={**analyst, "X-Project": str(p["id"])}).json()["rows"]
    assert [x["id"] for x in rows] == ["X.1", "X.2"] and rows[0]["maturity"] == 2 and rows[1]["applicable"] is False
    d = client.get("/api/dashboard", headers={**analyst, "X-Project": str(p["id"])}).json()
    assert d["total"] == 2 and d["domains"][0]["label"] == "X Propio"
    bad = client.post(f"/api/projects/{p['id']}/templates", headers=analyst, files=[("files", ("x.xlsx", b"no es xlsx", "application/octet-stream"))]).json()
    assert bad["failed"] == 1
    assert client.post(f"/api/projects/{p['id']}/templates", headers=auditor, files=[("files", ("a.txt", b"hola", "text/plain"))]).status_code == 403
    assert client.post("/api/projects", headers=auditor, json={"name": "No", "preset": "blank"}).status_code == 403
    assert client.get("/api/soa", headers={**analyst, "X-Project": "9999"}).status_code == 404
    assert client.delete(f"/api/projects/{p['id']}", headers=analyst).status_code == 403
    assert client.delete(f"/api/projects/{p['id']}", headers=admin).status_code == 200


def test_legacy_database_migrates_to_project_1(tmp_path, monkeypatch):
    path = tmp_path / "legacy.db"
    c = sqlite3.connect(path)
    c.executescript("""CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT, name TEXT, password_hash TEXT, role TEXT, created_at TEXT);
    CREATE TABLE soa(control_id TEXT PRIMARY KEY, applicable INTEGER, justification TEXT, responsible TEXT, maturity INTEGER, target INTEGER, updated_at TEXT, updated_by TEXT);
    CREATE TABLE evidence(id INTEGER PRIMARY KEY, control_id TEXT, title TEXT, url TEXT, note TEXT, created_by TEXT, created_at TEXT);
    CREATE TABLE snapshots(id INTEGER PRIMARY KEY, label TEXT, created_by TEXT, created_at TEXT, data TEXT);
    CREATE TABLE documents(id INTEGER PRIMARY KEY, name TEXT, kind TEXT, uploaded_by TEXT, created_at TEXT, n_chunks INTEGER);
    CREATE TABLE doc_chunks(id INTEGER PRIMARY KEY, doc_id INTEGER, ord INTEGER, page INTEGER, text TEXT);
    INSERT INTO soa VALUES ('8.13',1,'ok','TI',3,4,NULL,NULL);
    INSERT INTO evidence VALUES (1,'8.13','Informe','','','x','2026-01-01');""")
    c.commit()
    c.close()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr("app.config.Settings.db_path", property(lambda self: str(path)))
    from app import catalog
    from app.db import db, init_db

    init_db()
    catalog.invalidate()
    with db() as conn:
        assert conn.execute("SELECT maturity FROM soa WHERE project_id=1 AND control_id='8.13'").fetchone()[0] == 3
        assert conn.execute("SELECT COUNT(*) FROM project_controls WHERE project_id=1").fetchone()[0] == 93
        assert conn.execute("SELECT project_id FROM evidence").fetchone()[0] == 1


def test_agent_runs_on_project(client, analyst, pims):
    r = client.post("/api/agent/run", headers=H(analyst, pims), json={"goal": "revisión de privacidad del PIMS", "skill": "revision-privacidad-pims"}).json()
    steps = {t["step"]: t for t in r["trace"]}
    assert r["skill"] == "revision-privacidad-pims" and any("A.1." in t["summary"] for t in r["trace"])
    assert all(t["status"] in ("ok", "omitido", "denegado") for t in r["trace"]), [t for t in r["trace"] if t["status"] == "error"]


def test_structured_answer_crosses_tables_with_exact_provenance(client, analyst, pims):
    h = H(analyst, pims)
    r = client.post("/api/chat", headers=h, json={"message": "Que control se aplica para mitigar el riesgo 24 y quien es el responsable", "mode": "graphrag"}).json()
    a = r["answer"]
    assert r["engine"] == "structured" and r["entities"] == [["risk", "R24"]]
    for cid in ("A.1.2.9", "A.1.2.2", "A.1.2.3", "A.1.5.3", "5.9", "5.31", "5.34"):
        assert f"**{cid}**" in a
    assert "Oficial de Datos Personales" in a and "PL-03" in a and "según" in a.lower() and "Por qué" in a
    locs = {s["location"] for s in r["sources"]}
    assert any("PIMS-RSK-AP2" in x and "fila 27" in x for x in locs) and any("PIMS-SOA-001" in x and "fila 4" in x for x in locs)
    assert all(s["excerpt"] and s["doc"] for s in r["sources"])
    assert all(f"[S{i}]" in a for i in range(1, 4))


def test_chat_answers_the_reported_questions_in_one_session(client, analyst, pims):
    headers = H(analyst, pims)
    session = client.post("/api/chat/sessions", headers=headers, json={}).json()["id"]

    def ask(question):
        response = client.post("/api/chat", headers=headers, json={"message": question, "session_id": session})
        assert response.status_code == 200, response.text
        return response.json()

    risk = ask("En elpims de la unsa quienes el responsable de tratar el riesgo 24")
    assert risk["answer"].startswith("**Dueños de proceso + Oficial de Datos Personales**")
    assert "PL-03" in risk["answer"] and "R24" in risk["answer"]
    assert any("PIMS-RSK-PLN" in source["doc"] and f"[{source['label']}]" in risk["answer"].splitlines()[0]
               for source in risk["sources"])
    for question in ("Que me p0uedes decir de la declaracin de aplicabilidad de este proyecto?",
                     "que me puedes decir de la plantilla PIMS-SOA-001"):
        summary = ask(question)
        assert "78 controles: 59 aplicables y 19 no aplicables" in summary["answer"]
        assert all(s["doc"].startswith("PIMS-SOA-001") for s in summary["sources"])
        assert not summary["related_controls"]
    missing = ask("Resume la plantilla PIMS-FAL-999")
    assert "No encontré" in missing["answer"] and not missing["sources"]


def test_unstructured_excel_is_searchable_by_filename(client, analyst, pims):
    from io import BytesIO
    from openpyxl import Workbook

    book = Workbook()
    book.active.title = "Operaciones"
    book.active.append(["Equipo", "Frecuencia de revisión"])
    book.active.append(["Servidor Rubí", "Cada 45 días"])
    book.create_sheet("Contactos").append(["Contacto de soporte", "Mesa de Ayuda"])
    data = BytesIO()
    book.save(data)
    headers = H(analyst, pims)
    response = client.post(f"/api/projects/{pims['id']}/templates", headers=headers,
                           files={"files": ("Inventario-Rubi.xlsx", data.getvalue())})
    assert response.status_code == 200 and response.json()["ok"] == 1
    result = client.post("/api/chat", headers=headers,
                         json={"message": "¿Con qué frecuencia revisan el servidor en Inventario-Rubi.xlsx?"}).json()
    assert "Cada 45 días" in result["answer"]
    assert all(s["doc"] == "Inventario-Rubi.xlsx" for s in result["sources"])
    assert "Operaciones" in result["sources"][0]["section"] and result["sources"][0]["doc_id"]


def test_project_inventory_and_cross_document_explanation(client, analyst, pims):
    headers = H(analyst, pims)
    session = client.post("/api/chat/sessions", headers=headers, json={}).json()["id"]
    token = analyst["Authorization"].split()[1]

    def ask(question):
        with client.websocket_connect(f"/ws/chat?token={token}&project={pims['id']}") as ws:
            ws.send_json({"message": question, "session_id": session})
            while (message := ws.receive_json())["type"] in ("status", "chunk"):
                pass
            assert message["type"] == "done", message
            return message["payload"]

    no_case = ask("De ese mismo caso, ¿qué medida tiene evidencia registrada y qué queda pendiente de verificar?")
    assert "no tengo un caso identificado" in no_case["answer"] and not no_case["sources"]

    inventory = ask("Cuales son las plantillas usadas para tu base de datos")
    templates = client.get(f"/api/projects/{pims['id']}", headers=headers).json()["templates"]
    assert f"{len(templates)} plantillas importadas" in inventory["answer"]
    assert {source["doc"] for source in inventory["sources"]} == {t["filename"] for t in templates}
    assert not inventory["related_controls"]

    overview = ask("¿Y cómo se relacionan entre sí?")
    assert overview["contextual"]
    assert all(code in overview["answer"] for code in ("PIMS-ROP-001", "PIMS-RSK-AP1", "PIMS-RSK-AP2",
                                                      "PIMS-RSK-PLN", "PIMS-SOA-001"))
    assert "asigna esa actividad" in overview["answer"]
    traced = ask("Sigue un caso desde el inventario de tratamientos hasta el riesgo, la medida, el plan y el SoA. Cita cada paso.")
    assert traced["engine"] == "structured"
    assert len(traced["sources"]) == 5 and len({source["doc"] for source in traced["sources"]}) == 5
    assert all(f"[S{i}]" in traced["answer"] for i in range(1, 6))
    assert "**Medida prevista.**" in traced["answer"]
    case = traced["case"]
    assert case == {"risk": "R01", "plan": "PL-11", "treatment": "T01", "control": "A.3.24"}
    evidence = ask("De ese mismo caso, ¿qué medida tiene evidencia registrada y qué queda pendiente de verificar?")
    assert evidence["contextual"] and evidence["case"] == case
    assert all(key in evidence["answer"] for key in ("R01", "PL-11", "A.3.24", "restauración"))
    assert "Pendiente de verificar" in evidence["answer"] and "R24" not in evidence["answer"]
    assert not evidence["related_controls"]
    specified = ask("Sigue el caso R24 desde el inventario de tratamientos hasta el riesgo, la medida, el plan y el SoA.")
    assert specified["case"]["risk"] == "R24" and specified["case"]["plan"] == "PL-03"

    field = ask("segun el PIMS-SOA-001 quienes son los responsible de manejar el control con id A.1.2.2")
    assert "Oficial de Datos Personales + dueños de proceso" in field["answer"]
    assert len(field["sources"]) == 1 and "fila 4" in field["sources"][0]["location"]
    assert field["sources"][0]["doc"].startswith("PIMS-SOA-001")
    update = client.put("/api/soa/A.1.2.2", headers=headers, json={"responsible": "Responsable vigente de prueba"})
    assert update.status_code == 200, update.text
    try:
        origin = ask("Según el PIMS-SOA-001, ¿quién es el responsable de A.1.2.2?")
        assert "Oficial de Datos Personales + dueños de proceso" in origin["answer"]
        assert "Responsable vigente de prueba" not in origin["answer"]
    finally:
        client.put("/api/soa/A.1.2.2", headers=headers,
                   json={"responsible": "Oficial de Datos Personales + dueños de proceso"})

    owners = ask("¿Quién ejecuta el tratamiento del riesgo 24 y quién figura como propietario del riesgo?")
    assert "Dueños de proceso + Oficial de Datos Personales" in owners["answer"]
    assert "propietario del riesgo **R24** es **Oficial de Datos Personales**" in owners["answer"]
    assert {s["doc"].split("_")[0] for s in owners["sources"]} == {"PIMS-RSK-AP1", "PIMS-RSK-PLN"}

    risks = ask("de que tratan los riesgos R04, R24, R25.")
    assert len(risks["answer"].splitlines()) == 3
    assert all(f"**{risk}**" in risks["answer"] for risk in ("R04", "R24", "R25"))
    assert all(s["doc"].startswith("PIMS-RSK-AP1") for s in risks["sources"])

    ap1 = ask("Que me puedes decir de PIMS-RSK-AP1")
    assert "32 riesgos" in ap1["answer"] and "probabilidad" in ap1["answer"]
    assert "PIMS-RSK-AP2" in ap1["answer"] and "Fila 1:" not in ap1["answer"]

    compare = ask("¿Cómo se relacionan PIMS-RSK-AP1 y PIMS-RSK-AP2?")
    assert "opción" in compare["answer"]
    assert compare["answer"].startswith("**PIMS-RSK-AP1** identifica y prioriza")
    assert "**PIMS-RSK-AP2** registra las medidas" in compare["answer"]
    assert {s["doc"].split("_")[0] for s in compare["sources"]} == {"PIMS-RSK-AP1", "PIMS-RSK-AP2"}

    other = client.post("/api/chat", headers=analyst,
                        json={"message": "Cuales son las plantillas usadas para tu base de datos"}).json()
    assert not other["sources"] and "no tiene plantillas" in other["answer"]


def test_followup_keeps_entity_and_unknown_entity_is_honest(client, analyst, pims):
    h = H(analyst, pims)
    s = client.post("/api/chat/sessions", headers=h, json={}).json()["id"]
    client.post("/api/chat", headers=h, json={"message": "¿Quién es el responsable del riesgo 24?", "session_id": s})
    b = client.post("/api/chat", headers=h, json={"message": "¿y en qué plazo se hace?", "session_id": s}).json()
    assert b["entities"] == [["risk", "R24"]] and "PL-03" in b["answer"] and "15-12-2026" in b["answer"]
    n = client.post("/api/chat", headers=h, json={"message": "háblame del riesgo 99"}).json()
    assert "No encontré" in n["answer"] and "R01–R32" in n["answer"]


def test_control_and_treatment_questions(client, analyst, pims):
    h = H(analyst, pims)
    c = client.post("/api/chat", headers=h, json={"message": "¿Quién es el responsable del control A.1.2.2?"}).json()["answer"]
    assert "Oficial de Datos Personales + dueños de proceso" in c and "R04" in c and "R24" in c and "Necesario" in c
    t = client.post("/api/chat", headers=h, json={"message": "¿Cuál es la base legal del tratamiento 3?"}).json()
    assert "Consentimiento" in t["answer"] and "PIMS-ROP-001" in t["sources"][0]["doc"]
    n = client.post("/api/chat", headers=h, json={"message": "¿quién es el responsable de la gestión académica de estudiantes?"}).json()
    assert n["entities"] and n["entities"][0] == ["treatment", "T01"]
