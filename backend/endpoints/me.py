#!/usr/bin/env python3
"""
me.py — Autogestion de api keys del usuario autenticado.

El usuario de la web entra con sesion (login), pero desde aqui puede generar
sus propias api keys para usar la API de forma programatica con la cabecera
'x-api-key'. La clave completa solo se ve una vez (al crearla).

Endpoints:
  GET    /me/keys              -> listado (solo meta, sin el valor)
  POST   /me/keys              -> crea una key; devuelve el valor UNA vez
  DELETE /me/keys/{key_id}     -> revoca una key propia
"""

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from .utils.dbManager import DBManager
from .utils.guards import require_user
from .utils.limiter import limiter
from .utils.security import gen_api_key

router = APIRouter()
db = DBManager()


class KeyCreate(BaseModel):
    name: str = Field("API", min_length=1, max_length=60)


def _iso(value):
    return value.isoformat() if isinstance(value, datetime) else value


@router.get("/me/keys")
@limiter.limit("600/minute")
def list_keys(request: Request):
    user_id = require_user(request)
    docs = db.find_all("api_keys", {"user_id": user_id})
    items = []
    for kd in docs:
        value = kd.get("key") or ""
        items.append({
            "key_id": str(kd.get("key_id") or kd.get("_id")),
            "name": kd.get("name") or "API",
            "key_prefix": value[:12] + "..." if len(value) > 12 else value,
            "created_at": _iso(kd.get("created_at")),
        })
    return {"items": items}


@router.post("/me/keys")
@limiter.limit("20/hour")
def create_key(request: Request, req: KeyCreate):
    user_id = require_user(request)
    api_key = gen_api_key()
    now = datetime.now(timezone.utc)
    key_id = db.new_id()
    db.insert("api_keys", {
        "key_id": key_id,
        "key": api_key,
        "name": req.name.strip(),
        "user_id": user_id,
        "created_at": now,
    })
    # el valor completo SOLO se devuelve aqui
    return {"key_id": key_id, "name": req.name.strip(), "api_key": api_key}


@router.delete("/me/keys/{key_id}")
@limiter.limit("600/minute")
def revoke_key(request: Request, key_id: str):
    user_id = require_user(request)
    borrados = db.delete("api_keys", {"key_id": key_id, "user_id": user_id})
    if not borrados:
        raise HTTPException(404, "clave no encontrada")
    return {"mensaje": "clave revocada"}
