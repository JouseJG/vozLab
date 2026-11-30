#!/usr/bin/env python3
"""
tts_worker.py — Worker FIFO de sintesis TTS.

Procesa jobs 'infers' de tipo TTS: resuelve el modelo, sintetiza,
sube el wav a MinIO y devuelve el file_url.
"""

import argparse
import sys
from pathlib import Path

BACKEND = Path(__file__).parent.parent
sys.path.insert(0, str(BACKEND))

from workers import runner
from endpoints.post_inference_tts import _encode_audio, _load_model_spec
from endpoints.utils.minioManager import MinioManager
from tts_core.infer import synthesize

minio = MinioManager()


def process_job(job: dict) -> dict:
    model_id = job.get("models_id")
    if not model_id:
        raise ValueError("job sin models_id")

    model = runner.db.find("models", {"models_id": model_id})
    if not model:
        raise ValueError("modelo no existe")

    opts = job.get("options", {})
    spec, workdir = _load_model_spec(model)
    try:
        kwargs = dict(
            text=job.get("text", ""),
            speed=float(opts.get("speed", 1.0)),
            split=opts.get("split", "+p"),
            phonemes=opts.get("phonemes"),
            pitch_shift=float(opts.get("pitch_shift", 0.0)),
        )
        if isinstance(spec, dict):
            kwargs.update(lang=spec["lang"], weights=spec["weights"])
            audio, sr = synthesize(voice=spec["voice"], **kwargs)
        else:
            audio, sr = synthesize(voice=spec, **kwargs)

        if audio.size == 0:
            raise RuntimeError("el modelo no genero audio")

        data = _encode_audio(audio, sr)
        object_name = f"inferences/{job['infers_id']}.wav"
        file_url = minio.upload(object_name, data, content_type="audio/wav")
        return {"file_url": file_url}
    finally:
        if workdir:
            import shutil

            shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Worker FIFO TTS")
    parser.add_argument("--limit", type=int, default=None,
                        help="num maximo de jobs (None = infinito)")
    runner.run(process_job, types=("TTS",), limit=parser.parse_args().limit)
