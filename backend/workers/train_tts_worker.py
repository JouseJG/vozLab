#!/usr/bin/env python3
"""
train_tts_worker.py — Worker FIFO de entrenamiento de VOZ Kokoro.

Procesa jobs 'trains' de tipo TTS (train_voice, hidude562/kokoro-finetune):
descarga los WAVs de MinIO, entrena el voice vector, exporta la voice card
y la sube a MinIO registrando/actualizando el doc 'models'.

Requisitos del entorno: torch, whisper, misaki, espeak-ng + repo
kokoro-finetune (backend/tts_core/kokoro-finetune, se clona solo).
CPU: muy lento (recomendado GPU).
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

BACKEND = Path(__file__).parent.parent
sys.path.insert(0, str(BACKEND))

from workers import runner
from endpoints.utils.minioManager import MinioManager

minio = MinioManager()

TRAIN_SCRIPT = BACKEND / "tts_core" / "train_voice.py"


def _extract_dataset(doc: dict, dest: Path) -> int:
    dest.mkdir(parents=True, exist_ok=True)
    for url in doc.get("dataset_urls", []):
        data = minio.download(url)
        (dest / f"{url.split('/')[-1]}.wav").write_bytes(data)
    return len(list(dest.rglob("*.wav")))


def _sh(cmd: list, cwd: Path) -> None:
    print("$", " ".join(str(c) for c in cmd))
    if subprocess.run(cmd, cwd=cwd).returncode != 0:
        raise RuntimeError(f"fallo: {' '.join(str(c) for c in cmd)}")


def process_job(doc: dict) -> dict:
    opts = doc.get("options", {}) or {}
    trains_id = doc["trains_id"]
    name = doc["trains_id"][:8]
    steps = int(opts.get("steps", 4000))
    grad_accum = int(opts.get("grad_accum", 8))
    max_frames = int(opts.get("max_frames", 160))
    init_voice = opts.get("init_voice", "af_heart")
    lang = doc.get("lang") or init_voice[:1]
    adv = bool(opts.get("adv", False))

    ds_dir = Path(tempfile.mkdtemp(prefix=f"vozlab_tts_{name}_"))
    try:
        n_wavs = _extract_dataset(doc, ds_dir / "dataset")
        if n_wavs == 0:
            raise ValueError("dataset sin WAVs")

        models_id = trains_id  # el id del modelo es el del train
        now = datetime.now(timezone.utc)
        if runner.db.find("models", {"models_id": models_id}):
            runner.db.update("models", {"models_id": models_id},
                             {"status": "processing"})
        else:
            runner.db.insert("models", {
                "models_id": models_id,
                "name": doc.get("name", name),
                "model_type": "TTS",
                "model_propietary": doc.get("train_propietary"),
                "file_tts_url": None,
                "file_vc_model_url": None,
                "file_vc_index_url": None,
                "file_vc_train_index_url": None,
                "is_public": bool(doc.get("is_public", True)),
                "is_kokoro": False,
                "lang": lang,
                "status": "processing",
                "job_start_time": now,
                "job_end_time": None,
            })

        out = ds_dir / "run"
        cmd = [sys.executable, str(TRAIN_SCRIPT),
               "--repo", str(BACKEND / "tts_core" / "kokoro-finetune"),
               "--wav-dir", str(ds_dir / "dataset"),
               "--out", str(out),
               "--init-voice", init_voice,
               "--steps", str(steps),
               "--grad-accum", str(grad_accum),
               "--max-frames", str(max_frames)]
        if adv:
            cmd.append("--adv")
        _sh(cmd, TRAIN_SCRIPT.parent)

        exp_dir = ds_dir / "export"
        _sh([sys.executable, str(TRAIN_SCRIPT),
             "--repo", str(BACKEND / "tts_core" / "kokoro-finetune"),
             "--export", str(out), "--export-dir", str(exp_dir),
             "--lang", lang], TRAIN_SCRIPT.parent)

        pack = exp_dir / out.name
        vjson = json.loads((pack / "voice.json").read_text())
        weights = Path(vjson["weights"])

        voice_pt = minio.upload(f"models_tts/{name}/voice.pt",
                                (pack / "voice.pt").read_bytes())
        weights_url = minio.upload(f"models_tts/{name}/kokoro-finetuned.pth",
                                   weights.read_bytes())

        runner.db.update("models", {"models_id": models_id}, {
            "file_tts_url": voice_pt,
            "weights_url": weights_url,
            "lang": vjson.get("language", lang),
            "status": "completed",
            "job_end_time": datetime.now(timezone.utc),
        })
        return {"file_url": voice_pt}
    finally:
        shutil.rmtree(ds_dir, ignore_errors=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Worker FIFO Train TTS voz")
    parser.add_argument("--limit", type=int, default=None,
                        help="num maximo de jobs (None = infinito)")
    runner.run(process_job, types=("TTS",), limit=parser.parse_args().limit,
               collection="trains", id_field="trains_id")
