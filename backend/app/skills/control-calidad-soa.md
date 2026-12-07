---
name: control-calidad-soa
title: "Control de calidad del SoA"
description: "Detecta justificaciones, responsables y evidencias faltantes antes de una revisión."
triggers: [calidad, consistencia, revisar soa, validar soa, justificaciones, inconsistencias]
params: {domain: null}
steps:
  - {id: calidad, title: Verificación de consistencia, agent: auditor, tool: verificar_soa, args: {domain: "{domain}"}}
---
# Skill: Control de calidad del SoA

Aplica las reglas que un auditor revisa primero: exclusiones sin justificar (6.1.3), controles sin responsable (5.3 y 5.2) y madurez alta sin evidencia (9.2).
