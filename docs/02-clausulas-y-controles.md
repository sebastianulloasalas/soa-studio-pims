# Cláusulas y controles de la norma que atiende el sistema

**Norma base implementada:** ISO/IEC 27001:2022 (SGSI), cláusulas 4–10 y Anexo A (93 controles).
**Relación con el PIMS:** ISO/IEC 27701:2025 es ahora una norma independiente (ya no exige implementar 27001) y su estructura de cláusulas 4–10 está alineada con la de 27001. Por eso la tabla de cláusulas aplica a ambas. Lo propio de privacidad (Anexo A de 27701 para responsables y encargados) **no está numerado aquí**: confirma la numeración con tu copia licenciada.

> Honestidad ante el profesor: el sistema es un SGSI con un *puente* hacia privacidad (skill `revision-privacidad-pims`). No implementa todavía los controles específicos de 27701.

## 1. Cláusulas (4–10)

| Cláusula | Qué pide (resumen propio) | Qué hace el sistema | Cobertura |
|---|---|---|---|
| 4 Contexto | Entender la organización, partes interesadas y alcance | — | No cubierta |
| 5.2 / 5.3 Liderazgo | Política y roles/responsabilidades | Campo «responsable» por control; roles admin/analista/auditor; el skill `control-calidad-soa` detecta controles sin responsable | Parcial |
| 6.1.2 Evaluación de riesgos | Metodología y registro de riesgos | El grafo amenaza→riesgo→activo es un modelo de referencia, no un registro de riesgos | Parcial |
| **6.1.3 Tratamiento y SoA** | Elegir controles, justificar exclusiones, declarar estado | Pantalla SoA con justificación obligatoria al excluir; `verificar_soa` marca exclusiones sin justificar | **Cubierta** |
| 6.2 Objetivos | Objetivos medibles | Madurez objetivo (0–5) por control | Parcial |
| 7.2 / 7.3 Competencia y concienciación | Formación | — | No cubierta |
| **7.5 Información documentada** | Crear, controlar y conservar documentos | Versiones (instantáneas con diff), evidencias, documentos indexados, exportación XLSX/PDF | **Cubierta** |
| 8.1 Control operacional | Ejecutar lo planificado | Plan de cierre de brechas con acciones por nivel | Parcial |
| **9.1 Seguimiento y medición** | Medir desempeño | Panel, mapa de calor, % de cumplimiento, evolución por versiones | **Cubierta** |
| **9.2 Auditoría interna** | Programa de auditoría | Simulador de auditoría y skill `preparar-auditoria` | **Cubierta (apoyo)** |
| 9.3 Revisión por la dirección | Entradas para la dirección | Informes y reportes como insumo | Parcial |
| 10.1 / 10.2 Mejora y no conformidades | Acción correctiva | Brechas priorizadas, hallazgo probable, skill `plan-cierre-brechas` | Parcial |

## 2. Controles del Anexo A que el agente evalúa (skill de privacidad)

Los 15 controles de `PRIVACY_IDS` (`backend/app/agents/tools.py`):

| Control | Tema |
|---|---|
| 5.12 / 5.13 | Clasificación y etiquetado de la información |
| 5.14 | Transferencia de información |
| 5.19 / 5.20 | Proveedores: relaciones y acuerdos |
| 5.31 | Requisitos legales, regulatorios y contractuales |
| 5.33 | Protección de registros |
| **5.34** | **Privacidad y protección de datos personales** |
| 6.6 | Acuerdos de confidencialidad |
| 7.14 | Eliminación o reutilización segura de equipos |
| 8.3 | Restricción de acceso a la información |
| 8.10 / 8.11 / 8.12 | Eliminación, enmascaramiento y prevención de fuga de datos |
| 8.24 | Uso de criptografía |

Además, los otros 78 controles están catalogados con madurez, brecha y simulación de auditoría.

## 3. Controles que el propio sistema implementa (seguridad de la herramienta)

| Control | Evidencia en el código |
|---|---|
| 5.15 / 5.18 / 8.3 Control y derechos de acceso | Roles y `require_roles`; la escritura del agente exige admin/analista |
| 5.17 / 8.5 Autenticación segura | JWT con expiración, contraseñas con PBKDF2 (`security.py`) |
| 8.26 Requisitos de seguridad de aplicaciones | Validación de entradas, límite de peticiones, cabeceras HTTP (`main.py`) |
| 8.13 Copias de seguridad | `/api/backup` y `/api/restore` |
| 5.33 / 7.5 Registros | `updated_by`, `updated_at` y versiones del SoA; traza de cada ejecución del agente |
| 8.29 Pruebas de seguridad | 25 pruebas automáticas (roles, inyección, permisos del agente) + CI en GitHub Actions |
| 8.9 Gestión de la configuración | Secretos solo por variables de entorno; `SECRET_KEY` obligatoria en producción |

> Los números de control salen del Anexo A de ISO/IEC 27001:2022. Los resúmenes del sistema son de redacción propia; verifica con la norma antes de citarlos textualmente.

## 4. Qué NO cubre (para decirlo antes de que pregunten)
Contexto y alcance (cláusula 4), registro de riesgos formal, competencia/formación, y requisitos propios de 27701 (consentimiento, derechos de los titulares, registro de tratamientos, roles responsable/encargado). Son el trabajo futuro natural.
