# SoA Studio · Plataforma inteligente de controles y SoA (ISO/IEC 27001:2022)

Sistema web con **RAG + GraphRAG**, grafo interactivo, análisis de brechas, simulador de auditoría y exportación del SoA. Implementa el informe de planificación (React + TypeScript + Vite + Tailwind · FastAPI · Gemini opcional) con costo operativo S/ 0.

## Qué incluye (requerimientos del informe)

| RF | Implementación |
|---|---|
| RF-01 Usuarios y roles | JWT + PBKDF2; roles admin / analista / auditor; el primer registro es admin |
| RF-02/03 Documentos e indexación | Subida PDF/DOCX/TXT/MD → fragmentos → índice vectorial en memoria |
| RF-04/05 Chat RAG y GraphRAG | `/api/chat` y WebSocket `/ws/chat`, citas `[S1]`, subgrafo consultado |
| RF-06 Grafo interactivo | Cytoscape.js: zoom, filtros, búsqueda, aislar vecindario, color por tema o madurez |
| RF-07/08 Dashboard y mapa de calor | Recharts (radar, barras, evolución) y heatmap 0–5 |
| RF-09/10 SoA y brechas | Edición con justificación obligatoria al excluir, evidencias, prioridad por impacto en el grafo |
| RF-11 Simulador de auditoría | Preguntas, checklist de evidencias y hallazgo probable (Gemini o plantillas) |
| RF-12 Comparador | 2013 ↔ 2022 (114 → 93, 11 nuevos) y NIST CSF 2.0 / CIS v8 |
| RF-13/14 Exportación y versiones | XLSX/PDF del SoA, PDF de brechas, instantáneas con diff |
| RF-15 Búsqueda semántica | Barra global → `/api/search` |
| RNF | Responsive, WCAG 2.1 AA (landmarks, foco, aria-live, tablas alternativas), ES/EN, HTTPS vía hosting, secretos por entorno, validación de entradas |


## 2.º avance: capa agéntica

Pantalla **Agente** (`/api/agent`): el orquestador elige un *skill* (`backend/app/skills/*.md`), lo ejecuta con 4 agentes especializados
(`agents/registry.py`) y herramientas con mínimo privilegio (`agents/tools.py`), y devuelve traza + informe. Funciona sin Gemini.
Documentación, diagrama y guion en [`docs/`](docs/README.md). `pytest -q` → 25 pruebas.

## 3.er avance: proyectos y base de datos de plantillas

Se agregó **un único apartado nuevo, «Proyectos»**. Cada proyecto tiene su propia base de datos de plantillas y todas las demás
secciones (SoA, Dashboard, Brechas, Grafo, Asistente, Agente, Auditoría, Comparador, Documentos, Versiones, Exportaciones) se
**ajustan** a los datos del proyecto activo, sin cambiar su funcionalidad.

- **Selector de proyecto** (menú lateral) y cabecera `X-Project` en cada petición (`?project=` en el WebSocket).
- **Bases incluidas:** «ISO/IEC 27001:2022 · Base» (93 controles, proyecto 1 y destino de tus datos anteriores),
  «PIMS UNSA · ISO/IEC 27701:2025» (las 18 plantillas de `backend/app/templates/pims_unsa/`) y «Proyecto vacío».
- **Importador por estructura** (`backend/app/services/templates.py`): XLSX de SoA (`control_id`…), inventario de tratamientos,
  evaluación y tratamiento de riesgos, catálogos y evidencias; DOCX con tablas de requisitos y de plan; y cualquier DOCX/PDF/TXT/MD
  o ZIP, que además se indexa para el asistente. Se puede agregar más plantillas a un proyecto en cualquier momento.
- **Migración automática:** una base anterior pasa al proyecto 1 al arrancar, con su SoA, evidencias, versiones y documentos.
- **Cómo se ajustan las secciones:** los controles y temas (A.1, A.2, A.3…) vienen del catálogo del proyecto; el grafo usa sus riesgos,
  amenazas y activos; el asistente cita tratamientos, riesgos y requisitos; la auditoría y las brechas mencionan riesgos vinculados y
  actividades del plan; el comparador 2013↔2022 y NIST/CIS solo consideran los controles de 27001:2022.

Nuevos endpoints: `GET/POST /api/projects`, `GET/PATCH/DELETE /api/projects/{id}`, `POST /api/projects/{id}/templates`,
`GET /api/projects/{id}/records?kind=`. Crear/importar: admin o analista; eliminar: admin.

## 4.º avance: asistente y agente más humanos, citas exactas e historial

- **Citas exactas.** Cada fuente indica *documento › sección › página › fragmento* (o archivo de plantilla › tabla › registro, p. ej.
  «PIMS-RSK-AP2… › Riesgo R01»), muestra el **extracto textual** con las palabras de tu pregunta resaltadas y un botón **Ver fragmento**
  que abre el texto exacto con su contexto anterior y siguiente (`GET /api/documents/{id}/fragments/{n}`). Los títulos de DOCX/MD abren
  fragmento propio, así la sección es la correcta.
- **Respuestas humanas.** Tono de colega consultor: responde directo, conecta con tu SoA (madurez/objetivo y siguiente paso), nombra dónde
  está el dato y sugiere preguntas de seguimiento. Funciona también sin Gemini (modo extractivo redactado en lenguaje natural).
- **Historial.** Conversaciones guardadas por usuario y proyecto (`/api/chat/sessions`): crear, retomar, renombrar y eliminar. El asistente
  usa los últimos turnos para entender «¿y eso cómo lo evidencio?». Son privadas: otro usuario no las ve.
- **Agente.** El resumen ahora cuenta *qué hizo, qué encontró y qué recomienda*, cita las fuentes que usó y el informe descargable incluye
  «Fuentes consultadas».
- Los documentos ya cargados conservan sus fragmentos; para obtener la *sección* exacta en ellos, vuelve a subirlos (las plantillas del proyecto
  se reimportan desde Proyectos).

## 5.º avance: consultas sobre la base de datos del proyecto

- **El asistente entiende datos concretos.** «Riesgo 24», «tratamiento 3», «PL-03» o «A.1.2.2» se resuelven contra las tablas importadas y se
  **cruzan** (riesgo → controles → responsables del SoA → actividad del plan → justificación). Responde en lenguaje natural:
  «según *PIMS-RSK-AP2…xlsx* (hoja «Cuadro de tratamiento», fila 27) se aplican estos controles…, el responsable es…, por estas razones…».
  Las preguntas de seguimiento («¿y en qué plazo?») conservan el riesgo o control del que hablabas. Con Gemini solo se mejora la redacción;
  los datos salen siempre de la base.
- **Procedencia exacta.** Cada registro importado guarda archivo, hoja (o tabla) y fila de origen; cada dato citado muestra esa ubicación.
- **Importación más cuidadosa.** Listas de controles/riesgos normalizadas, relaciones entre tablas y una **revisión de integridad** al importar
  (avisa de controles, riesgos, tratamientos o actividades citados que no existen en el proyecto).
- Proyectos creados con versiones anteriores: vuelve a subir sus plantillas desde «Proyectos» para guardar la fila de origen de cada dato.

## Ejecutar en local

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # opcional; SEED_DEMO=true crea datos de demostración
SEED_DEMO=true uvicorn app.main:app --reload     # http://localhost:8000/docs
pytest -q                       # 25 pruebas

# Frontend (otra terminal)
cd frontend
cp .env.example .env            # VITE_API_URL=http://localhost:8000
npm install && npm run dev      # http://localhost:5173
```
Con `SEED_DEMO=true`: `admin@demo.local`, `analista@demo.local`, `auditor@demo.local` · contraseña `Demo12345!`. **Solo demostración.**

## Publicar con S/ 0

1. **Backend (Render Free)**: sube el repositorio a GitHub → Render → *New + → Blueprint* (usa `render.yaml`). Ajusta `CORS_ORIGINS` a `https://TU-USUARIO.github.io`. Opcional: pega `GEMINI_API_KEY`.
2. **Frontend (GitHub Pages)**: en *Settings → Pages* elige *GitHub Actions*; en *Settings → Secrets and variables → Actions → Variables* crea `API_URL` (URL de Render) y, si quieres, `DEMO_HINT=true`. Cada push a `main` publica.
3. **Cold start**: `keepalive.yml` hace ping cada 10 min (puede no bastar o consumir tus horas gratuitas; verifica las condiciones vigentes del plan).

> Los límites y condiciones de los planes gratuitos cambian: confírmalos antes de depender de ellos.

## Cómo funciona la IA

- **Sin clave de Gemini** el asistente funciona en *modo extractivo*: recupera fragmentos y arma una respuesta con citas. Costo cero y sin red.
- **Con `GEMINI_API_KEY`** genera la respuesta con las fuentes y relaciones como único contexto, con citas obligatorias que se validan (se eliminan citas inexistentes). Si Gemini falla, degrada al modo extractivo. Las respuestas de Gemini se cachean 15 min para cuidar la cuota.
- **Embeddings**: por defecto locales (TF-IDF con hashing, sin descargas). `EMBEDDINGS_BACKEND=gemini` usa embeddings de Gemini con respaldo local.
- **GraphRAG**: detecta entidades (amenazas, riesgos, activos, controles) en la pregunta, añade los controles ligados del grafo, expande a 2 saltos y entrega al LLM las relaciones como hechos. NetworkX en memoria (el grafo es pequeño); cambiarlo por Neo4j Aura solo toca `app/graph.py`.
- **Decisión**: se usó un almacén vectorial NumPy en lugar de FAISS/ChromaDB porque el corpus es pequeño (~100–2 000 fragmentos) y el plan gratuito tiene poca RAM. La interfaz `Retriever` permite reemplazarlo.

## Contenido normativo y derechos de autor

- Los **93 controles** llevan títulos en español aproximados y **resúmenes de redacción propia**; no se incluye texto de la norma. Sube tus copias licenciadas en *Documentos* para que el asistente las cite.
- La equivalencia 2013 ↔ 2022 sigue el Anexo B de ISO/IEC 27002:2022 (se verifica que cubra los 114 controles de 2013). Las correspondencias NIST/CIS son **referenciales**. Revísalas antes de usarlas en una auditoría.

## Limitaciones conocidas

- Los proyectos comparten usuarios y roles: no hay permisos por proyecto.
- El grafo de referencia (amenazas/riesgos genéricos) solo aplica a proyectos sin riesgos propios; si hay riesgos, se usan los de las plantillas.

- **Persistencia**: SQLite en disco; en Render Free el disco se reinicia con cada reposo/despliegue. Usa *Versiones y reportes → Descargar/Restaurar respaldo*, o monta un volumen/otra base de datos.
- Los PDF escaneados necesitan OCR (no incluido). El tipo de control (preventivo/detectivo/correctivo) es una clasificación principal simplificada.
- La interfaz está completa en español; en inglés se traducen navegación, títulos y botones principales (`src/lib/i18n.tsx`).
- No sustituye una certificación ni la revisión de un auditor.

## Estructura

```
backend/app/   main.py · routers/ · services/ (soa, chat, audit, exports, kb) · rag.py · graph.py · kb/ (controles, grafo, marcos)
backend/tests/ pytest (16 casos: roles, SoA, diff, RAG, WS, exportaciones, seguridad)
frontend/src/  pages/ · components/ (GraphView, Heatmap, ControlPanel) · lib/ (api, auth, i18n, tema)
.github/       deploy-frontend · ci · keepalive          render.yaml
```
