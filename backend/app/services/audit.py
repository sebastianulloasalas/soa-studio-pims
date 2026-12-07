"""Simulador de auditoría: preguntas tipo auditor, checklist de evidencias y hallazgo probable."""
import json

from .. import llm
from .. import project
from ..catalog import BY_ID
from . import soa

EVIDENCE = {
    "organizacional": ["Documento (política/procedimiento) aprobado y vigente", "Acta de revisión o aprobación por la dirección",
                       "Registro de responsables y roles asignados", "Registros de ejecución del último periodo"],
    "personas": ["Registros de asistencia o capacitación", "Contratos o acuerdos firmados con cláusulas de seguridad",
                 "Resultados de evaluaciones o verificaciones", "Procedimiento de RR. HH. documentado"],
    "fisico": ["Bitácora de accesos físicos o de visitantes", "Fotografías o planos de las instalaciones", "Contrato o informe del proveedor de vigilancia/mantenimiento",
               "Registro de inspecciones recientes"],
    "tecnologico": ["Capturas de configuración del sistema", "Reporte de la última prueba, escaneo o restauración", "Registros (logs) del último trimestre",
                    "Procedimiento técnico documentado"],
}


def finding(m: int, target: int) -> str:
    if m <= 1:
        return "No conformidad mayor probable: el control no existe o está solo declarado."
    if m == 2:
        return "No conformidad menor u observación: el control se aplica de forma informal."
    if m == 3:
        return "Oportunidad de mejora: el control está definido pero faltan métricas y evidencias recientes."
    return "Conforme: mantener evidencias y revisiones periódicas." if m >= target else "Conforme con observación menor frente al objetivo declarado."


def _fallback(c: dict, row: dict) -> dict:
    n = c["name"].lower()
    qs = [f"¿Cómo demuestra la organización que «{n}» está implementado y se revisa periódicamente?",
          "Muéstreme la evidencia de la última revisión o prueba de este control.",
          "¿Quién es el responsable y qué indicadores usa para medir su eficacia?",
          "¿Qué riesgos del tratamiento de riesgos justifican la aplicabilidad de este control en el SoA?",
          "¿Qué ocurrió la última vez que este control falló o se detectó una desviación?"]
    if row["maturity"] <= 2:
        qs.append("Declara una madurez baja: ¿cuál es el plan de mejora, con fechas y responsables?")
    ev = list(EVIDENCE.get(c.get("family") or c["domain"], EVIDENCE["organizacional"]))
    x = c.get("extra") or {}
    if x.get("riesgos"):  # datos de la plantilla del proyecto: riesgos vinculados y documento que desarrolla el control
        qs.insert(3, f"El SoA vincula este control con los riesgos {', '.join(x['riesgos'])}: ¿qué evidencia demuestra que el riesgo se redujo?")
    if x.get("documento"):
        ev.insert(0, f"Documento aprobado y vigente: {x['documento']}")
    if x.get("plan"):
        ev.append(f"Avance de las actividades del plan {', '.join(x['plan'])}")
    return {"questions": qs, "evidence": ev}


async def generate(control_id: str) -> dict:
    c = BY_ID[control_id]
    row = next(r for r in soa.rows() if r["id"] == control_id)
    base = _fallback(c, row)
    engine = "plantilla"
    if llm.configured():
        prompt = (f"Control {c['id']} {c['name']}. Resumen: {c['summary']} Madurez declarada: {row['maturity']}/5. "
                  'Devuelve JSON {"questions":[5 preguntas que haría un auditor del marco del proyecto, en español],'
                  '"evidence":[4 a 6 evidencias concretas que debería mostrar el auditado]}. Sin texto adicional.')
        txt = await llm.generate(f"Eres un auditor líder de {project.get()['framework']}. Responde solo JSON válido.", prompt, 700, json_mode=True)
        try:
            data = json.loads((txt or "").strip().removeprefix("```json").removesuffix("```"))
            if data.get("questions") and data.get("evidence"):
                base = {"questions": [str(q)[:300] for q in data["questions"]][:7], "evidence": [str(e)[:200] for e in data["evidence"]][:8]}
                engine = "gemini"
        except Exception:  # noqa: BLE001
            pass
    return {"control": {"id": c["id"], "name": c["name"], "domain_label": c["domain_label"]}, "maturity": row["maturity"],
            "target": row["target"], "finding": finding(row["maturity"], row["target"]), "engine": engine, **base}
