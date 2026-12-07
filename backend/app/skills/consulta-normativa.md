---
name: consulta-normativa
title: "Consulta normativa con citas"
description: "Skill por defecto. Responde una pregunta con RAG/GraphRAG y muestra las cláusulas relacionadas."
triggers: [qué es, que es, cómo, como, explica, qué controles, que controles, diferencia]
params: {}
steps:
  - {id: respuesta, title: Respuesta con fuentes, agent: normativo, tool: consultar_asistente_rag, args: {question: "{goal}"}}
---
# Skill: Consulta normativa

Se usa cuando ningún otro skill coincide con la meta del usuario.
