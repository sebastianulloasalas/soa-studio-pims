"""Autenticación JWT, hash de contraseñas (PBKDF2), roles y límite de peticiones."""
import base64
import hashlib
import hmac
import os
import time
from collections import defaultdict, deque

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import settings
from .db import db

ITERATIONS = 200_000


def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, ITERATIONS)
    return f"pbkdf2${ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(h).decode()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, iters, salt, h = stored.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", pw.encode(), base64.b64decode(salt), int(iters))
        return hmac.compare_digest(calc, base64.b64decode(h))
    except Exception:
        return False


def create_token(user: dict) -> str:
    payload = {"sub": str(user["id"]), "role": user["role"], "exp": int(time.time()) + settings.token_minutes * 60}
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def user_from_token(token: str) -> dict | None:
    try:
        data = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        with db() as c:
            row = c.execute("SELECT id,email,name,role FROM users WHERE id=?", (int(data["sub"]),)).fetchone()
        return dict(row) if row else None
    except Exception:
        return None


_bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> dict:
    user = user_from_token(creds.credentials) if creds else None
    if not user:
        raise HTTPException(401, "Sesión no válida o expirada")
    return user


def require_roles(*roles: str):
    def dep(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(403, "Tu rol no tiene permiso para esta acción")
        return user

    return dep


class _Limiter:
    def __init__(self):
        self.hits: dict[str, deque] = defaultdict(deque)

    def check(self, key: str, limit: int, window: int) -> None:
        now = time.time()
        q = self.hits[key]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(429, "Demasiadas solicitudes, espera un momento")
        q.append(now)


limiter = _Limiter()


def rate_limit(name: str, limit: int, window: int = 60):
    def dep(request: Request):
        ip = request.client.host if request.client else "?"
        limiter.check(f"{name}:{ip}", limit, window)

    return dep
