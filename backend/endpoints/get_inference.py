#!/usr/bin/env python3
"""
get_inference.py — Consultas genericas sobre 'infers' (TTS y VC).

Seguridad: el 'file_url' de la BD es interno (minio://bucket/...) y NUNCA se
devuelve. Al cliente se le entrega una presigned_url fresh (caduca a las 5h)
en el campo 'file_url'. El cliente hace GET a esa URL para descargar el audio.

Endpoints:
  GET /inference/{infers_id}      -> detalle de 1 inferencia
  GET /inference                  -> listado con paginacion + filtros

Query params del listado:
  page     int  (defecto 1)
  limit    int  (defecto 20, max 100)
  type     "TTS" | "VC"   (filtro por infer_type)
  status   "pending" | "processing" | "completed" | "error"
  search   texto  (filtro parcial por 'text', case-insensitive)
  sort     "asc" | "desc" por job_start_time (defecto desc)
"""

import re
import sys
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request

from slowapi import Limiter
from .utils.limiter import limiter

from .utils.dbManager import DBManager  # noqa: E402
from .utils.minioManager import MinioManager  # noqa: E402

router = APIRouter()
db = DBManager()
minio = MinioManager()

PUBLIC_FIELDS = ("infers_id", "infer_type", "status", "job_start_time", "job_end_time")


def _model_names_by_ids(models_ids: list) -> dict:
    """map models_id -> name. Un solo $in para toda la pagina."""
    ids = [m for m in models_ids if m]
    if not ids:
        return {}
    docs = db.find_all("models", {"models_id": {"$in": ids}})
    return {d["models_id"]: d.get("name") for d in docs}


def _public(doc: dict, mask_id: str, model_name: str | None = None) -> dict:
    """Documento apto para el cliente: sin ids internos ni url privada."""
    out = {field: doc.get(field) for field in PUBLIC_FIELDS}
    out["infers_id"] = mask_id
    out["model_name"] = model_name
    if doc.get("status") == "completed" and doc.get("file_url"):
        # presigned fresca en cada consulta: 5h desde la ULTIMA consulta
        out["file_url"] = minio.presigned_url_from_file_url(doc["file_url"])
    else:
        out["file_url"] = None
    return out


@router.get("/inference/{infers_id}")
@limiter.limit("1000/minute")
def get_inference(request: Request, infers_id: str):
    try:
        real_id = db.resolve_id(infers_id, True)
    except ValueError:
        raise HTTPException(404, "sintesis no encontrada")
    doc = db.find("infers", {"infers_id": real_id})
    if not doc:
        raise HTTPException(404, "sintesis no encontrada")
    names = _model_names_by_ids([doc.get("models_id")])
    return _public(doc, mask_id=infers_id, model_name=names.get(doc.get("models_id")))


@router.get("/inference")
@limiter.limit("1000/minute")
def list_inferences(
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    type: str | None = Query(None, pattern="^(TTS|VC)$"),
    status: str | None = Query(None, pattern="^(pending|processing|completed|error)$"),
    sort: str = Query("desc", pattern="^(asc|desc)$"),
    search: str | None = Query(None, min_length=1, max_length=200),
):
    user_id = request.state.user_id
    query = {}
    if type:
        query["infer_type"] = type
    if status:
        query["status"] = status
    if search:
        query["text"] = {"$regex": re.escape(search), "$options": "i"}
    if user_id:
        query["infer_propietary"] = user_id

    total = db.count("infers", query)
    order = 1 if sort == "asc" else -1
    docs = db.find_page("infers", query, sort_by="job_start_time",
                        direction=order, skip=(page - 1) * limit, limit=limit)

    items = []
    names = _model_names_by_ids([doc.get("models_id") for doc in docs])
    for doc in docs:
        try:
            mask_id = db.resolve_id(doc["infers_id"], is_mask=False)
        except ValueError:
            continue  # un documento sin mascara no debe exponerse
        items.append(_public(doc, mask_id=mask_id,
                             model_name=names.get(doc.get("models_id"))))

    return {
        "page": page,
        "limit": limit,
        "total": total,
        "pages": (total + limit - 1) // limit,
        "items": items,
    }
