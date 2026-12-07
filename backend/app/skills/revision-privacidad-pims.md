---
name: revision-privacidad-pims
title: "Revisión de privacidad (puente hacia PIMS)"
description: "Evalúa los controles del SoA que protegen datos personales y prepara las preguntas de auditoría de los más débiles."
triggers: [privacidad, pims, datos personales, pii, 27701, gdpr, 29733, protección de datos, proteccion de datos]
params: {limit: 3}
steps:
  - {id: priv, title: Estado de controles de privacidad, agent: analista, tool: controles_privacidad}
  - {id: clausulas, title: Cláusulas de ISO/IEC 27001 vinculadas, agent: normativo, tool: clausulas_relacionadas, args: {control_ids: "$priv.ids"}}
  - {id: auditoria, title: Preguntas de auditoría para los más débiles, agent: auditor, tool: simular_auditoria, for_each: "$priv.gap_ids", args: {control_id: "$item"}}
  - {id: marco, title: Fundamento normativo, agent: normativo, tool: buscar_normativa, args: {query: "privacidad datos personales protección", k: 3}}
---
# Skill: Revisión de privacidad

**Cuándo se activa:** el usuario menciona privacidad, PIMS, datos personales, 27701, GDPR o Ley 29733.

**Qué hace:** (1) mide la madurez de los 15 controles del Anexo A que sostienen la protección de datos personales,
(2) los vincula con las cláusulas 4–10, (3) simula la auditoría de los tres más débiles y (4) recupera el fundamento.

**Límite:** cubre la parte de seguridad de la información de la privacidad. Los requisitos específicos de ISO/IEC 27701
(consentimiento, derechos de los titulares, registro de tratamientos) se evalúan en documentos subidos, no en el SoA.
