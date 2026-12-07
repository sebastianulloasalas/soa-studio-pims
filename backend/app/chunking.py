"""Texto de recuperación de los registros de plantilla (tratamientos, riesgos, requisitos, plan…)."""


def _j(v) -> str:
    return ", ".join(v) if isinstance(v, list) else str(v)


def record_text(kind: str, key: str, d: dict) -> tuple[str, str]:
    name = d.get("name") or d.get("treatment") or key
    if kind == "treatment":
        f = [("Unidad", "unidad"), ("Bancos de datos", "bancos"), ("Finalidades", "finalidades"), ("Titulares", "titulares"), ("Datos", "datos"),
             ("Sensibles", "sensibles"), ("Menores", "menores"), ("Base legal", "base_legal"), ("Destinatarios", "destinatarios"),
             ("Sistemas", "sistemas"), ("Conservación", "conservacion"), ("Controles clave", "controles"), ("Evaluación de impacto", "eipd")]
        return f"{key} {name}", f"Tratamiento de datos personales {key} {name}. " + " ".join(f"{a}: {_j(d[b])}." for a, b in f if d.get(b))
    if kind == "risk":
        f = [("Tratamiento", "treatment"), ("Activo", "activo"), ("Amenaza", "amenaza"), ("Vulnerabilidad", "vulnerabilidad"), ("Propietario", "propietario"),
             ("Nivel de riesgo", "nivel"), ("Opción de tratamiento", "opcion"), ("Controles 27701", "controls_701"), ("Controles 27001:2022", "controls_27001"),
             ("Medios de implementación", "medios"), ("Actividad del plan", "plan_actividad"), ("Riesgo residual", "nivel_residual"),
             ("Controles existentes", "controles_existentes")]
        return f"Riesgo {key} {name}", f"Riesgo {key}. " + " ".join(f"{a}: {_j(d[b])}." for a, b in f if d.get(b))
    if kind == "requirement":
        f = [("Documento", "documento"), ("Controles", "controles"), ("Responsable", "responsable"), ("Plazos", "plazos"), ("Partes interesadas", "partes"), ("Verificación", "estado")]
        return f"Requisito {key}", f"Requisito legal o normativo {key}: {name}. " + " ".join(f"{a}: {_j(d[b])}." for a, b in f if d.get(b))
    if kind == "plan":
        f = [("Riesgos y controles", "riesgos_controles"), ("Recursos", "recursos"), ("Responsable", "responsable"), ("Plazos", "plazos"), ("Capacitación", "capacitacion"),
             ("Evaluación", "metodo"), ("Estado", "estado")]
        return f"Plan {key}", f"Actividad del plan de tratamiento {key}: {name}. " + " ".join(f"{a}: {_j(d[b])}." for a, b in f if d.get(b))
    return f"{key} {name}", " ".join(f"{k}: {_j(v)}." for k, v in d.items())
