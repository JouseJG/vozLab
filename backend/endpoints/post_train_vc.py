#!/usr/bin/env python3
"""
POST /train_vc — Entrenamiento VC (RVC) ASINCRONO (multipart).

Encola un job de entrenamiento en la coleccion 'trains' y devuelve su id
al instante. El worker train_worker lo procesa (preprocess -> extract ->
train -> index), sube .pth/.index a MinIO y registra el modelo en 'models'.

Parametros (query):
  name           str               nombre legible del futuro modelo
  lang           str               codigo de idioma ISO 639-1 (ej. "e", "a")
  epochs         int 1-2000 (def 100)
  batchSize      int 1-64 (def 4)
  sampleRate     "32000"|"40000"|"48000" (def "40000")

Fijos por plataforma (no expuestos): rvcVersion=v2, f0method=rmvpe,
saveEveryEpoch=max(1, epochs//10), pitchGuidance=True, is_public=True.

Archivo (multipart, repetible):
  dataset        file(s)           WAVs de entrenamiento (solo audio/x-wav)

Al completar, GET /train/{id} incluye models_id (mascara) del modelo ya
usable en POST /inference_vc.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile

from .utils.limiter import limiter
from .utils.dbManager import DBManager
from .utils.minioManager import MinioManager

router = APIRouter()
db = DBManager()
minio = MinioManager()

RVC_VERSION = "v2"
F0METHOD = "rmvpe"
SAMPLE_RATES = ("32000", "40000", "48000")
MAX_FILES = 500


@router.post("/train_vc")
@limiter.limit("5/minute")
def post_train_vc(
    request: Request,
    dataset: list[UploadFile] = File(...),
    name: str = Query(..., min_length=1, max_length=100),
    epochs: int = Query(100, ge=1, le=2000),
    batchSize: int = Query(4, ge=1, le=64),
    sampleRate: str = Query("40000"),
):
    if sampleRate not in SAMPLE_RATES:
        raise HTTPException(400, f"sampleRate debe ser {SAMPLE_RATES}")
    if len(dataset) < 3:
        raise HTTPException(400, "minimo 3 WAVs de entrenamiento")
    if len(dataset) > MAX_FILES:
        raise HTTPException(400, f"maximo {MAX_FILES} WAVs")

    trains_id = db.new_id()
    dataset_urls = []
    for up in dataset:
        if (up.filename or "").lower().endswith(".wav") or \
           up.content_type == "audio/x-wav":
            data = up.file.read()
            if not data:
                raise HTTPException(400, f"WAV vacio: {up.filename}")
            dataset_urls.append(
                minio.upload(f"train_datasets/{trains_id}/{db.new_id()}.wav",
                             data, content_type="audio/wav")
            )
        else:
            raise HTTPException(400, f"solo se admiten WAVs ({up.filename})")

    doc = {
        "trains_id": trains_id,
        "infer_type": "VC",
        "train_propietary": request.state.user_id,
        "name": name,
        "status": "pending",
        "dataset_urls": dataset_urls,
        "file_url": None,
        "is_public": True,
        "options": {
            "epochs": epochs,
            "save_every_epoch": max(1, epochs // 10),
            "batch_size": batchSize,
            "sample_rate": sampleRate,
            "rvc_version": RVC_VERSION,
            "f0method": F0METHOD,
            "pitch_guidance": True,
        },
        "job_start_time": datetime.now(timezone.utc),
        "job_end_time": None,
    }
    db.insert("trains", doc)
    # el id real del FUTURO modelo es el trains_id: el cliente seguira el
    # progreso con GET /models/{mascara} (status pending -> completed | error)
    train_mask = db.create_mask(trains_id)
    return {
        "models_id": train_mask,
        "trains_id": train_mask,
        "wavs": len(dataset_urls),
        "status": "pending",
        "job_start_time": doc["job_start_time"],
    }
