#!/usr/bin/env python3
"""
auth.py — Autenticacion del navegador mediante sesion (cookie JWT httpOnly).

La app web NO usa la api key para hablar con la API: hace login con email +
contrasena y recibe una cookie de sesion. La api key queda solo para uso
programatico (los usuarios se la generan en /me/keys).

Endpoints publicos:
  POST /auth/login     -> valida credenciales y fija la cookie de sesion
  POST /auth/logout    -> borra la cookie de sesion
  POST /auth/request   -> solicita una cuenta (la app es solo por invitacion)

Endpoints autenticados (sesion o api key):
  GET  /auth/me        -> usuario actual
  POST /auth/password  -> cambiar la propia contrasena (requiere la actual)
"""

import re
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator

from .utils.auth import clear_session_cookie, set_session_cookie
from .utils.dbManager import DBManager
from .utils.limiter import limiter
from .utils.security import (
    hash_password,
    needs_upgrade,
    verify_password,
)

router = APIRouter()
db = DBManager()

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _valida_email(v: str) -> str:
    v = v.strip().lower()
    if not EMAIL_RE.match(v):
        raise ValueError("email invalido")
    return v


def _perfil(user: dict) -> dict:
    return {
        "users_id": user.get("users_id"),
        "email": user.get("email"),
        "name": user.get("name"),
        "is_admin": bool(user.get("is_admin")),
    }


class LoginRequest(BaseModel):
    email: str
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _valida_email(v)


class RequestAccount(BaseModel):
    email: str
    name: str = Field(..., min_length=1, max_length=100)
    message: str | None = Field(None, max_length=500)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _valida_email(v)


class ChangePassword(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


@router.post("/auth/login")
@limiter.limit("10/minute")
def login(request: Request, response: Response, req: LoginRequest):
    """Login con email + contrasena. Devuelve el perfil y fija la cookie."""
    user = db.find("users", {"email": req.email})
    # mismo mensaje para email inexistente que para contrasena mala (no enumera)
    if not user or not verify_password(user, req.password):
        raise HTTPException(401, "email o contrasena incorrectos")
    if user.get("is_active", True) is False:
        raise HTTPException(403, "cuenta desactivada")

    # migracion transparente del hash antiguo a bcrypt
    if needs_upgrade(user):
        db.update("users", {"users_id": user["users_id"]}, {
            "passwordHash": hash_password(req.password),
            "passwordSalt": None,
            "updated_at": datetime.now(timezone.utc),
        })

    set_session_cookie(response, user["users_id"], bool(user.get("is_admin")))
    return _perfil(user)


@router.post("/auth/logout")
def logout(response: Response):
    clear_session_cookie(response)
    return Response(status_code=204)


@router.get("/auth/me")
def me(request: Request):
    """Usuario actual (viene resuelto por el middleware: sesion o api key)."""
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(401, "no autenticado")
    user = db.find("users", {"users_id": user_id})
    if not user:
        raise HTTPException(401, "no autenticado")
    return _perfil(user)


@router.post("/auth/request")
@limiter.limit("5/minute")
def request_account(request: Request, req: RequestAccount):
    """Solicita una cuenta. La creacion la hace un admin desde el panel."""
    if db.find("users", {"email": req.email}):
        raise HTTPException(409, "ese email ya tiene cuenta: inicia sesion")

    existente = db.find("access_requests", {"email": req.email, "status": "pending"})
    if existente:
        raise HTTPException(409, "ya tienes una solicitud pendiente")

    now = datetime.now(timezone.utc)
    db.insert("access_requests", {
        "requests_id": db.new_id(),
        "email": req.email,
        "name": req.name.strip(),
        "message": (req.message or "").strip() or None,
        "status": "pending",
        "created_at": now,
        "updated_at": now,
    })
    return {"status": "pending", "mensaje": "Solicitud enviada. Un admin la revisara."}


@router.post("/auth/password")
@limiter.limit("10/minute")
def change_password(request: Request, req: ChangePassword):
    """Cambia la contrasena del usuario autenticado (verificando la actual)."""
    user_id = getattr(request.state, "user_id", None)
    user = db.find("users", {"users_id": user_id}) if user_id else None
    if not user:
        raise HTTPException(401, "no autenticado")
    if not verify_password(user, req.current_password):
        raise HTTPException(403, "la contrasena actual no es correcta")

    db.update("users", {"users_id": user_id}, {
        "passwordHash": hash_password(req.new_password),
        "passwordSalt": None,
        "updated_at": datetime.now(timezone.utc),
    })
    return {"mensaje": "contrasena actualizada"}
