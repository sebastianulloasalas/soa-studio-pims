"""Asistente y agente: citas exactas (documento › sección › página/fragmento), tono humano e historial de conversaciones."""
import io

import docx
import pytest


def _docx() -> bytes:
    d = docx.Document()
    d.add_heading("Política de claves", 1)
    d.add_paragraph("Introducción general de la política con suficiente texto para formar un fragmento propio del documento de prueba.")
    d.add_heading("4. Rotación de credenciales", 2)
    d.add_paragraph("Las credenciales privilegiadas del almacén Zafiro se rotan cada noventa días y quedan registradas por el área de infraestructura en el libro de cambios.")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


@pytest.fixture(scope="module")
def doc(client, analyst):
    r = client.post("/api/documents", headers=analyst, files={"file": ("Politica-claves.docx", _docx(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
    assert r.status_code == 200, r.text
    return r.json()


def test_exact_citation_has_document_section_fragment_and_excerpt(client, analyst, doc):
    r = client.post("/api/chat", headers=analyst, json={"message": "¿cada cuánto se rotan las credenciales del almacén Zafiro?", "mode": "rag"}).json()
    s = next(x for x in r["sources"] if x["doc"] == "Politica-claves.docx")
    assert "Rotación de credenciales" in s["section"] and s["frag"] >= 1 and s["doc_id"] == doc["id"]
    assert "noventa días" in s["excerpt"] and "Politica-claves.docx" in s["location"] and "sección" in s["location"]
    assert any(t.lower().startswith("rota") or t.lower().startswith("cred") for t in s["terms"])
    frag = client.get(f"/api/documents/{s['doc_id']}/fragments/{s['ord']}", headers=analyst).json()
    assert "noventa días" in frag["text"] and frag["section"] == s["section"]
    assert "Politica-claves.docx" in r["answer"] and "Rotación de credenciales" in r["answer"] and "[S" in r["answer"]


def test_named_word_summary_uses_only_its_own_passages(client, analyst, doc, monkeypatch):
    from app import llm

    async def generate(system, prompt, **kwargs):
        assert "Introducción general de la política" in prompt and "noventa días" in prompt
        assert "[S2] Politica-claves.docx" in prompt and "Catálogo de controles" not in prompt
        return "Las credenciales se rotan cada noventa días. [S2]"

    monkeypatch.setattr(llm, "configured", lambda: True)
    monkeypatch.setattr(llm, "generate", generate)
    result = client.post("/api/chat", headers=analyst,
                         json={"message": "Resume la plantilla Politica-claves.docx"}).json()
    assert result["answer"] == "Las credenciales se rotan cada noventa días. [S1]"
    assert [s["label"] for s in result["sources"]] == ["S1"]
    assert result["sources"][0]["doc_id"] == doc["id"]
    assert "Rotación de credenciales" in result["sources"][0]["section"]


def test_document_synthesis_reads_several_batches(client, analyst, doc, monkeypatch):
    from app import llm
    from app.services import chat

    async def generate(system, prompt, **kwargs):
        if "notas de evidencia" in system:
            if "Introducción general" in prompt:
                return "Objeto de la política. [S1]"
            assert "noventa días" in prompt
            return "Rotación cada noventa días. [S2]"
        assert "Objeto de la política. [S1]" in prompt
        assert "Rotación cada noventa días. [S2]" in prompt
        return "La política fija una rotación cada noventa días. [S2]"

    monkeypatch.setattr(chat, "DOCUMENT_BATCH_CHARS", 300)
    monkeypatch.setattr(llm, "configured", lambda: True)
    monkeypatch.setattr(llm, "generate", generate)
    result = client.post("/api/chat", headers=analyst, json={"message": "Analiza Politica-claves.docx"}).json()
    assert result["engine"] == "gemini"
    assert result["answer"].endswith("[S1]")
    assert "Rotación de credenciales" in result["sources"][0]["section"]


def test_human_tone_and_followups(client, analyst):
    r = client.post("/api/chat", headers=analyst, json={"message": "Explícame el control 8.13", "mode": "graphrag"}).json()
    assert r["answer"].startswith("Hola, ") and "Te cuento sobre **8.13" in r["answer"] and "Esto es lo más relevante" not in r["answer"]
    assert "En tu SoA" in r["answer"] and "¿Quieres" in r["answer"]
    assert any("8.13" in f for f in r["followups"]) and r["sources"][0]["location"]


def test_sessions_history_persist_and_followup_context(client, analyst, auditor):
    s = client.post("/api/chat/sessions", headers=analyst, json={}).json()
    sid = s["id"]
    a = client.post("/api/chat", headers=analyst, json={"message": "Explícame el control 8.13", "mode": "rag", "session_id": sid}).json()
    assert a["session"]["title"].startswith("Explícame") and a["session"]["n_messages"] == 2
    b = client.post("/api/chat", headers=analyst, json={"message": "¿y qué evidencia necesito?", "mode": "rag", "session_id": sid}).json()
    assert b["contextual"] is True and any(x["control_id"] == "8.13" for x in b["sources"])
    assert not b["answer"].startswith("Hola")  # en un seguimiento ya no se vuelve a saludar
    got = client.get(f"/api/chat/sessions/{sid}", headers=analyst).json()
    assert [m["role"] for m in got["messages"]] == ["user", "bot", "user", "bot"] and got["messages"][1]["res"]["sources"]
    assert any(x["id"] == sid and x["n_messages"] == 4 for x in client.get("/api/chat/sessions", headers=analyst).json())
    # privadas por usuario
    assert client.get(f"/api/chat/sessions/{sid}", headers=auditor).status_code == 404
    assert client.post("/api/chat", headers=auditor, json={"message": "hola mundo", "session_id": sid}).status_code == 404
    assert client.patch(f"/api/chat/sessions/{sid}", headers=analyst, json={"title": "Mi tema"}).json()["title"] == "Mi tema"
    assert client.delete(f"/api/chat/sessions/{sid}", headers=analyst).status_code == 200
    assert client.get(f"/api/chat/sessions/{sid}", headers=analyst).status_code == 404


def test_sessions_are_per_project(client, analyst):
    p = client.post("/api/projects", headers=analyst, json={"name": "Otro chat", "preset": "iso27001"}).json()
    h2 = {**analyst, "X-Project": str(p["id"])}
    s = client.post("/api/chat/sessions", headers=h2, json={"title": "Solo aquí"}).json()
    assert all(x["id"] != s["id"] for x in client.get("/api/chat/sessions", headers=analyst).json())
    assert client.get(f"/api/chat/sessions/{s['id']}", headers=analyst).status_code == 404


def test_agent_human_summary_and_sources(client, analyst, doc):
    r = client.post("/api/agent/run", headers=analyst, json={"goal": "Busca en la normativa la rotación de credenciales Zafiro", "skill": "consulta-normativa"}).json() \
        if False else client.post("/api/agent/run", headers=analyst, json={"goal": "¿Qué es el SoA y qué controles son nuevos en 2022?"}).json()
    assert r["summary"].startswith("Listo") and "**Qué te recomiendo ahora**" in r["summary"] and "Lo más relevante" in r["summary"]
    assert r["sources"] and all(s["location"] and s["excerpt"] for s in r["sources"])
    assert "Fuentes consultadas" in r["report"]
