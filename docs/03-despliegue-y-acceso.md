# Despliegue y acceso para la entrega

El profesor pide: *si está en un VPS, enviar link, cuenta y contraseña; si está en un PC, solo proyectarlo.* Recomendación: **presentar desde tu PC** y tener el link público como respaldo.

## Opción A — PC (la que se proyecta)
```bash
# Terminal 1
cd backend && python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
SEED_DEMO=true uvicorn app.main:app --reload                      # Windows PowerShell: $env:SEED_DEMO="true"; uvicorn app.main:app --reload
# Terminal 2
cd frontend && cp .env.example .env && npm install && npm run dev  # http://localhost:5173
```
Cuentas de demostración (contraseña `Demo12345!`): `admin@demo.local`, `analista@demo.local`, `auditor@demo.local`.
Verifica: `http://localhost:8000/api/health` debe responder `status: ok` y `pytest -q` → 25 pruebas.

## Opción B — Link público gratuito (respaldo o entrega remota)
1. Backend en Render con `render.yaml` (Blueprint). Ajusta `CORS_ORIGINS` a `https://TU-USUARIO.github.io`.
2. Frontend en GitHub Pages con el workflow `deploy-frontend.yml` (variable `API_URL` = URL de Render).
3. Entrega al profesor: **URL del frontend + las 3 cuentas demo**. Son cuentas de demostración sin datos reales; no uses una contraseña personal.

Riesgos conocidos del plan gratuito (confírmalos, cambian): el servicio se duerme y el primer arranque tarda; el disco se reinicia, pero `SEED_DEMO=true` vuelve a crear los datos. Abre el link 5 minutos antes de exponer.

## Gemini (opcional)
Sin `GEMINI_API_KEY` todo funciona en modo determinista/extractivo. Con clave, el agente redacta el resumen ejecutivo y valida la elección del skill. No subas la clave al repositorio.
