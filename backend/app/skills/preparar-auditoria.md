---
name: preparar-auditoria
title: "Preparación de auditoría interna"
description: "Deja listo un dominio para auditar: estado, inconsistencias del SoA, brechas principales y preguntas del auditor."
triggers: [auditoría, auditoria, auditar, preparar auditoría, evidencias, certificación, certificacion]
params: {domain: null, limit: 3}
steps:
  - {id: estado, title: Estado del alcance, agent: analista, tool: estado_soa, args: {domain: "{domain}"}}
  - {id: calidad, title: Verificación de consistencia del SoA, agent: auditor, tool: verificar_soa, args: {domain: "{domain}"}}
  - {id: brechas, title: Brechas prioritarias, agent: analista, tool: analizar_brechas, args: {domain: "{domain}", limit: "{limit}"}}
  - {id: auditoria, title: Simulación de auditoría, agent: auditor, tool: simular_auditoria, for_each: "$brechas.ids", args: {control_id: "$item"}}
---
# Skill: Preparar auditoría

**Cuándo se activa:** el usuario pide preparar o ensayar una auditoría (cláusula 9.2) o reunir evidencias.
**Parámetros:** `domain` (organizacional, personas, fisico, tecnologico; vacío = todo el SoA) y `limit` (controles a simular).
