"""Configuración centralizada. Todos los secretos se leen de variables de entorno."""
import logging
import os
import secrets
from pathlib import Path

log = logging.getLogger("soa")
BASE_DIR = Path(__file__).resolve().parent.parent
_dev_secret = secrets.token_hex(32)


def _bool(name: str, default: str) -> bool:
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes", "si")


class Settings:
    """Lee las variables en cada acceso (facilita las pruebas)."""

    @property
    def env(self) -> str:
        return os.environ.get("APP_ENV", "dev")

    @property
    def secret_key(self) -> str:
        key = os.environ.get("SECRET_KEY", "")
        if key:
            return key
        if self.env == "prod":
            raise RuntimeError("SECRET_KEY es obligatorio cuando APP_ENV=prod")
        return _dev_secret

    @property
    def data_dir(self) -> Path:
        p = Path(os.environ.get("DATA_DIR", BASE_DIR / "runtime"))
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def db_path(self) -> str:
        return str(self.data_dir / "soa.db")

    @property
    def cors_origins(self) -> list[str]:
        raw = os.environ.get("CORS_ORIGINS", "http://localhost:5173")
        return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]

    @property
    def token_minutes(self) -> int:
        return int(os.environ.get("TOKEN_MINUTES", "480"))

    @property
    def allow_public_register(self) -> bool:
        return _bool("ALLOW_PUBLIC_REGISTER", "true")

    @property
    def seed_demo(self) -> bool:
        return _bool("SEED_DEMO", "false")

    @property
    def gemini_key(self) -> str:
        return os.environ.get("GEMINI_API_KEY", "").strip()

    @property
    def gemini_model(self) -> str:
        return os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

    @property
    def gemini_embed_model(self) -> str:
        return os.environ.get("GEMINI_EMBED_MODEL", "gemini-embedding-001")

    @property
    def embeddings_backend(self) -> str:
        return os.environ.get("EMBEDDINGS_BACKEND", "local").lower()

    @property
    def max_upload_bytes(self) -> int:
        return int(os.environ.get("MAX_UPLOAD_MB", "8")) * 1024 * 1024


settings = Settings()
