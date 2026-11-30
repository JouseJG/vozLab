"""Tests de integracion: POST /inference_tts y GET /inference.

Arrancan el servidor uvicorn con main.py (autenticacion por apikey real),
lanzan una sintesis de verdad y verifican el ciclo completo:
  pending -> processing -> completed, subida a MinIO y presigned URL.

Necesita: Mongo y MinIO levantados (.env) y el usuario admin con su apikey.

Uso:  .venv/bin/python -m pytest test/test_inference_api.py -m integration
"""
from dotenv import load_dotenv
load_dotenv()

import os
import time
from datetime import datetime, timezone

import httpx
import pytest
import uvicorn

API_KEY = os.getenv("TEST_API_KEY")
BASE_URL = "http://127.0.0.1:8000"
HEADERS = {"x-api-key": API_KEY}


@pytest.fixture(scope="module")
def server():
    """Servidor uvicorn en un hilo, igual que en produccion."""
    import threading

    from main import app

    config = uvicorn.Config(app, host="127.0.0.1", port=8000, log_level="warning")
    srv = uvicorn.Server(config)
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()

    for _ in range(50):
        try:
            httpx.get(f"{BASE_URL}/openapi.json", timeout=1)
            break
        except Exception:
            time.sleep(0.2)
    else:
        pytest.fail("el servidor no arranco")
    yield srv
    srv.should_exit = True
    time.sleep(0.5)


@pytest.mark.integration
class TestAuth:
    def test_reject_no_key(self, server):
        res = httpx.get(f"{BASE_URL}/inference", timeout=10)
        assert res.status_code == 403

    def test_reject_bad_key(self, server):
        res = httpx.get(f"{BASE_URL}/inference",
                        headers={"x-api-key": "0" * 40}, timeout=10)
        assert res.status_code == 403


@pytest.mark.integration
class TestTTSFlow:
    def test_post_get_completed(self, server):
        # 1. POST -> debe devolver mask id y status pending
        res = httpx.post(f"{BASE_URL}/inference_tts", headers=HEADERS, timeout=30, json={
            "text": "Hola, esto es una prueba de inferencia.",
            "voice": "af_heart",
        })
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "pending"
        assert body["infers_id"]
        assert "infer_propietary" not in body
        mask_id = body["infers_id"]

        # 2. GET polling hasta completed/error (sintesis real en CPU puede tardar)
        final = None
        for _ in range(60):  # hasta ~120s
            time.sleep(2)
            res = httpx.get(f"{BASE_URL}/inference/{mask_id}", headers=HEADERS, timeout=10)
            assert res.status_code == 200
            doc = res.json()
            assert doc["status"] in ("pending", "processing", "completed", "error")
            if doc["status"] in ("completed", "error"):
                final = doc
                break
        assert final is not None, "la sintesis no termino a tiempo"
        assert final["status"] == "completed", final.get("file_url")

        # 3. file_url = presigned de MinIO -> se puede descargar
        url = final["file_url"]
        assert url.startswith("http")
        audio = httpx.get(url, timeout=30)
        assert audio.status_code == 200
        assert audio.headers["content-type"].startswith("audio")
        assert audio.content[:4] == b"RIFF"  # cabecera wav

    def test_list_pagination(self, server):
        res = httpx.get(f"{BASE_URL}/inference", headers=HEADERS,
                        params={"page": 1, "limit": 5}, timeout=10)
        assert res.status_code == 200
        body = res.json()
        assert body["page"] == 1 and body["limit"] == 5
        assert isinstance(body["items"], list) and len(body["items"]) >= 1
        item = body["items"][0]
        assert item["infer_type"] == "TTS"
        assert "infer_propietary" not in item
        # el listado solo muestra las del usuario autenticado
        if item["status"] == "completed":
            assert item["file_url"].startswith("http")

    def test_list_filter_status(self, server):
        res = httpx.get(f"{BASE_URL}/inference", headers=HEADERS,
                        params={"status": "completed", "limit": 10}, timeout=10)
        assert res.status_code == 200
        assert all(i["status"] == "completed" for i in res.json()["items"])


@pytest.mark.integration
class TestLogRequests:
    def test_requests_are_logged(self, server):
        from pymongo import MongoClient

        client = MongoClient(os.environ.get("MONGO_URI", "mongodb://admin:devrootpass@localhost:27017/admin") + "?authSource=admin")
        before = client.vozlab.log_requests.count_documents({})

        httpx.get(f"{BASE_URL}/inference", headers=HEADERS, timeout=10)

        time.sleep(1)
        after = client.vozlab.log_requests.count_documents({})
        assert after > before
        last = list(client.vozlab.log_requests.find().sort("$natural", -1).limit(1))[0]
        assert last["method"] == "GET"
        assert last["endpoint"] == "/inference"
        assert last["http_code"] == 200
        assert isinstance(last["response_time"], int)
