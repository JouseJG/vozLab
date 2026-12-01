#!/usr/bin/env python3
"""
POST /train_voice — Entrenamiento de VOZ Kokoro ASINCRONO (multipart).

Encola un job de entrenamiento en la coleccion 'trains' (infer_type=TTS)
y devuelve al instante la mascara del FUTURO modelo. El worker
train_tts_worker entrena (hidude562/kokoro-finetune), sube la voice card
a MinIO y actualiza el doc 'models'.

Progreso: GET /models/{mascara} (status pending|processing|completed|error).

Parametros (query):
  name         str    nombre legible de la voz
  lang         str    codigo ISO 639-1 (def: prefijo de initVoice)
  initVoice    str    voz stock de partida (def af_heart)
  steps        int 100-20000 (def 4000)
  adv          bool   discriminador adversarial (def false)

Archivo (multipart, repetible):
  dataset      file(s)  WAVs de la voz (solo audio/x-wav)

CPU: muy lento. Recomendable GPU (ver ReadmeTrain.md).
"""

import re
from datetime import datetime, timezone

from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile

from .utils.limiter import limiter
from .utils.dbManager import DBManager
from .utils.minioManager import MinioManager

router = APIRouter()
db = DBManager()
minio = MinioManager()

MAX_FILES = 500
INIT_VOICES = re.compile(r"^(af|am|bf|bm|e[fms]|h[fi]|i[fm]|j[fm]|o[pm]|p[fm]|r[fs]|z[fm])_\w+$")


@router.post("/train_voice")
@limiter.limit("5/minute")
def post_train_voice(
    request: Request,
    dataset: list[UploadFile] = File(...),
    name: str = Query(..., min_length=1, max_length=100),
    lang: str | None = Query(None, min_length=1, max_length=2,
                             pattern="^[a-zA-Z]+$"),
    initVoice: str = Query("af_heart"),
    steps: int = Query(4000, ge=100, le=20000),
    adv: bool = Query(False),
):
    if not INIT_VOICES.match(initVoice):
        raise HTTPException(400, "initVoice invalida (ej. af_heart)")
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
        "infer_type": "TTS",
        "train_propietary": request.state.user_id,
        "name": name,
        "lang": (lang or initVoice[:1]).lower(),
        "status": "pending",
        "dataset_urls": dataset_urls,
        "file_url": None,
        "is_public": True,
        "options": {
            "init_voice": initVoice,
            "steps": steps,
            "grad_accum": 8,
            "max_frames": 160,
            "adv": bool(adv),
        },
        "job_start_time": datetime.now(timezone.utc),
        "job_end_time": None,
    }
    db.insert("trains", doc)
    # el id real del FUTURO modelo es el trains_id: el cliente seguira el
    # progreso con GET /models/{mascara} (status pending -> completed | error)
    mask_id = db.create_mask(trains_id)
    return {
        "models_id": mask_id,
        "trains_id": mask_id,
        "wavs": len(dataset_urls),
        "status": "pending",
        "job_start_time": doc["job_start_time"],
    }
