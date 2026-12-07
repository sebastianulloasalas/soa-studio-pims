# Integración del agente SoA Studio con PIMS

## Estado

SoA Studio ya expone el catálogo y la ejecución del agente mediante HTTP/JSON. Las rutas existentes pueden ser llamadas por un orquestador FastAPI externo siempre que este pueda autenticarse con el mecanismo que SoA Studio acepta y seleccione el proyecto de trabajo.

Este documento registra el contrato comprobado en el código. No define ni presupone el contrato de autenticación del orquestador PIMS. El informe técnico del caso PIMS UNSA describe la arquitectura y los flujos funcionales, pero no especifica credenciales de servicio, claims JWT, tenant, identificador de proyecto para llamadas máquina a máquina ni un esquema de integración acordado.

## Rutas y autenticación actuales

Todas las rutas del router requieren `Authorization: Bearer <token>` válido para SoA Studio. También requieren el contexto de proyecto: `X-Project: <id>` en REST. Si se omite, SoA Studio selecciona el proyecto de menor ID. Esa selección por defecto existe para la aplicación actual; el orquestador de PIMS debe enviar explícitamente el proyecto autorizado cuando opere sobre más de un proyecto.

El token se valida como JWT HS256 firmado con `SECRET_KEY`; su `sub` debe ser el ID de un usuario existente en la tabla local `users`. El rol se obtiene de SQLite. No se valida un token externo por issuer, audience, JWKS u OAuth/OIDC, y no existe una credencial de servicio separada. Por tanto, un JWT de PIMS no es automáticamente válido aquí. No compartir secretos ni adaptar claims hasta acordar ese mecanismo con el administrador de PIMS.

## Contrato HTTP observado

| Endpoint | Método | Headers de aplicación | Cuerpo | Éxito |
|---|---|---|---|---|
| Catálogo | `GET /api/agent/catalog` | `Authorization: Bearer <JWT SoA>` obligatorio; `X-Project: <id>` opcional, recomendado explícito. | Sin JSON de entrada. | `200 application/json`: `orchestrator`, `agents`, `tools`, `skills`. |
| Ejecución | `POST /api/agent/run` | Los mismos; además `Content-Type: application/json`. | JSON `AgentRun`, especificado abajo. | `200 application/json`: resultado con skill, resumen, traza, fuentes e informe. |

`X-Project` no está marcado como header requerido por FastAPI, pero el contexto se resuelve en cada llamada: si se omite se usa el proyecto de ID mínimo. No existe un header de tenant PIMS comprobado. `Accept: application/json` es opcional.

### Entrada de ejecución

```json
{
  "goal": "Revisa la privacidad de datos personales (PIMS)",
  "skill": "revision-privacidad-pims",
  "params": {}
}
```

`goal` es requerido, 3–500 caracteres; `skill` es opcional/null, hasta 60 caracteres; `params` es opcional y por defecto `{}`, con valores string, entero o null. Se eliminan espacios externos de cadenas. Campos extra se rechazan (`extra="forbid"`).

### Respuesta de catálogo

```json
{
  "orchestrator": {"name": "...", "objective": "...", "policy": ["..."]},
  "agents": [{"id": "normativo", "name": "...", "objective": "...", "data": "...", "context": "...", "tools": ["..."]}],
  "tools": [{"name": "buscar_normativa", "description": "...", "write": false}],
  "skills": [{"name": "consulta-normativa", "title": "...", "description": "...", "triggers": ["..."], "params": {}, "steps": [{"id": "respuesta", "title": "...", "agent": "normativo", "tool": "consultar_asistente_rag", "skill": null, "for_each": null}]}]
}
```

### Respuesta de ejecución

```json
{
  "skill": "revision-privacidad-pims",
  "title": "Revisión de privacidad PIMS",
  "why": "indicado por el usuario",
  "params": {},
  "trace": [{"step": "controles", "title": "...", "agent": "analista", "tool": "controles_privacidad", "args": {}, "status": "ok", "summary": "...", "ms": 3}],
  "summary": "...",
  "report": "# ...",
  "sources": [],
  "engine": "determinista",
  "ms": 12
}
```

La respuesta no está declarada como modelo Pydantic; la forma anterior se deriva del diccionario que retorna `orchestrator.run`. Cada paso de `trace` incluye `step`, `title`, `agent`, `tool`, `args`, `status`, `summary`, `ms`, y puede incluir `group`. `sources` contiene campos que dependen de las herramientas que produjeron evidencia.

### Códigos HTTP y fallos

| Código | Comportamiento observado |
|---:|---|
| `200` | Catálogo o ejecución completada. Los pasos que fallan pueden aparecer como `error` dentro de `trace` y aun así dar `200`. |
| `401` | Falta el bearer token, expiró, firma/claims no pasan la validación o su `sub` no corresponde a un usuario SQLite. Respuesta FastAPI con `detail`. |
| `403` | No es un código normal de estas dos rutas por rol; el rol limita herramientas de escritura dentro del flujo y se informa como paso `denegado`. |
| `404` | Skill indicado no encontrado (`POST /run`) o proyecto inexistente seleccionado. |
| `422` | Cuerpo inválido, campos extra, parámetros fuera del tipo declarado, o ID de proyecto no numérico. FastAPI devuelve `detail` de validación. |
| `429` | `POST /run` superó 12 llamadas por IP por 60 segundos en el proceso. Respuesta FastAPI con `detail`. |
| `500` | Error inesperado fuera de las excepciones de herramienta manejadas por el orquestador; no hay envelope de error propio. |

El `403` de una herramienta de escritura no produce necesariamente HTTP 403: `guardar_version`, por ejemplo, puede quedar en la traza con `status="denegado"`. No se implementa reintento, idempotencia, `request_id` ni una respuesta asíncrona/polling para estas rutas.

## Cliente de humo local

`tools/pims_agent_client.py` es una utilidad independiente: no forma parte de `app`, del Dockerfile ni del runtime de producción. Emite las mismas llamadas HTTP documentadas y solo permite `http://localhost` o una IP loopback; rechaza hosts remotos.

Con SoA Studio ejecutándose localmente, inicia sesión mediante `/api/auth/login` con una cuenta local y exporta el token solo al proceso de prueba:

```powershell
$env:SOA_AGENT_TOKEN = '<token-local-de-soa-studio>'
python tools/pims_agent_client.py --catalog --project 1
python tools/pims_agent_client.py --goal 'Revisa la privacidad de datos personales (PIMS)' --skill revision-privacidad-pims --project 1 --allow-write
Remove-Item Env:SOA_AGENT_TOKEN
```

Opciones: `--base-url` (por defecto `http://127.0.0.1:8000`), `--project`, `--catalog`, `--goal`, `--skill`, `--params` (objeto JSON), `--timeout` y `--allow-write`. El cliente exige `--allow-write` antes de cualquier POST, ya que algunos skills guardan versiones del SoA; ejecuta las pruebas sobre una base local descartable si no quieres conservar sus efectos. El token se toma de `SOA_AGENT_TOKEN`, nunca de un argumento ni valor fijado en el archivo. La salida muestra estado HTTP y JSON recibido. Exit code 1 indica error HTTP/de comunicación; argumentos inválidos finalizan por argparse. No usar ni configurar este cliente con una URL de VPS.

### `GET /api/agent/catalog`

Sin cuerpo. Devuelve:

```json
{
  "orchestrator": {"name": "...", "objective": "...", "policy": ["..."]},
  "agents": [{"id": "analista", "name": "...", "objective": "...", "data": "...", "context": "...", "tools": ["..."]}],
  "tools": [{"name": "estado_soa", "description": "...", "write": false}],
  "skills": [{"name": "preparar-auditoria", "title": "...", "description": "...", "triggers": ["..."], "params": {}, "steps": [{"id": "estado", "title": "...", "agent": "analista", "tool": "estado_soa", "skill": null, "for_each": null}]}]
}
```

Las listas y textos proceden del registro de agentes, herramientas y skills cargados localmente. Los ejemplos de valores son ilustrativos; el catálogo real puede variar según esos archivos.

Ejemplo:

```http
GET /api/agent/catalog HTTP/1.1
Host: soa-studio:8000
Authorization: Bearer <token-valido-de-soa-studio>
X-Project: 1
```

Respuesta abreviada:

```json
{"orchestrator":{"name":"Orquestador","objective":"...","policy":["..."]},"agents":[{"id":"normativo","name":"Agente Normativo","objective":"...","data":"...","context":"...","tools":["buscar_normativa"]}],"tools":[{"name":"buscar_normativa","description":"...","write":false}],"skills":[{"name":"consulta-normativa","title":"Consulta normativa con citas","description":"...","triggers":["..."],"params":{},"steps":[{"id":"respuesta","title":"Respuesta con fuentes","agent":"normativo","tool":"consultar_asistente_rag","skill":null,"for_each":null}]}]}
```

### `POST /api/agent/run`

Cuerpo Pydantic `AgentRun` (declarado en `backend/app/routers/agent.py`):

| Campo | Tipo | Regla comprobada |
|---|---|---|
| `goal` | string | Obligatorio, entre 3 y 500 caracteres. |
| `skill` | string o null | Opcional, máximo 60 caracteres; si se indica debe ser un skill existente. |
| `params` | objeto string → string, entero o null | Opcional; por defecto `{}`. Solo se usan parámetros declarados por el skill. |

El modelo recorta espacios en cadenas y rechaza campos desconocidos (`extra="forbid"`). Un skill desconocido devuelve HTTP 404; un cuerpo inválido devuelve HTTP 422. El endpoint limita a 12 llamadas por IP cada 60 segundos en cada proceso.

Ejemplo:

```http
POST /api/agent/run HTTP/1.1
Host: soa-studio:8000
Authorization: Bearer <token-valido-de-soa-studio>
X-Project: 1
Content-Type: application/json

{"goal":"Revisa la privacidad de datos personales (PIMS)","skill":"revision-privacidad-pims","params":{}}
```

Respuesta 200 (forma actual; texto y pasos dependen del proyecto/datos):

```json
{
  "skill":"revision-privacidad-pims",
  "title":"Revisión de privacidad PIMS",
  "why":"indicado por el usuario",
  "params":{},
  "trace":[{"step":"controles","title":"...","agent":"analista","tool":"controles_privacidad","args":{},"status":"ok","summary":"...","ms":3}],
  "summary":"...",
  "report":"# ...",
  "sources":[],
  "engine":"determinista",
  "ms":12
}
```

El resultado de ejecución contiene `skill`, `title`, `why`, `params`, `trace`, `summary`, `report`, `sources`, `engine` y `ms`. Cada elemento de `trace` expone `step`, `title`, `agent`, `tool`, `args`, `status`, `summary` y `ms`, y puede incluir `group`. Los estados observados en código son `ok`, `error`, `denegado` y `omitido`. Las fuentes son registros de evidencia con campos dependientes de la herramienta que las produjo. No hay un modelo Pydantic de respuesta declarado actualmente.

La ejecución puede realizar lecturas y, según el skill y el rol de usuario local, escrituras (por ejemplo, guardar una versión del SoA). Los errores de herramientas se representan normalmente en `trace`; un skill no encontrado es HTTP 404. La disponibilidad de Gemini afecta redacción/selección, no la forma general de la respuesta.

## Imagen Docker independiente

La imagen de producción se construye desde `backend/`, usa la imagen oficial `python:3.12.16-slim-bookworm` fijada por digest multi-plataforma y versiones fijadas de dependencias Python. El digest debe actualizarse deliberadamente al incorporar parches del sistema base.

La imagen ejecuta Uvicorn como UID/GID `10001`, define `/data` como `DATA_DIR`, escucha dentro del contenedor en `PORT` (8000 por defecto) y tiene healthcheck contra `/api/health`. `EXPOSE 8000` documenta el puerto del contenedor, pero no publica un puerto del host. No se requieren `privileged`, `network_mode: host` ni acceso al socket Docker. El contenedor puede conectarse a PIMS por la red Docker que el administrador configure.

### Variables de entorno

| Variable | Requerida | Valor/uso |
|---|---:|---|
| `APP_ENV` | No | `prod` en la imagen; no cambiar a `dev` en operación. |
| `SECRET_KEY` | **Sí** | Secreto JWT externo a la imagen; obligatorio en producción. Inyectar por secret store o entorno de ejecución. |
| `DATA_DIR` | No | `/data`; montar un volumen persistente y escribible por UID 10001. |
| `PORT` | No | Puerto interno Uvicorn, `8000` por defecto. Configurar al cambiar puerto también en la red/orquestación. |
| `CORS_ORIGINS` | Según uso | Orígenes web autorizados, separados por coma. Para comunicación servidor a servidor no se aplica CORS. |
| `TOKEN_MINUTES` | No | Vigencia JWT, por defecto `480`. |
| `ALLOW_PUBLIC_REGISTER` | No | `false` en la imagen de producción. |
| `SEED_DEMO` | No | `false` en la imagen de producción; no habilitar en producción. |
| `GEMINI_API_KEY` | No | Solo si se habilita Gemini; nunca copiarla en la imagen ni en el repositorio. |
| `GEMINI_MODEL` | No | Modelo de generación, por defecto `gemini-2.5-flash`. |
| `GEMINI_EMBED_MODEL` | No | Modelo de embeddings, por defecto `gemini-embedding-001`. |
| `EMBEDDINGS_BACKEND` | No | `local` por defecto; `gemini` requiere clave y salida de red. |
| `MAX_UPLOAD_MB` | No | Límite de carga, por defecto `8`. |

La imagen comprueba que `SECRET_KEY` exista al iniciar. El resto de valores puede pasarse mediante `--env-file` o el gestor de secretos del orquestador. El archivo de entorno es una entrada de ejecución y `.dockerignore` excluye `.env` del contexto de construcción.

Con `ALLOW_PUBLIC_REGISTER=false`, una instalación SQLite vacía no tiene un usuario inicial. Para crear el primer administrador, iniciar temporalmente el servicio en una red privada con `ALLOW_PUBLIC_REGISTER=true`, registrar una sola cuenta (el primer registro recibe `admin`) y reiniciar con `ALLOW_PUBLIC_REGISTER=false`. No exponer el registro temporal a Internet; este flujo conserva el mecanismo de autenticación existente.

### Persistencia y reconstrucción de RAG

SQLite se crea en `${DATA_DIR}/soa.db`; al usar WAL también puede haber archivos transitorios `soa.db-wal` y `soa.db-shm`. Montar **todo `/data`**, no solo el archivo `.db`, para que SQLite pueda operar correctamente. Documentos cargados, fragmentos de texto, plantillas importadas, registros, SoA, usuarios, sesiones e instantáneas se guardan en las tablas SQLite. El importador no mantiene copias de los documentos subidos en otro directorio.

El índice NumPy/TF-IDF y el grafo NetworkX se mantienen en memoria, no son archivos persistibles. En cada arranque `main.py` inicializa el esquema y el proyecto por defecto y después `rebuild_index()` reconstruye el índice a partir de controles, guías incluidas en la imagen, registros y fragmentos persistidos. No hace falta un volumen adicional para el índice. La inicialización ejecuta la lógica de compatibilidad/migración de esquema de SQLite existente; conservar respaldo antes de actualizar imágenes.

### Construcción y ejecución local

Desde la raíz del repositorio:

```sh
docker build --pull -t soa-studio:local ./backend
```

Crear un volumen persistente nombrado. Para pruebas locales, publicar el puerto solo en loopback:

```sh
docker run -d --name soa-studio \
  --env-file ./soa-studio.runtime.env \
  -v soa-studio-data:/data \
  -p 127.0.0.1:8000:8000 \
  soa-studio:local
```

El archivo `soa-studio.runtime.env` debe estar fuera del contexto de build y contener al menos un `SECRET_KEY` aleatorio, por ejemplo `python -c "import secrets; print(secrets.token_hex(32))"`. No se copia a la imagen. El directorio `/data` de un bind mount debe permitir escritura al UID 10001.

La publicación `-p` es solo para probar desde el host. En la red Docker de PIMS se debe omitir `-p` para que el puerto no se publique en el host y permitir que el orquestador alcance el servicio por su nombre DNS interno.

### Verificaciones del contenedor

Con Docker disponible, comprobar arranque y healthcheck:

```sh
docker ps --filter name=soa-studio
docker inspect --format '{{.State.Health.Status}}' soa-studio
curl http://127.0.0.1:8000/api/health
```

Para validar catálogo y ejecución, primero registrar/iniciar un usuario local de SoA Studio y usar su token Bearer (el JWT PIMS no se asume compatible):

```sh
curl -H 'Authorization: Bearer <soa-token>' -H 'X-Project: 1' \
  http://127.0.0.1:8000/api/agent/catalog
curl -X POST http://127.0.0.1:8000/api/agent/run \
  -H 'Authorization: Bearer <soa-token>' -H 'X-Project: 1' \
  -H 'Content-Type: application/json' \
  -d '{"goal":"Revisa la privacidad de datos personales (PIMS)","skill":"revision-privacidad-pims","params":{}}'
```

Para comprobar persistencia, crear o importar datos, detener y eliminar el contenedor conservando el volumen `soa-studio-data`, y volver a iniciarlo con el mismo volumen y archivo de entorno. Verificar el mismo estado mediante la API. El índice RAG se reconstruirá al iniciar. Ejecutar las pruebas de código desde `backend` con `python -m pytest -q`; la prueba del contenedor es adicional y no reemplaza esas pruebas.

## Flujo interno

`routers/agent.py` valida la petición y obtiene el usuario/contexto del proyecto. `agents/orchestrator.py` selecciona el skill, completa parámetros, ejecuta los pasos y compone traza, fuentes e informe. Los skills viven en `backend/app/skills/*.md`; `agents/tools.py` conecta pasos con servicios de SoA Studio. Las herramientas consultan el proyecto activo y aplican restricciones de escritura por rol. El índice RAG y el grafo son estructuras internas; el resultado HTTP no da acceso directo a ellos.

## Lo que debe confirmar el administrador de PIMS

Antes de conectar el orquestador, confirmar por escrito:

1. **Autenticación:** mecanismo máquina a máquina (JWT, API key, mTLS u otro). Si JWT: issuer, audience, algoritmo, claims requeridos, scopes, expiración, rotación/JWKS o introspección. Indicar cómo se valida sin asumir `SECRET_KEY` compartida.
2. **Identidad del agente y del actor:** nombre/ID con que se registrará SoA Studio en el orquestador, capacidades/declaración de skills que consumirá PIMS y si la llamada actúa como cuenta de servicio o representa al usuario final. Especificar mapping de identidad/roles/scopes a los roles locales `admin`, `analista`, `auditor`, especialmente para skills que guardan versiones.
3. **Proyecto/tenant:** claim o dato de contexto que identifica tenant y proyecto; mapping autorizado a ID numérico `X-Project`; reglas de aislamiento y comportamiento si la selección falta.
4. **URL y puerto interno:** hostname DNS de servicio, puerto interno (la imagen escucha `8000` por defecto, configurable con `PORT`), protocolo HTTP/TLS y healthcheck que espera PIMS. No se ha definido ni desplegado un DNS compartido.
5. **Red Docker:** nombre de la network existente, cómo se conectará el servicio, reglas DNS/egress, proxy/TLS interno, si los servicios están en el mismo host y si el gateway permite comunicación privada. La configuración del proyecto no contiene Docker Compose ni el código/config de la network PIMS.
6. **Contrato de comunicación:** confirmar si el request actual (`goal`, `skill`, `params`) y response actual (`skill`, `title`, `why`, `params`, `trace`, `summary`, `report`, `sources`, `engine`, `ms`) se aceptan literalmente; también errores HTTP, timeout, retries, concurrencia, rate limit y si necesitan idempotencia. No se deben agregar campos/envelopes hasta acordarlo.
7. **PostgreSQL, esquema `soa`:** host/puerto/DNS interno, base y versión PostgreSQL, rol de conexión y permisos exactos en `soa` (USAGE, SELECT/INSERT/UPDATE/DELETE, secuencias, CREATE o sin CREATE), dueño de migraciones, política de backup/retención, RLS/tenant y referencias permitidas a tablas de PIMS.

### Criterio de persistencia para una fase PostgreSQL posterior

El código actual tiene estas tablas SQLite: `users`, `projects`, `project_controls`, `soa`, `evidence`, `snapshots`, `documents`, `doc_chunks`, `records`, `chat_sessions`, `chat_messages` y `project_templates`. No hay driver ni capa PostgreSQL en el repositorio; la app usa SQL SQLite directo.

- **Candidatos al esquema PIMS `soa` como datos operativos de SoA:** `project_controls`, estado `soa`, `evidence`, `records` (riesgos, tratamientos, requisitos y plan importados), y `snapshots` como trazabilidad. `projects` debería referenciar el ID de proyecto PIMS si el administrador confirma ownership e integridad referencial; evitar duplicar el catálogo maestro de PIMS.
- **Identidad:** `users` no debe migrarse automáticamente. Si PIMS es dueño de identidad, una fase posterior debería validar la identidad externa y conservar solo el actor/auditoría necesario, previa definición de mapping y permisos.
- **Documentos y RAG:** `documents` y `doc_chunks` contienen metadatos y texto fragmentado; no se almacenan copias originales subidas. Pueden seguir en SQLite con volumen local al comienzo o moverse a persistencia gestionada si PIMS necesita backup, consultas compartidas, retención o acceso multiinstancia. Si se requiere conservar originales, decidir almacenamiento de objetos separado. `project_templates` guarda metadatos y los ficheros base vienen empaquetados en el código.
- **Conversaciones:** `chat_sessions` y `chat_messages` pueden incluir información sensible de las consultas; mantener localmente o migrar según clasificación, retención y autorización del administrador. No asumir que deben estar en el esquema compartido.
- **Índice y grafo:** NumPy/TF-IDF y NetworkX son derivados en memoria, reconstruidos desde controles, registros y fragmentos. No hace falta persistirlos en PostgreSQL salvo una futura decisión de cambiar el motor vectorial/grafo.

La decisión previa a migrar debe asignar dueño y fuente de verdad a cada dato. Mantener SoA en SQLite y PostgreSQL simultáneamente con escritura dual podría producir divergencia; no se debe copiar todo el archivo automáticamente.

## Pruebas de contrato locales

`backend/tests/test_agent.py` cubre autenticación, forma del catálogo, ejecución, forma del resultado, validación del cuerpo y skills desconocidos. Estas pruebas verifican el contrato actual de SoA Studio; no prueban conectividad ni compatibilidad de credenciales con PIMS.
