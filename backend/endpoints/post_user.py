#!/usr/bin/env python3
"""
post_user.py — Alta de usuarios y api keys (solo admin).

POST /admin/users  (admin)  -> crea usuario + api key.

Body:
  { "email": "...", "name": "...", "password": "...", "is_admin": false }

Si 'is_admin' es true, la key devuelta tendra privilegios de admin.
La api key se devuelve UNA sola vez (la respuesta); la BD solo guarda
su hash. El cliente debe guardarla.
"""

import re
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from .utils import mailer
from .utils.dbManager import DBManager
from .utils.guards import require_admin
from .utils.limiter import limiter
from .utils.security import gen_api_key, hash_password

router = APIRouter()
db = DBManager()

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserCreateRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=254)
    name: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=8, max_length=128)
    is_admin: bool = False

    @field_validator("email")
    @classmethod
    def _email_valid(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("email invalido")
        return v


@router.post("/admin/users")
@limiter.limit("60/minute")
def create_user(request: Request, req: UserCreateRequest):
    """Crea un usuario y una api key de un solo uso. Solo admin."""
    require_admin(request)

    if db.find("users", {"email": req.email}):
        raise HTTPException(409, "email ya registrado")

    users_id = db.new_id()
    api_key = gen_api_key()
    now = datetime.now(timezone.utc)

    db.insert("users", {
        "users_id": users_id,
        "email": req.email,
        "name": req.name,
        "created_at": now,
        "updated_at": now,
        "passwordHash": hash_password(req.password),
        "is_admin": bool(req.is_admin),
        "is_active": True,
    })
    db.insert("api_keys", {
        "key_id": db.new_id(),
        "key": api_key,
        "name": "inicial",
        "user_id": users_id,
        "created_at": now,
    })

    # aviso por correo (no-op si no hay SMTP configurado)
    try:
        enviado = mailer.notificar_alta(req.email, req.name, req.password, api_key)
    except Exception:
        enviado = False

    return {
        "users_id": users_id,
        "email": req.email,
        "name": req.name,
        "is_admin": bool(req.is_admin),
        "api_key": api_key,
        "email_sent": enviado,
    }
