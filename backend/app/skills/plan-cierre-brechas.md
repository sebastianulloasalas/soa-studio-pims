---
name: plan-cierre-brechas
title: "Plan de cierre de brechas"
description: "Prioriza las brechas, explica por qué importan (grafo) y a qué cláusulas aportan evidencia."
triggers: [brechas, plan, priorizar, cierre, tratamiento, mejorar, acciones]
params: {domain: null, limit: 5}
steps:
  - {id: estado, title: Punto de partida, agent: analista, tool: estado_soa, args: {domain: "{domain}"}}
  - {id: brechas, title: Brechas ordenadas por impacto, agent: analista, tool: analizar_brechas, args: {domain: "{domain}", limit: "{limit}"}}
  - {id: grafo, title: Por qué importan (amenazas y activos), agent: normativo, tool: consultar_grafo, for_each: "$brechas.ids", args: {control_id: "$item"}}
  - {id: clausulas, title: Cláusulas a las que aportan evidencia, agent: normativo, tool: clausulas_relacionadas, args: {control_ids: "$brechas.ids"}}
---
# Skill: Plan de cierre de brechas

**Cuándo se activa:** el usuario pide priorizar, planificar o cerrar brechas.
**Salida:** lista ordenada con acción recomendada por nivel de madurez, riesgos relacionados y cláusulas 6.1 / 9.x / 10.2 afectadas.
