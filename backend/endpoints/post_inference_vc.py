#!/usr/bin/env python3
"""
POST /inference_vc — Conversion vocal ASINCRONA (multipart).

El POST encola la conversion y devuelve la id del job al instante.
El cliente consulta con GET hasta que status este en "completed" o "error".

Parametros (query):
  modelId       str                id (enmascarada) del modelo VC
  indexRate     float 0-1 (def 0.76)
  rmsMixRate    float 0-1 (def 1)
  filterRadius  int 0-7 (def 3)

Archivo (multipart):
  audioInfer    file               audio de entrada (wav/mp3/flac/ogg/...)

El audio de entrada se normaliza a wav y se guarda en MinIO
(source_file_url interno, privado).

Respuesta inmediata:
{ "infers_id": "mask-uuid", "status": "pending", ... }

Estados de 'status': pending -> processing -> completed | error
"""

import subprocess
from datetime import datetime, timezone

from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile

from .utils.limiter import limiter
from .utils.dbManager import DBManager
from .utils.minioManager import MinioManager

router = APIRouter()
db = DBManager()
minio = MinioManager()

ALLOWED_TYPES = ("audio/x-wav", "audio/mpeg", "audio/flac")
ALLOWED_EXT = {"audio/x-wav": "wav", "audio/mpeg": "mp3", "audio/flac": "flac"}


def _resolve_model(model_id: str, user_id: str) -> dict:
    """Valida que la mascara existe, el modelo es VC y el usuario puede usarlo.

    El id es SIEMPRE la mascara publica; db.resolve_id la traduce al models_id
    real (la mascara vive en la coleccion 'masks', el modelo en 'models').
    """
    try:
        real_id = db.resolve_id(model_id, True)
    except ValueError:
        raise HTTPException(404, "modelo no encontrado")

    model = db.find("models", {"models_id": real_id})
    if not model or model.get("model_type") != "VC":
        raise HTTPException(404, "modelo no encontrado")
    if model.get("status") != "completed":
        raise HTTPException(409, "modelo no disponible")
    if not model.get("is_public") and model.get("model_propietary") != user_id:
        raise HTTPException(403, "modelo no accesible")
    if not model.get("file_vc_model_url"):
        raise HTTPException(409, "modelo sin pesos (.pth)")
    return model


def _to_wav(data: bytes) -> bytes:
    """Normaliza la subida a wav PCM16 via ffmpeg (RVC trabaja con wav interno)."""
    proc = subprocess.run(
        ["ffmpeg", "-nostdin", "-i", "pipe:0", "-f", "wav", "-acodec", "pcm_s16le",
         "-ac", "1", "pipe:1"],
        input=data, capture_output=True,
    )
    if proc.returncode != 0 or not proc.stdout:
        raise HTTPException(400, "audio no procesable (ffmpeg fallo)")
    return proc.stdout


@router.post("/inference_vc")
@limiter.limit("10/minute")
def post_inference_vc(
    request: Request,
    audioInfer: UploadFile = File(...),
    modelId: str = Query(...),
    indexRate: float = Query(0.76, ge=0, le=1),
    rmsMixRate: float = Query(1, ge=0, le=1),
    filterRadius: int = Query(3, ge=0, le=7),
):
    model = _resolve_model(modelId, request.state.user_id)

    name = (audioInfer.filename or "").lower()
    if audioInfer.content_type not in ALLOWED_TYPES or \
       not name.endswith("." + ALLOWED_EXT[audioInfer.content_type]):
        raise HTTPException(400, f"formato no admitido ({ALLOWED_TYPES})")

    raw = audioInfer.file.read()
    if not raw:
        raise HTTPException(400, "audio de entrada vacio")
    wav = _to_wav(raw)

    source_url = minio.upload(f"vc_sources/{db.new_id()}.wav", wav,
                              content_type="audio/wav")

    infers_id = db.new_id()
    doc = {
        "infers_id": infers_id,
        "infer_type": "VC",
        "infer_propietary": request.state.user_id,
        "models_id": model["models_id"],
        "status": "pending",
        "file_url": None,
        "source_file_url": source_url,
        "text": None,
        "options": {
            "index_rate": indexRate,
            "rms_mix_rate": rmsMixRate,
            "filter_radius": filterRadius,
        },
        "job_start_time": datetime.now(timezone.utc),
        "job_end_time": None,
    }
    db.insert("infers", doc)
    mask_id = db.create_mask(infers_id)
    return {
        "infers_id": mask_id,
        "infer_type": "VC",
        "status": "pending",
        "job_start_time": doc["job_start_time"],
    }
