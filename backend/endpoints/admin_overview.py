#!/usr/bin/env python3
"""
admin_overview.py — Vista global para el admin (todos los usuarios).

Reune lo que el admin necesita ver del sistema completo, sin el filtro por
propietario que aplican los endpoints normales:

Endpoints:
  GET /admin/inference   -> inferencias de TODOS los usuarios
  GET /admin/models      -> modelos de TODOS los usuarios
  GET /admin/logs        -> registro de peticiones (auditoria)
"""

import re
from datetime import datetime, time, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query, Request

from .utils.dbManager import DBManager
from .utils.guards import require_admin
from .utils.limiter import limiter
from .utils.minioManager import MinioManager

router = APIRouter()
db = DBManager()
minio = MinioManager()


def _iso(value):
    return value.isoformat() if isinstance(value, datetime) else value


def _emails_by_ids(user_ids: list) -> dict:
    ids = [u for u in user_ids if u]
    if not ids:
        return {}
    docs = db.find_all("users", {"users_id": {"$in": ids}})
    return {d["users_id"]: d.get("email") for d in docs}


def _user_ids_by_email(texto: str | None) -> list | None:
    """Ids de usuarios cuyo email coincide (parcial, case-insensitive).

    Devuelve None si no hay filtro (caller no debe restringir) y [] si el
    filtro no casa con nadie (caller debe devolver vacio).
    """
    if not texto:
        return None
    rx = {"$regex": re.escape(texto), "$options": "i"}
    return [d["users_id"] for d in db.find_all("users", {"email": rx})]


def _rango_fechas(desde: str | None, hasta: str | None) -> dict:
    """Filtro de rango para job_start_time a partir de fechas YYYY-MM-DD."""
    rango = {}
    if desde:
        try:
            d = datetime.fromisoformat(desde)
        except ValueError:
            raise HTTPException(400, "fecha 'desde' invalida (usa AAAA-MM-DD)")
        rango["$gte"] = d.replace(tzinfo=timezone.utc)
    if hasta:
        try:
            d = datetime.fromisoformat(hasta)
        except ValueError:
            raise HTTPException(400, "fecha 'hasta' invalida (usa AAAA-MM-DD)")
        # hasta inclusivo: inicio del dia siguiente
        inicio = d.replace(tzinfo=timezone.utc)
        rango["$lt"] = inicio + timedelta(days=1)
    return rango


@router.get("/admin/inference")
@limiter.limit("1000/minute")
def admin_inference(
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    status: str | None = Query(None, pattern="^(pending|processing|completed|error)$"),
    type: str | None = Query(None, pattern="^(TTS|VC)$"),
    owner: str | None = Query(None, min_length=1, max_length=200),
    date_from: str | None = Query(None, alias="dateFrom"),
    date_to: str | None = Query(None, alias="dateTo"),
):
    require_admin(request)
    query = {}
    if status:
        query["status"] = status
    if type:
        query["infer_type"] = type
    ids = _user_ids_by_email(owner)
    if ids is not None:
        if not ids:
            return {"page": page, "limit": limit, "total": 0, "pages": 0, "items": []}
        query["infer_propietary"] = {"$in": ids}
    rango = _rango_fechas(date_from, date_to)
    if rango:
        query["job_start_time"] = rango

    total = db.count("infers", query)
    docs = db.find_page("infers", query, sort_by="job_start_time",
                        direction=-1, skip=(page - 1) * limit, limit=limit)

    emails = _emails_by_ids([d.get("infer_propietary") for d in docs])
    model_ids = [d.get("models_id") for d in docs if d.get("models_id")]
    names = {}
    if model_ids:
        for m in db.find_all("models", {"models_id": {"$in": model_ids}}):
            names[m["models_id"]] = m.get("name")

    items = []
    for d in docs:
        mask_id = None
        try:
            mask_id = db.resolve_id(d["infers_id"], is_mask=False)
        except ValueError:
            pass
        file_url = None
        if d.get("status") == "completed" and d.get("file_url"):
            file_url = minio.presigned_url_from_file_url(d["file_url"])
        items.append({
            "infers_id": mask_id,
            "infer_type": d.get("infer_type"),
            "status": d.get("status"),
            "model_name": names.get(d.get("models_id")),
            "owner_email": emails.get(d.get("infer_propietary")),
            "job_start_time": _iso(d.get("job_start_time")),
            "job_end_time": _iso(d.get("job_end_time")),
            "file_url": file_url,
        })
    return {"page": page, "limit": limit, "total": total,
            "pages": (total + limit - 1) // limit, "items": items}


@router.get("/admin/models")
@limiter.limit("1000/minute")
def admin_models(
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    type: str | None = Query(None, pattern="^(TTS|VC)$"),
    status: str | None = Query(None, pattern="^(pending|processing|completed|error)$"),
):
    require_admin(request)
    query = {}
    if type:
        query["model_type"] = type
    if status:
        query["status"] = status

    total = db.count("models", query)
    docs = db.find_page("models", query, sort_by="name", direction=1,
                        skip=(page - 1) * limit, limit=limit)
    emails = _emails_by_ids([d.get("model_propietary") for d in docs])

    items = []
    for d in docs:
        try:
            mask_id = db.resolve_id(d["models_id"], is_mask=False)
        except ValueError:
            mask_id = None
        items.append({
            "models_id": mask_id,
            "name": d.get("name"),
            "model_type": d.get("model_type"),
            "is_public": bool(d.get("is_public")),
            "status": d.get("status"),
            "owner_email": emails.get(d.get("model_propietary")),
        })
    return {"page": page, "limit": limit, "total": total,
            "pages": (total + limit - 1) // limit, "items": items}


@router.get("/admin/logs")
@limiter.limit("1000/minute")
def admin_logs(
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    search: str | None = Query(None, min_length=1, max_length=120),
    email: str | None = Query(None, min_length=1, max_length=200),
    code: int | None = Query(None, ge=100, le=599),
):
    require_admin(request)
    query = {}
    if search:
        query["endpoint"] = {"$regex": re.escape(search), "$options": "i"}
    if code is not None:
        query["http_code"] = code
    ids = _user_ids_by_email(email)
    if ids is not None:
        if not ids:
            return {"page": page, "limit": limit, "total": 0, "pages": 0, "items": []}
        query["user_id"] = {"$in": ids}

    total = db.count("log_requests", query)
    docs = db.find_page("log_requests", query, sort_by="created_at",
                        direction=-1, skip=(page - 1) * limit, limit=limit)
    emails = _emails_by_ids([d.get("user_id") for d in docs])

    items = [{
        "request_id": d.get("request_id"),
        "email": emails.get(d.get("user_id")),
        "method": d.get("method"),
        "endpoint": d.get("endpoint"),
        "http_code": d.get("http_code"),
        "response_time": d.get("response_time"),
        "created_at": _iso(d.get("created_at")),
    } for d in docs]
    return {"page": page, "limit": limit, "total": total,
            "pages": (total + limit - 1) // limit, "items": items}
