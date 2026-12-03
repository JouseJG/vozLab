#!/usr/bin/env python3
"""
admin_requests.py — Gestion de solicitudes de cuenta (solo admin).

Flujo "solo por invitacion" sin email:
  1. Un visitante envia POST /auth/request (publico).
  2. El admin ve la solicitud aqui y la aprueba: se crea el usuario con una
     contrasena TEMPORAL (la del cuerpo, o una generada) que el admin le hace
     llegar. Tambien se le crea una api key inicial.
  3. El usuario inicia sesion con esa contrasena y puede cambiarla en /auth/password.

Endpoints:
  GET    /admin/requests                 -> listado paginado (filtro status)
  POST   /admin/requests/{id}/approve    -> crea usuario + api key (devuelve claves)
  POST   /admin/requests/{id}/reject     -> descarta la solicitud
  DELETE /admin/requests/{id}            -> borra la solicitud
"""

import re
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .utils import mailer
from .utils.dbManager import DBManager
from .utils.guards import require_admin
from .utils.limiter import limiter
from .utils.security import gen_api_key, gen_temp_password, hash_password

router = APIRouter()
db = DBManager()

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ApproveRequest(BaseModel):
    password: str | None = Field(None, min_length=8, max_length=128)
    name: str | None = Field(None, min_length=1, max_length=100)
    is_admin: bool = False


def _iso(value):
    return value.isoformat() if isinstance(value, datetime) else value


def _public(doc: dict) -> dict:
    return {
        "requests_id": doc.get("requests_id"),
        "email": doc.get("email"),
        "name": doc.get("name"),
        "message": doc.get("message"),
        "status": doc.get("status"),
        "created_at": _iso(doc.get("created_at")),
        "updated_at": _iso(doc.get("updated_at")),
    }


@router.get("/admin/requests")
@limiter.limit("1000/minute")
def list_requests(
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    status: str = Query("pending", pattern="^(pending|approved|rejected|all)$"),
):
    require_admin(request)
    query = {} if status == "all" else {"status": status}
    total = db.count("access_requests", query)
    docs = db.find_page("access_requests", query, sort_by="created_at",
                        direction=-1, skip=(page - 1) * limit, limit=limit)
    return {
        "page": page, "limit": limit, "total": total,
        "pages": (total + limit - 1) // limit,
        "items": [_public(d) for d in docs],
    }


@router.post("/admin/requests/{requests_id}/approve")
@limiter.limit("60/minute")
def approve(request: Request, requests_id: str, body: ApproveRequest):
    require_admin(request)
    doc = db.find("access_requests", {"requests_id": requests_id})
    if not doc:
        raise HTTPException(404, "solicitud no encontrada")
    if doc.get("status") != "pending":
        raise HTTPException(409, f"solicitud ya {doc.get('status')}")

    email = (doc.get("email") or "").lower()
    if db.find("users", {"email": email}):
        raise HTTPException(409, "email ya registrado")
    if not EMAIL_RE.match(email):
        raise HTTPException(400, "email de la solicitud no valido")

    password = body.password or gen_temp_password()
    name = (body.name or doc.get("name") or email.split("@")[0]).strip()
    users_id = db.new_id()
    api_key = gen_api_key()
    now = datetime.now(timezone.utc)

    db.insert("users", {
        "users_id": users_id,
        "email": email,
        "name": name,
        "created_at": now,
        "updated_at": now,
        "passwordHash": hash_password(password),
        "is_admin": bool(body.is_admin),
        "is_active": True,
    })
    db.insert("api_keys", {
        "key_id": db.new_id(),
        "key": api_key,
        "name": "inicial",
        "user_id": users_id,
        "created_at": now,
    })
    db.update("access_requests", {"requests_id": requests_id}, {
        "status": "approved",
        "users_id": users_id,
        "updated_at": now,
    })

    # aviso por correo (no-op si no hay SMTP configurado)
    try:
        enviado = mailer.notificar_alta(email, name, password, api_key)
    except Exception:
        enviado = False

    return {
        "users_id": users_id, "email": email, "name": name,
        "password": password, "api_key": api_key, "email_sent": enviado,
    }


@router.post("/admin/requests/{requests_id}/reject")
@limiter.limit("60/minute")
def reject(request: Request, requests_id: str):
    require_admin(request)
    doc = db.find("access_requests", {"requests_id": requests_id})
    if not doc:
        raise HTTPException(404, "solicitud no encontrada")
    db.update("access_requests", {"requests_id": requests_id}, {
        "status": "rejected", "updated_at": datetime.now(timezone.utc),
    })
    return {"mensaje": "solicitud rechazada"}


@router.delete("/admin/requests/{requests_id}")
@limiter.limit("600/minute")
def delete_request(request: Request, requests_id: str):
    require_admin(request)
    if not db.delete("access_requests", {"requests_id": requests_id}):
        raise HTTPException(404, "solicitud no encontrada")
    return {"mensaje": "solicitud eliminada"}
