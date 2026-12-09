#!/usr/bin/env python3
"""
admin_models.py — Alta manual de modelos (solo admin).

Permite registrar un modelo VC SIN pasarlo por el entrenamiento: el admin
adjunta directamente los ficheros (.pth de pesos y, opcionalmente, el .index
del dataset) y la plataforma lo marca como 'completed' y disponible ya.

Endpoint:
  POST /admin/models  (admin, multipart)
    name        str    nombre del modelo
    lang        str    codigo ISO 639-1 (defecto "e")
    is_public   bool   si se puede usar a otros (defecto true)
    model       file   pesos .pth del modelo VC (obligatorio)
    index       file   indice .index (opcional)

Devuelve la mascara del modelo. El worker VC descarga file_vc_model_url /
file_vc_index_url igual que si hubiera salido de un train.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from .utils.dbManager import DBManager
from .utils.guards import require_admin
from .utils.limiter import limiter
from .utils.minioManager import MinioManager

router = APIRouter()
db = DBManager()
minio = MinioManager()

MAX_BYTES = 400 * 1024 * 1024  # 400 MB por fichero


def _leer(file: UploadFile) -> bytes:
    data = file.file.read(MAX_BYTES + 1)
    if not data:
        raise HTTPException(400, f"fichero vacio: {file.filename}")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, f"fichero demasiado grande: {file.filename}")
    return data


@router.post("/admin/models")
@limiter.limit("20/minute")
def create_model(
    request: Request,
    name: str = Form(..., min_length=1, max_length=100),
    lang: str = Form("e", min_length=1, max_length=8),
    is_public: bool = Form(True),
    model: UploadFile = File(...),
    index: UploadFile | None = File(None),
):
    require_admin(request)

    if not (model.filename or "").lower().endswith(".pth"):
        raise HTTPException(400, "el modelo debe ser un fichero .pth")
    if index is not None and not (index.filename or "").lower().endswith(".index"):
        raise HTTPException(400, "el indice debe ser un fichero .index")

    pth_bytes = _leer(model)
    idx_bytes = _leer(index) if index is not None else None

    models_id = db.new_id()
    now = datetime.now(timezone.utc)
    ctype = "application/octet-stream"
    pth_url = minio.upload(f"models_vc/{models_id}.pth", pth_bytes, content_type=ctype)
    idx_url = None
    if idx_bytes is not None:
        idx_url = minio.upload(f"models_vc/{models_id}.index", idx_bytes, content_type=ctype)

    db.insert("models", {
        "models_id": models_id,
        "name": name.strip(),
        "model_type": "VC",
        "model_propietary": request.state.user_id,
        "file_tts_url": None,
        "file_vc_model_url": pth_url,
        "file_vc_index_url": idx_url,
        "file_vc_train_index_url": idx_url,
        "is_public": bool(is_public),
        "is_kokoro": False,
        "lang": lang.strip().lower(),
        "status": "completed",
        "job_start_time": now,
        "job_end_time": now,
    })
    mask_id = db.create_mask(models_id)
    return {
        "models_id": mask_id,
        "name": name.strip(),
        "model_type": "VC",
        "lang": lang.strip().lower(),
        "is_public": bool(is_public),
        "status": "completed",
        "has_index": bool(idx_url),
    }
