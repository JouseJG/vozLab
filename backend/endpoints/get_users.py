#!/usr/bin/env python3
"""
get_users.py — Consultas sobre 'users' (solo admin).

Endpoints:
  GET /admin/users            -> listado con paginacion + filtros
  GET /admin/users/{users_id} -> detalle de 1 usuario
  GET /admin/users/{users_id}/keys  -> api keys del usuario (solo meta)

Query params del listado:
  page     int  (defecto 1)
  limit    int  (defecto 20, max 100)
  search   texto  (filtro parcial por 'name' o 'email', case-insensitive)
  admin    "true" | "false"  (filtro por is_admin)
  sort     "asc" | "desc" por created_at (defecto desc)
"""

import re
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .utils.dbManager import DBManager
from .utils.guards import require_admin
from .utils.limiter import limiter
from .utils.security import gen_api_key

from .me import KeyCreate  # reutiliza el esquema de creacion de clave

router = APIRouter()
db = DBManager()

PUBLIC_FIELDS = ("users_id", "email", "name", "is_admin", "created_at", "updated_at")


def _iso(value):
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def _public(doc: dict) -> dict:
    """Documento apto para admin: sin passwordHash/Salt."""
    out = {field: doc.get(field) for field in PUBLIC_FIELDS}
    out["created_at"] = _iso(out.get("created_at"))
    out["updated_at"] = _iso(out.get("updated_at"))
    return out


class KeyMeta(BaseModel):
    key_id: str
    key_prefix: str
    created_at: str | None = None


@router.get("/admin/users")
@limiter.limit("1000/minute")
def list_users(
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    search: str | None = Query(None, min_length=1, max_length=200),
    admin: str | None = Query(None, pattern="^(true|false)$"),
    sort: str = Query("desc", pattern="^(asc|desc)$"),
):
    require_admin(request)

    query = {}
    if search:
        rx = {"$regex": re.escape(search), "$options": "i"}
        query["$or"] = [{"name": rx}, {"email": rx}]
    if admin:
        query["is_admin"] = admin.lower() == "true"

    total = db.count("users", query)
    order = 1 if sort == "asc" else -1
    docs = db.find_page("users", query, sort_by="created_at",
                        direction=order, skip=(page - 1) * limit, limit=limit)

    items = [_public(d) for d in docs]
    return {
        "page": page,
        "limit": limit,
        "total": total,
        "pages": (total + limit - 1) // limit,
        "items": items,
    }


@router.get("/admin/users/{users_id}")
@limiter.limit("1000/minute")
def get_user(request: Request, users_id: str):
    require_admin(request)

    doc = db.find("users", {"users_id": users_id})
    if not doc:
        raise HTTPException(404, "usuario no encontrado")
    return _public(doc)


@router.get("/admin/users/{users_id}/keys")
@limiter.limit("1000/minute")
def list_user_keys(request: Request, users_id: str):
    """Lista las api keys del usuario (sin el valor completo)."""
    require_admin(request)

    doc = db.find("users", {"users_id": users_id})
    if not doc:
        raise HTTPException(404, "usuario no encontrado")

    keys_docs = db.find_all("api_keys", {"user_id": users_id})
    items = []
    for kd in keys_docs:
        key_val = kd.get("key") or ""
        items.append({
            "key_id": str(kd.get("key_id") or kd.get("_id")),
            "name": kd.get("name") or "API",
            "key_prefix": key_val[:8] + "..." if len(key_val) > 8 else key_val,
            "created_at": _iso(kd.get("created_at")),
        })
    return {"users_id": users_id, "items": items}


class UserPatch(BaseModel):
    is_admin: bool | None = None
    is_active: bool | None = None


@router.patch("/admin/users/{users_id}")
@limiter.limit("600/minute")
def patch_user(request: Request, users_id: str, body: UserPatch):
    """Activa/desactiva o promueve/retrocede a un usuario. Solo admin."""
    admin_id = require_admin(request)
    doc = db.find("users", {"users_id": users_id})
    if not doc:
        raise HTTPException(404, "usuario no encontrado")

    update: dict = {}
    if body.is_admin is not None:
        # evita que el admin se quite el propio rol y se quede fuera
        if users_id == admin_id and body.is_admin is False:
            raise HTTPException(400, "no puedes quitarte tu propio rol de admin")
        update["is_admin"] = bool(body.is_admin)
    if body.is_active is not None:
        if users_id == admin_id and body.is_active is False:
            raise HTTPException(400, "no puedes desactivar tu propia cuenta")
        update["is_active"] = bool(body.is_active)

    if not update:
        raise HTTPException(400, "no hay cambios")
    update["updated_at"] = datetime.now(timezone.utc)
    db.update("users", {"users_id": users_id}, update)
    return _public({**doc, **update})


@router.post("/admin/users/{users_id}/keys")
@limiter.limit("60/minute")
def admin_create_key(request: Request, users_id: str, body: KeyCreate):
    """Crea una api key para un usuario. Devuelve el valor UNA vez."""
    require_admin(request)
    if not db.find("users", {"users_id": users_id}):
        raise HTTPException(404, "usuario no encontrado")

    api_key = gen_api_key()
    key_id = db.new_id()
    db.insert("api_keys", {
        "key_id": key_id,
        "key": api_key,
        "name": body.name.strip(),
        "user_id": users_id,
        "created_at": datetime.now(timezone.utc),
    })
    return {"key_id": key_id, "name": body.name.strip(), "api_key": api_key}


@router.delete("/admin/users/{users_id}/keys/{key_id}")
@limiter.limit("600/minute")
def admin_revoke_key(request: Request, users_id: str, key_id: str):
    require_admin(request)
    if not db.delete("api_keys", {"key_id": key_id, "user_id": users_id}):
        raise HTTPException(404, "clave no encontrada")
    return {"mensaje": "clave revocada"}
