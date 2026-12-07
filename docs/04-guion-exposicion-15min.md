# Guion de exposición (15 minutos) — «SoA Studio: agente para el SGSI/PIMS»

## Antes de entrar (10 min antes)
- Backend y frontend arriba; inicia sesión con **analista** en una pestaña y deja **auditor** listo en ventana privada.
- Abre la pantalla **Agente** y haz una ejecución de prueba (calienta el índice).
- Ten abiertos `docs/diagramas/arquitectura.png` y `02-clausulas-y-controles.md`.
- Plan B si falla la red/PC: capturas de pantalla de las 3 demos y el link público.

## Minuto a minuto
| Min | Qué haces | Qué dices (idea central) |
|---|---|---|
| 0–1 | Portada | «Construimos un sistema de agentes que apoya la gestión del SGSI y su puente a privacidad (PIMS): no solo responde, **planifica, ejecuta pasos con herramientas y deja trazabilidad**.» |
| 1–3 | Diagrama de arquitectura (izq→der) | Frontend → API segura → **capa agéntica** (orquestador, skills, 4 agentes, herramientas) → datos. «Gemini es opcional: sin clave todo sigue funcionando.» |
| 3–5 | Pantalla Agente, bloque «Diseño del agente» | Por agente: **objetivo, datos, contexto, herramientas**. «Cada agente solo puede usar sus herramientas (mínimo privilegio).» |
| 5–8 | **Demo 1**: «Revisa la privacidad de datos personales (PIMS)» | Muestra: skill activado por disparadores → 6 pasos con agente y milisegundos → abre un paso (preguntas del auditor). «El skill es un archivo .md: activación, parámetros y pasos.» |
| 8–11 | **Demo 2**: «Haz el cierre de ciclo completo» como analista; luego lo mismo como **auditor** | «Un skill compone otros skills (orquestación). El último paso guarda una versión: con rol auditor sale ⛔ denegado y el flujo continúa.» Muestra Versiones para probar la escritura. |
| 11–12 | Asistente (chat) con una pregunta, p. ej. «¿Qué controles mitigan ransomware?» y Grafo | Respuesta con citas [S1] y subgrafo (GraphRAG). |
| 12–14 | Documento de cláusulas y controles | Cubre 6.1.3, 7.5, 9.1, 9.2; puente a privacidad con 5.34 y 14 controles más. **Di lo que no cubre** (27701 específico). |
| 14–15 | Cierre | Resultados: 4 agentes, 10 herramientas, 6 skills, 25 pruebas. Trabajo futuro: registro de riesgos, controles de 27701, más skills. |

## Preguntas probables
- **¿Esto es realmente un agente?** Tiene meta, plan (skill), herramientas, ejecución multi-paso, manejo de errores y permisos. La elección del skill es por disparadores (más predecible) y opcionalmente validada por un LLM.
- **¿Qué hace la IA?** RAG/GraphRAG con citas, resumen ejecutivo y preguntas de auditoría con Gemini; sin clave usa plantillas y modo extractivo.
- **¿Por qué ISO 27001 si el curso es PIMS?** 27701:2025 comparte la estructura 4–10 con 27001; el SGSI es la base y el skill de privacidad es el puente. Lo específico de 27701 es trabajo futuro.
- **¿Seguridad del agente?** Mínimo privilegio, rol requerido para escribir, texto del usuario tratado como dato (prueba de inyección), límite de peticiones, traza de cada paso.
- **¿Qué pasa si un paso falla?** Queda como error en la traza y el flujo continúa.
- **¿Dónde está el skill?** `backend/app/skills/*.md`; los agentes en `agents/registry.py`; el orquestador en `agents/orchestrator.py`.
