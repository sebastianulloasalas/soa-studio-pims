---
name: cierre-de-ciclo
title: "Cierre de ciclo (flujo completo)"
description: "Orquesta varios skills en cadena — calidad, preparación de auditoría, plan de brechas — y guarda una versión del SoA."
triggers: [cierre de ciclo, ciclo completo, flujo completo, revisión completa, revision completa, todo el sgsi]
params: {domain: null, limit: 3}
steps:
  - {id: calidad, title: Skill control-calidad-soa, skill: control-calidad-soa}
  - {id: auditoria, title: Skill preparar-auditoria, skill: preparar-auditoria}
  - {id: plan, title: Skill plan-cierre-brechas, skill: plan-cierre-brechas}
  - {id: version, title: Constancia del ciclo, agent: archivista, tool: guardar_version, args: {label: "Cierre de ciclo (agente)"}}
---
# Skill: Cierre de ciclo

Ejemplo de **orquestación**: un skill que compone otros skills y termina con la única acción de escritura (guardar versión).
Con rol auditor el último paso queda «denegado» y el informe se entrega igual.
