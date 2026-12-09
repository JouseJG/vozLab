#!/usr/bin/env python3
"""
train_worker.py — Worker FIFO de entrenamiento VC (RVC).

Procesa jobs 'trains' (infer_type="VC"): descarga el dataset de MinIO,
ejecuta el pipeline RVC (preprocess -> extract -> train -> index) y sube
los artefactos (.pth + .index) registrando el modelo en 'models'.

Igual que el worker VC:
  - chdir a RVC-Core (rutas relativas + estado global)
  - mono-hilo y secuencial: un entrenamiento por vez
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

BACKEND = Path(__file__).parent.parent
sys.path.insert(0, str(BACKEND))

RVC_CORE = BACKEND / "RVC-Core"
sys.path.insert(0, str(RVC_CORE))

from workers import runner
from endpoints.utils.minioManager import MinioManager

minio = MinioManager()

def _ruta_pretrained(version: str, sr: str, pitch: bool) -> tuple[str, str]:
    """Rutas a los pesos preentrenados de RVC segun version/tasa/pitch.

    El repo de assets (jouseJG/RVC-Core) trae f0?G/D32k|40k|48k.pth para v2,
    asi que el usuario puede elegir cualquiera de las tres tasas y se usara su
    pretrain. Si un fichero no existe, devuelve ('', '') para que train.py
    arranque desde cero (sin romper el job).
    """
    prefijo = "f0" if pitch else ""
    k = str(int(sr) // 1000)  # "32000" -> "32"
    base = f"rvc/pretraineds/pretrained_{version}"
    g = f"{base}/{prefijo}G{k}k.pth"
    d = f"{base}/{prefijo}D{k}k.pth"
    if (RVC_CORE / g).exists() and (RVC_CORE / d).exists():
        return (g, d)
    return ("", "")


def _run_train(model_name: str, opts: dict, version: str, sr: str,
               epochs: int, save_every: int, batch_size: int,
               pitch: bool) -> None:
    """Lanza rvc/train/train.py directamente (RVC-Core no se parchea: su
    run_train pasa -pg/-pd vacios y no permitia usar pesos pretrain).

    model_name: nombre del experimento; train.py resuelve logs/{model_name}
    a partir del CWD (RVC-Core), igual que hace utils_training.
    """
    pretrain = _ruta_pretrained(version, sr, pitch)
    cmd = [
        sys.executable, os.path.join("rvc", "train", "train.py"),
        "-se", str(save_every),
        "-te", str(epochs),
        "-pg", pretrain[0],
        "-pd", pretrain[1],
        "-sr", sr,
        "-bs", str(batch_size),
        "-g", "0",
        "-e", model_name,
        "-v", version,
        "-l", "1",
        "-c", "0",
        "-sw", "1",
        "-f0", "1" if pitch else "0",
        "-od", "1",
        "-ot", "50",
    ]
    subprocess.run(cmd, check=True)
    from utils_training import create_index

    create_index(model_name, version)


def _extract_dataset(doc: dict, dest: Path) -> int:
    """Descarga los wavs del dataset a dest. Devuelve cuantos hay."""
    for url in doc.get("dataset_urls", []):
        data = minio.download(url)
        fd, tmp = tempfile.mkstemp(suffix=".zip")
        Path(tmp).write_bytes(data)
        try:
            with zipfile.ZipFile(tmp) as zf:
                zf.extractall(dest)
        except zipfile.BadZipFile:
            data = minio.download(url)
            wname = url.split("/")[-1] or "sample.wav"
            if not wname.lower().endswith(".wav"):
                wname += ".wav"
            dest.mkdir(parents=True, exist_ok=True)
            (dest / wname).write_bytes(data)
    return len(list(dest.rglob("*.wav")))


def _latest(glob_dir: Path, pattern: str) -> Path | None:
    files = sorted(glob_dir.glob(pattern), key=lambda p: p.stat().st_mtime)
    return files[-1] if files else None


def process_job(doc: dict) -> dict:
    os.chdir(RVC_CORE)
    from utils_training import training_preprocess, training_extract

    opts = doc.get("options", {}) or {}
    name = doc["trains_id"][:8]
    sr = str(opts.get("sample_rate", "40000"))
    version = opts.get("rvc_version", "v2")
    epochs = int(opts.get("epochs", 100))
    save_every = max(1, int(opts.get("save_every_epoch", epochs // 10 or 1)))
    batch_size = int(opts.get("batch_size", 4))
    f0method = opts.get("f0method", "rmvpe")
    pitch = bool(opts.get("pitch_guidance", True))

    ds_dir = Path(tempfile.mkdtemp(prefix=f"vozlab_train_{name}_"))
    try:
        n_wavs = _extract_dataset(doc, ds_dir / "dataset")
        if n_wavs == 0:
            raise ValueError("dataset sin WAVs")

        shutil.rmtree(RVC_CORE / "logs" / name, ignore_errors=True)

        training_preprocess(name, str(ds_dir / "dataset"), sr)
        training_extract(name, rvc_version=version, f0method=f0method,
                         sampling_rate=sr)

        _run_train(name, opts, version, sr,
                   epochs, save_every, batch_size, pitch)

        model_dir = RVC_CORE / "logs" / name
        pth = _latest(model_dir, f"{name}_*e_*s.pth")
        if not pth:
            raise RuntimeError("el entrenamiento no dejo pesos (.pth)")
        index = _latest(model_dir, "trained_*.index")
        if not index:
            raise RuntimeError("el entrenamiento no genero indice")

        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)
        models_id = doc["trains_id"]  # el id real del modelo es el del train
        if runner.db.find("models", {"models_id": models_id}):
            runner.db.update("models", {"models_id": models_id},
                             {"status": "processing"})
        else:
            runner.db.insert("models", {
                "models_id": models_id,
                "name": doc.get("name", name),
                "model_type": "VC",
                "model_propietary": doc.get("train_propietary"),
                "file_tts_url": None,
                "file_vc_model_url": None,
                "file_vc_index_url": None,
                "file_vc_train_index_url": None,
                "is_public": bool(doc.get("is_public", True)),
                "is_kokoro": False,
                "lang": doc.get("lang"),
                "status": "processing",
                "job_start_time": now,
                "job_end_time": None,
            })

        pth_url = minio.upload(f"models_vc/{name}.pth", pth.read_bytes())
        index_url = minio.upload(f"models_vc/{name}.index", index.read_bytes())

        runner.db.update("models", {"models_id": models_id}, {
            "name": doc.get("name", name),
            "file_vc_model_url": pth_url,
            "file_vc_index_url": index_url,
            "file_vc_train_index_url": index_url,
            "status": "completed",
            "job_end_time": datetime.now(timezone.utc),
        })
        return {"file_url": pth_url}
    finally:
        shutil.rmtree(ds_dir, ignore_errors=True)
        shutil.rmtree(RVC_CORE / "logs" / name, ignore_errors=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Worker FIFO Train VC")
    parser.add_argument("--limit", type=int, default=None,
                        help="num maximo de jobs (None = infinito)")
    runner.run(process_job, types=("VC",), limit=parser.parse_args().limit,
               collection="trains", id_field="trains_id")
