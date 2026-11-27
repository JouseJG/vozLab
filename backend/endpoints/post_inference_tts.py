#!/usr/bin/env python3
"""
POST /inference_tts — Sintesis ASINCRONA.

El POST encola la sintesis y devuelve la id del job al instante.
El cliente consulta con GET hasta que status este en "completed" o "error".

Body:
{
  "text": "Hola mundo",
  "voice": "af_sara",          // str: stock o ruta voice card
  "speed": 1.0,                // 0.5-2.0
  "split": "+p",               // "", +p, +punc, +|, +p|
  "vektor": "/storage/v.pt",   // str o None (ruta tensor estilo)
  "phonemes": null,            // str o None (IPA bypass G2P)
  "pitch_shift": 0.0,          // -5..+5 semitonos
  "user_id": "uuid"            // propietario del job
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

from fastapi import APIRouter
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).parent))          # endpoints/
sys.path.insert(0, str(Path(__file__).parent.parent))   # backend/

from infer import synthesize  # noqa: E402
from utils.dbManager import DBManager  # noqa: E402
from utils.minioManager import MinioManager  # noqa: E402

router = APIRouter()
db = DBManager()
minio = MinioManager()


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1)
    voice: str = Field(...)
    user_id: str = Field(...)
    speed: float = Field(1.0, ge=0.5, le=2.0)
    split: str = Field("+p")
    vektor: Optional[str] = None
    phonemes: Optional[str] = None
    pitch_shift: float = Field(0.0, ge=-5, le=5)


def _encode_audio(audio, sr: int) -> bytes:
    import soundfile as sf

    buf = io.BytesIO()
    sf.write(buf, audio, sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()

def _run_synthesis(infers_id: str, req: TTSRequest) -> None:
    """Hilo de fondo: procesa la sintesis y actualiza 'infers' segun avance."""
    db.update("infers", {"infers_id": infers_id}, {"status": "processing"})
    try:
        vektor_tensor = None
        if req.vektor:
            import torch

            vektor_tensor = torch.load(req.vektor, map_location="cpu", weights_only=True)

        audio, sr = synthesize(
            text=req.text,
            voice=req.voice,
            speed=req.speed,
            split=req.split,
            vektor=vektor_tensor,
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

@router.post("/inference_tts")
def post_inference_tts(req: TTSRequest):
    infers_id = db.new_id()
    json = {
        "infers_id": infers_id,
        "infer_type": "TTS",
        "infer_propietary": req.user_id,
        "status": "pending",
        "file_url": None,
        "presigned_url": None,
        "job_start_time": datetime.now(timezone.utc),
        "job_end_time": None,
    }
    db.insert("infers", json)
    db.create_mask(infers_id)

    threading.Thread(target=_run_synthesis, args=(infers_id, req), daemon=True).start()
    json["infers_id"] = db.resolve_id(infers_id, is_mask=False)  # mask_id para el cliente
    json.pop("infer_propietary")
    return json
