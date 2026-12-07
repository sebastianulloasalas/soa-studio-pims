"""Esquemas de entrada (validación y saneamiento de texto)."""
import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
EMAIL = r"^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]{2,}$"
Role = Literal["admin", "auditor", "analista"]


class _In(BaseModel):
    @field_validator("*")
    @classmethod
    def _clean(cls, v):
        return _CTRL.sub("", v).strip() if isinstance(v, str) else v


class RegisterIn(_In):
    email: str = Field(pattern=EMAIL, max_length=320)
    name: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=8, max_length=128)


class UserCreate(RegisterIn):
    role: Role = "analista"


class LoginIn(_In):
    email: str = Field(max_length=320)
    password: str = Field(max_length=128)


class RoleIn(_In):
    role: Role


class ChatIn(_In):
    message: str = Field(min_length=2, max_length=1500)
    mode: Literal["rag", "graphrag"] = "graphrag"
    session_id: Optional[int] = Field(default=None, ge=1)


class SoaUpdate(_In):
    applicable: Optional[bool] = None
    justification: Optional[str] = Field(default=None, max_length=1000)
    responsible: Optional[str] = Field(default=None, max_length=120)
    maturity: Optional[int] = Field(default=None, ge=0, le=5)
    target: Optional[int] = Field(default=None, ge=0, le=5)


class EvidenceIn(_In):
    title: str = Field(min_length=1, max_length=160)
    url: str = Field(default="", max_length=500, pattern=r"^(https?://\S+)?$")
    note: str = Field(default="", max_length=500)


class SnapshotIn(_In):
    label: str = Field(min_length=1, max_length=100)


class AuditIn(_In):
    control_id: str = Field(pattern=r"^(A\.\d\.\d{1,2}(\.\d{1,2})?|[5-8]\.\d{1,2})$")


class ProjectIn(_In):
    name: str = Field(min_length=2, max_length=80)
    code: str = Field(default="", max_length=30)
    description: str = Field(default="", max_length=500)
    preset: str = Field(default="iso27001", max_length=40, pattern=r"^[\w-]+$")


class ProjectPatch(_In):
    name: Optional[str] = Field(default=None, min_length=2, max_length=80)
    description: Optional[str] = Field(default=None, max_length=500)


class SessionIn(_In):
    title: str = Field(default="Nueva conversación", max_length=80)
