#!/usr/bin/env python3
"""
get_models.py — Consultas sobre 'models'.

Solo se exponen modelos publicos o del usuario autenticado.

Endpoints:
  GET /models/{models_id}   -> detalle de 1 modelo (id = mascara)
  GET /models               -> listado con paginacion + filtros

Query params del listado:
  page     int  (defecto 1)
  limit    int  (defecto 20, max 100)
  type     "TTS" | "VC"   (filtro por model_type)
  status   "pending" | "processing" | "completed" | "error"
  search   texto  (filtro parcial por 'name', case-insensitive)
  sort     "asc" | "desc" por name (defecto asc)
"""

import re

from fastapi import APIRouter, HTTPException, Query, Request

from .utils.limiter import limiter
from .utils.dbManager import DBManager

router = APIRouter()
db = DBManager()

PUBLIC_FIELDS = ("models_id", "name", "model_type", "is_public", "lang", "status")


def _public(doc: dict, mask_id: str) -> dict:
    """Documento apto para el cliente: sin propietario ni urls internas."""
    out = {field: doc.get(field) for field in PUBLIC_FIELDS}
    out["models_id"] = mask_id
    return out


@router.get("/models/{models_id}")
@limiter.limit("1000/minute")
def get_model(request: Request, models_id: str):
    try:
        real_id = db.resolve_id(models_id, True)
    except ValueError:
        raise HTTPException(404, "modelo no encontrado")
    doc = db.find("models", {"models_id": real_id})
    if not doc:
        # el id puede ser de un ENTRENAMIENTO en curso (modelo futuro):
        # el POST /train_vc reserva la mascara con el mismo object_id
        train = db.find("trains", {"trains_id": real_id})
        if train and (train.get("is_public")
                      or train.get("train_propietary") == request.state.user_id):
            return {
                "models_id": models_id,
                "name": train.get("name"),
                "model_type": train.get("infer_type"),
                "is_public": bool(train.get("is_public")),
                "lang": None,
                "status": train.get("status"),
            }
        raise HTTPException(404, "modelo no encontrado")
    if not (doc.get("is_public")
            or doc.get("model_propietary") == request.state.user_id):
        raise HTTPException(404, "modelo no encontrado")
    return _public(doc, mask_id=models_id)


@router.get("/models")
@limiter.limit("1000/minute")
def list_models(
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    type: str | None = Query(None, pattern="^(TTS|VC)$"),
    status: str | None = Query(None, pattern="^(pending|processing|completed|error)$"),
    sort: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None, min_length=1, max_length=64),
):
    query = {
        "$and": [
            {"$or": [
                {"is_public": True},
                {"model_propietary": request.state.user_id},
            ]}
        ]
    }
    if type:
        query["$and"].append({"model_type": type})
    if status:
        query["$and"].append({"status": status})
    if search:
        query["$and"].append({"name": {"$regex": re.escape(search), "$options": "i"}})

    total = db.count("models", query)
    order = 1 if sort == "asc" else -1
    docs = db.find_page("models", query, sort_by="name",
                        direction=order, skip=(page - 1) * limit, limit=limit)

    items = []
    for doc in docs:
        try:
            mask_id = db.resolve_id(doc["models_id"], is_mask=False)
        except ValueError:
            mask_id = None
        items.append(_public(doc, mask_id=mask_id))

    return {
        "page": page,
        "limit": limit,
        "total": total,
        "pages": (total + limit - 1) // limit,
        "items": items,
    }
