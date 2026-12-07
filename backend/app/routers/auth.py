import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from ..config import settings
from ..db import db
from ..models import LoginIn, RegisterIn, RoleIn, UserCreate
from ..security import create_token, current_user, hash_password, rate_limit, require_roles, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])
users_router = APIRouter(prefix="/users", tags=["users"])


def _create(email: str, name: str, pw: str, role: str) -> dict:
    try:
        with db() as c:
            cur = c.execute("INSERT INTO users(email,name,password_hash,role) VALUES (?,?,?,?)",
                            (email.lower(), name, hash_password(pw), role))
            return {"id": cur.lastrowid, "email": email.lower(), "name": name, "role": role}
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Ya existe un usuario con ese correo")


@router.post("/register", dependencies=[Depends(rate_limit("register", 10))])
def register(body: RegisterIn):
    with db() as c:
        n = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if n and not settings.allow_public_register:
        raise HTTPException(403, "El registro público está deshabilitado; pide una cuenta al administrador")
    user = _create(body.email, body.name, body.password, "admin" if n == 0 else "analista")
    return {"token": create_token(user), "user": user}


@router.post("/login", dependencies=[Depends(rate_limit("login", 10))])
def login(body: LoginIn):
    with db() as c:
        row = c.execute("SELECT * FROM users WHERE email=?", (body.email.lower(),)).fetchone()
    if not row or not verify_password(body.password, row["password_hash"]):
        raise HTTPException(401, "Correo o contraseña incorrectos")
    user = {k: row[k] for k in ("id", "email", "name", "role")}
    return {"token": create_token(user), "user": user}


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return user


@users_router.get("")
def list_users(_: dict = Depends(require_roles("admin"))):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT id,email,name,role,created_at FROM users ORDER BY id")]


@users_router.post("")
def create_user(body: UserCreate, _: dict = Depends(require_roles("admin"))):
    return _create(body.email, body.name, body.password, body.role)


@users_router.patch("/{uid}/role")
def set_role(uid: int, body: RoleIn, me: dict = Depends(require_roles("admin"))):
    if uid == me["id"] and body.role != "admin":
        raise HTTPException(400, "No puedes quitarte a ti mismo el rol de administrador")
    with db() as c:
        if not c.execute("UPDATE users SET role=? WHERE id=?", (body.role, uid)).rowcount:
            raise HTTPException(404, "Usuario no encontrado")
    return {"ok": True}
