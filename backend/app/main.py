"""API del Agente de Controles y SoA (multiproyecto: ISO/IEC 27001:2022, PIMS ISO/IEC 27701:2025…) con RAG + GraphRAG."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from . import llm
from .config import settings
from .db import db, init_db
from .catalog import CONTROLS
from .rag import retriever
from .routers import agent, auth, docs, knowledge, projects, reports
from .routers import soa as soa_router
from .services.kb import rebuild_index

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("soa")


class SecurityHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        resp.headers.setdefault("Cache-Control", "no-store")
        return resp


@asynccontextmanager
async def lifespan(_: FastAPI):
    _ = settings.secret_key  # falla pronto si falta en producción
    init_db()
    if settings.seed_demo:
        with db() as c:
            empty = c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        if empty:
            from scripts.seed_demo import seed
            seed()
    n = rebuild_index()
    log.info("Índice listo: %s fragmentos · embeddings=%s · LLM=%s", n, retriever.embedder_name, "gemini" if llm.configured() else "extractivo")
    yield


app = FastAPI(title="SoA Studio API", version="2.0.0", lifespan=lifespan)
app.add_middleware(SecurityHeaders)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"])

for r in (auth.router, auth.users_router, projects.router, knowledge.router, soa_router.router, docs.router, reports.router, agent.router):
    app.include_router(r, prefix="/api")
app.include_router(knowledge.ws_router)


@app.get("/api/health")
def health():
    return {"status": "ok", "controls": len(CONTROLS), "chunks": len(retriever.chunks), "embedder": retriever.embedder_name,
            "llm": "gemini" if llm.configured() else "extractivo",
            "llm_model": settings.gemini_model if llm.configured() else None}
