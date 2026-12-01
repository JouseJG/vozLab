#!/usr/bin/env python3
"""
runner.py — Bucle compartido de los workers FIFO.

Ciclo:
  1. reconciliar jobs 'processing' colgados (worker muerto)
  2. claim_next() atomico del job 'pending' mas antiguo del tipo(s) dados
  3. process_job(job) -> devuelve dict con campos para 'completed'
     (ej. {"file_url": ...}); lanzar excepcion => 'error'
  4. finish()

Los workers concretos (tts_worker, vc_worker) solo implementan process_job().
"""

import os
import signal
import socket
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Iterable

BACKEND = Path(__file__).parent.parent
sys.path.insert(0, str(BACKEND))

from dotenv import load_dotenv
load_dotenv(BACKEND / ".env")

from endpoints.utils.dbManager import DBManager

WORKER_ID = socket.gethostname()
STALE_SECONDS = int(os.getenv("WORKER_STALE_SECONDS", "600"))
MAX_RETRIES = int(os.getenv("WORKER_MAX_RETRIES", "2"))
POLL_MS = int(os.getenv("WORKER_POLL_MS", "100"))
COLLECTION = "infers"

db = DBManager()
RUNNING = True


def _shutdown(sig, _frame):
    global RUNNING
    print(f"\n[{WORKER_ID}] senal {sig}: terminando tras el job actual...")
    RUNNING = False


def run(process_job: Callable[[dict], dict | None],
        types: Iterable[str], limit: int | None = None,
        collection: str = COLLECTION, id_field: str = "infers_id") -> None:
    """Bucle principal. process_job devuelve campos extra para el finish."""
    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGTERM, _shutdown)
        signal.signal(signal.SIGINT, _shutdown)

    types = tuple(types)
    done = 0
    print(f"[{WORKER_ID}] escuchando {types} en {collection} "
          f"(stale={STALE_SECONDS}s poll={POLL_MS}ms)")

    while RUNNING and (limit is None or done < limit):
        stale = db.reclaim_stale(collection, STALE_SECONDS, MAX_RETRIES)
        if stale:
            print(f"[{WORKER_ID}] reencolados: {stale}")

        job = db.claim_next(collection, WORKER_ID, types, id_field=id_field)
        if not job:
            time.sleep(POLL_MS / 1000.0)
            continue

        job_id = job[id_field]
        print(f"[{WORKER_ID}] job {job_id} ({job['infer_type']})")
        try:
            extra = process_job(job) or {}
            db.finish(collection, job_id, "completed", extra, id_field=id_field)
            done += 1
        except Exception as exc:
            db.finish(collection, job_id, "error",
                      {"file_url": f"error: {exc}"}, id_field=id_field)
            print(f"[{WORKER_ID}] job {job_id} fallo: {exc}")

    print(f"[{WORKER_ID}] parado tras {done} job(s)")
