#!/usr/bin/env python3
"""
POST /inference_tts — Sintesis ASINCRONA.

El POST encola la sintesis y devuelve la id del job al instante.
El cliente consulta con GET hasta que status este en "completed" o "error".

Body:
{
  "text": "Hola mundo",
  "model_id": "mask-uuid",     // id (enmascarada) del modelo a usar
  "speed": 1.0,                // 0.5-2.0
  "split": "+p",               // "", +p, +punc, +|, +p|
  "phonemes": null,            // str o None (IPA bypass G2P)
  "pitch_shift": 0.0,          // -5..+5 semitonos
}

El audio se guarda SIEMPRE en wav en MinIO (file_url interno, privado).

Respuesta inmediata:
{ "infers_id": "mask-uuid", "status": "pending", ... }

Estados de 'status': pending -> processing -> completed | error
"""

import io
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from slowapi import Limiter
from .utils.limiter import limiter

from tts_core.infer import synthesize  # noqa: E402
from .utils.dbManager import DBManager  # noqa: E402
from .utils.minioManager import MinioManager  # noqa: E402

router = APIRouter()
db = DBManager()
minio = MinioManager()

WEIGHTS_FILE = "kokoro-finetuned.pth"


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1)
    model_id: str = Field(...)
    speed: float = Field(1.0, ge=0.5, le=2.0)
    split: str = Field("+p")
    phonemes: Optional[str] = None
    pitch_shift: float = Field(0.0, ge=-5, le=5)
    vektor: Optional[str] = None


def _encode_audio(audio, sr: int) -> bytes:
    import soundfile as sf

    buf = io.BytesIO()
    sf.write(buf, audio, sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def _resolve_model(model_id: str, user_id: str) -> dict:
    """Valida que la mascara existe, el modelo es TTS y el usuario puede usarlo."""
    try:
        real_id = db.resolve_id(model_id, True)
    except ValueError:
        raise HTTPException(404, "modelo no encontrado")

    model = db.find("models", {"models_id": real_id})
    if not model or model.get("model_type") != "TTS":
        raise HTTPException(404, "modelo no encontrado")
    if model.get("status") != "completed":
        raise HTTPException(409, "modelo no disponible")
    if not model.get("is_public") and model.get("model_propietary") != user_id:
        raise HTTPException(403, "modelo no accesible")
    return model


def _load_model_spec(model: dict):
    """Convierte el documento 'models' en argumentos para synthesize.

    - Kokoro stock -> voice = nombre HF ('af_heart')
    - Custom (entrenado) -> voz descargada de MinIO + voice card temporal
    """
    if model.get("is_kokoro"):
        return model["file_tts_url"].removeprefix("voices/").removesuffix(".pt"), None

    import tempfile
    from pathlib import Path

    import torch

    data = minio.download(model["file_tts_url"])
    workdir = Path(tempfile.mkdtemp(prefix=f"vozlab_{model['models_id'][:8]}_"))
    voice_file = workdir / "voice.pt"
    voice_file.write_bytes(data)
    weights = None
    if model.get("file_vc_model_url") or model.get("weights_url"):
        weights = workdir / WEIGHTS_FILE
        weights.write_bytes(minio.download(model.get("weights_url", "")))

    pack = torch.load(voice_file, map_location="cpu", weights_only=True)
    return {"voice": pack, "lang": model["lang"], "weights": str(weights) if weights else None}, workdir

def _run_synthesis(infers_id: str, model: dict, req: TTSRequest) -> None:
    """Hilo de fondo: procesa la sintesis y actualiza 'infers' segun avance."""
    db.update("infers", {"infers_id": infers_id}, {"status": "processing"})
    workdir = None
    try:
        spec, workdir = _load_model_spec(model)
        if isinstance(spec, dict):
            audio, sr = synthesize(
                text=req.text,
                voice=spec["voice"],
                lang=spec["lang"],
                weights=spec["weights"],
                speed=req.speed,
                split=req.split,
                phonemes=req.phonemes,
                pitch_shift=req.pitch_shift,
            )
        else:
            audio, sr = synthesize(
                text=req.text,
                voice=spec,
                speed=req.speed,
                split=req.split,
                phonemes=req.phonemes,
                pitch_shift=req.pitch_shift,
            )
        if audio.size == 0:
            raise RuntimeError("el modelo no genero audio")

        data = _encode_audio(audio, sr)
        object_name = f"inferences/{infers_id}.wav"
        file_url = minio.upload(object_name, data, content_type="audio/wav")

        db.update("infers", {"infers_id": infers_id}, {
            "status": "completed",
            "file_url": file_url,
            "job_end_time": datetime.now(timezone.utc),
        })
    except Exception as exc:
        db.update("infers", {"infers_id": infers_id}, {
            "status": "error",
            "file_url": f"error: {exc}",
            "job_end_time": datetime.now(timezone.utc),
        })
    finally:
        if workdir:
            import shutil

            shutil.rmtree(workdir, ignore_errors=True)


@router.post("/inference_tts")
@limiter.limit("10/minute")
def post_inference_tts(request: Request, req: TTSRequest):
    model = _resolve_model(req.model_id, request.state.user_id)
    infers_id = db.new_id()
    doc = {
        "infers_id": infers_id,
        "infer_type": "TTS",
        "infer_propietary": request.state.user_id,
        "models_id": model["models_id"],
        "status": "pending",
        "file_url": None,
        "job_start_time": datetime.now(timezone.utc),
        "job_end_time": None,
    }
    db.insert("infers", doc)
    mask_id = db.create_mask(infers_id)

    threading.Thread(target=_run_synthesis, args=(infers_id, model, req), daemon=True).start()
    return {
        "infers_id": mask_id,
        "infer_type": "TTS",
        "status": "pending",
        "job_start_time": doc["job_start_time"],
    }
