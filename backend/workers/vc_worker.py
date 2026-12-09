#!/usr/bin/env python3
"""
vc_worker.py — Worker FIFO de conversion vocal (VC).

Procesa jobs 'infers' de tipo VC: descarga pesos (.pth/.index) y el audio
de entrada de MinIO, ejecuta RVC (vc_inference) y sube el wav convertido.

RVC usa rutas RELATIVAS al CWD (rvc/configs/*.json, hubert_base.pt, rmvpe.pt)
y estado GLOBAL por proceso, por eso:
  - hacemos chdir a RVC-Core antes de importar/inferir
  - el worker es mono-hilo y secuencial (una conversion por vez)
"""

import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).parent.parent
sys.path.insert(0, str(BACKEND))

RVC_CORE = BACKEND / "RVC-Core"
sys.path.insert(0, str(RVC_CORE))

from workers import runner
from endpoints.utils.minioManager import MinioManager

minio = MinioManager()

DEFAULTS = {"index_rate": 0.76, "rms_mix_rate": 1.0, "filter_radius": 3}


def _fetch(url: str, workdir: Path, name: str) -> str | None:
    if not url:
        return None
    target = workdir / name
    target.write_bytes(minio.download(url))
    return str(target)


def process_job(job: dict) -> dict:
    os.chdir(RVC_CORE)
    from utils_inference import vc_inference

    model_id = job.get("models_id")
    if not model_id:
        raise ValueError("job sin models_id")
    model = runner.db.find("models", {"models_id": model_id})
    if not model or model.get("model_type") != "VC":
        raise ValueError("modelo VC no existe")
    if not model.get("file_vc_model_url"):
        raise ValueError("modelo sin pesos (.pth)")

    source_url = job.get("source_file_url")
    if not source_url:
        raise ValueError("job sin source_file_url (audio de entrada)")

    opts = job.get("options", {}) or {}
    index_rate = float(opts.get("index_rate", DEFAULTS["index_rate"]))
    rms_mix_rate = float(opts.get("rms_mix_rate", DEFAULTS["rms_mix_rate"]))
    filter_radius = int(opts.get("filter_radius", DEFAULTS["filter_radius"]))

    workdir = Path(tempfile.mkdtemp(prefix=f"vozlab_vc_{model['models_id'][:8]}_"))
    try:
        pth = _fetch(model.get("file_vc_model_url"), workdir, "model.pth")
        index_path = _fetch(model.get("file_vc_index_url"), workdir, "index.index") or ""

        in_wav = workdir / "input.wav"
        in_wav.write_bytes(minio.download(source_url))
        out_wav = workdir / "output.wav"

        # vc_inference pasa f0up_key=0 hardcodeado: sin transposicion por ahora
        vc_inference(
            input_path=str(in_wav),
            output_path=str(out_wav),
            pth_path=pth,
            index_path=index_path,
            export_format="WAV",
            index_rate=index_rate,
            rms_mix_rate=rms_mix_rate,
            filter_radius=filter_radius,
        )

        if not out_wav.exists() or out_wav.stat().st_size == 0:
            raise RuntimeError("la conversion no genero audio")

        object_name = f"inferences/{job['infers_id']}.wav"
        file_url = minio.upload(object_name, out_wav.read_bytes(),
                                content_type="audio/wav")
        return {"file_url": file_url}
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Worker FIFO VC")
    parser.add_argument("--limit", type=int, default=None,
                        help="num maximo de jobs (None = infinito)")
    runner.run(process_job, types=("VC",), limit=parser.parse_args().limit)
