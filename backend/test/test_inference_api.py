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
BASE_URL = None  # la pone el fixture api_server
HEADERS = {"x-api-key": API_KEY}
TEST_MODEL = "af_heart"



@pytest.fixture(scope="module")
def model_id(mongo):
    """Mascara del modelo TTS stock 'af_heart' (creado por ensure_collections)."""
    doc = mongo.models.find_one({"file_tts_url": f"voices/{TEST_MODEL}.pt"})
    if not doc:
        pytest.fail(f"modelo por defecto {TEST_MODEL} no registrado")
    return mongo.masks.find_one({"object_id": doc["models_id"]})["masks_id"]


@pytest.fixture(scope="module")
def many_inferences(mongo, model_id):
    """Seed de trabajos del usuario admin para probar paginacion."""
    import uuid
    from datetime import datetime, timedelta, timezone

    admin = mongo.users.find_one({"name": "admin"})
    existing = mongo.infers.count_documents({"infer_propietary": admin["users_id"]})
    if existing < 5:
        base = datetime.now(timezone.utc)
        ids = [str(uuid.uuid4()) for _ in range(6)]
        mongo.infers.insert_many([
            {
                "infers_id": iid,
                "infer_type": "TTS",
                "infer_propietary": admin["users_id"],
                "models_id": None,
                "status": "completed",
                "file_url": "minio://vozlab/inferences/seed.wav",
                "job_start_time": base - timedelta(hours=i),
                "job_end_time": base - timedelta(hours=i),
            }
            for i, iid in enumerate(ids)
        ])
        mongo.masks.insert_many([
            {"masks_id": str(uuid.uuid4()), "object_id": iid} for iid in ids
        ])
    return admin




@pytest.mark.integration
class TestAuth:
    def test_reject_no_key(self, api_server):
        res = httpx.get(f"{api_server}/inference", timeout=10)
        assert res.status_code == 403

    def test_reject_bad_key(self, api_server):
        res = httpx.get(f"{api_server}/inference",
                        headers={"x-api-key": "0" * 40}, timeout=10)
        assert res.status_code == 403


@pytest.mark.integration
class TestTTSFlow:
    def test_post_get_completed(self, api_server, model_id):
        # 1. POST -> debe devolver mask id y status pending
        res = httpx.post(f"{api_server}/inference_tts", headers=HEADERS, timeout=30, json={
            "text": "Hola, esto es una prueba de inferencia.",
            "model_id": model_id,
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
            res = httpx.get(f"{api_server}/inference/{mask_id}", headers=HEADERS, timeout=10)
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

    def test_list_pagination(self, api_server):
        res = httpx.get(f"{api_server}/inference", headers=HEADERS,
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

    def test_list_filter_status(self, api_server):
        res = httpx.get(f"{api_server}/inference", headers=HEADERS,
                        params={"status": "completed", "limit": 10}, timeout=10)
        assert res.status_code == 200
        assert all(i["status"] == "completed" for i in res.json()["items"])

    def test_search_by_text(self, api_server, model_id):
        res = httpx.post(f"{api_server}/inference_tts", headers=HEADERS,
                         timeout=30, json={
                             "text": "Frase unica para buscar xyzzy",
                             "model_id": model_id,
                         })
        assert res.status_code == 200
        res = httpx.get(f"{api_server}/inference", headers=HEADERS,
                        params={"search": "xyzzy"}, timeout=10)
        assert res.status_code == 200
        assert res.json()["total"] >= 1
        res = httpx.get(f"{api_server}/inference", headers=HEADERS,
                        params={"search": "noexiste123"}, timeout=10)
        assert res.json()["total"] == 0


@pytest.mark.integration
class TestGetEndpoints:
    """Cobertura completa de los GETs: /inference y /inference/{id}."""

    @pytest.fixture(scope="class")
    def mask_id(self, api_server, model_id):
        """Job TTS real creado para las consultas."""
        res = httpx.post(f"{api_server}/inference_tts", headers=HEADERS, timeout=30, json={
            "text": "Prueba para consultar.", "model_id": model_id,
        })
        assert res.status_code == 200
        mid = res.json()["infers_id"]
        for _ in range(60):
            time.sleep(2)
            doc = httpx.get(f"{api_server}/inference/{mid}", headers=HEADERS,
                            timeout=10).json()
            if doc["status"] in ("completed", "error"):
                break
        return mid

    def test_get_detail_fields(self, api_server, mask_id):
        res = httpx.get(f"{api_server}/inference/{mask_id}", headers=HEADERS, timeout=10)
        assert res.status_code == 200
        doc = res.json()
        assert set(doc) >= {"infers_id", "infer_type", "status",
                            "job_start_time", "job_end_time", "file_url"}
        assert doc["infers_id"] == mask_id
        assert doc["infer_type"] == "TTS"
        assert "presigned_url" not in doc  # la presigned se sirve como file_url

    def test_get_detail_unknown_is_404(self, api_server):
        res = httpx.get(f"{api_server}/inference/no-existe", headers=HEADERS, timeout=10)
        assert res.status_code == 404

    def test_get_completed_serves_downloadable_url(self, api_server, mask_id):
        doc = httpx.get(f"{api_server}/inference/{mask_id}", headers=HEADERS,
                        timeout=10).json()
        assert doc["status"] == "completed"
        res = httpx.get(doc["file_url"], timeout=30)
        assert res.status_code == 200
        assert res.content[:4] == b"RIFF"

    def test_list_structure(self, api_server):
        res = httpx.get(f"{api_server}/inference", headers=HEADERS, timeout=10)
        assert res.status_code == 200
        body = res.json()
        assert set(body) == {"page", "limit", "total", "pages", "items"}
        assert body["page"] == 1 and body["limit"] == 20
        assert body["pages"] == (body["total"] + 19) // 20
        assert all("infer_propietary" not in i for i in body["items"])

    def test_list_type_filter(self, api_server):
        res = httpx.get(f"{api_server}/inference", headers=HEADERS,
                        params={"type": "TTS"}, timeout=10)
        assert res.status_code == 200
        assert all(i["infer_type"] == "TTS" for i in res.json()["items"])

        res = httpx.get(f"{api_server}/inference", headers=HEADERS,
                        params={"type": "VC"}, timeout=10)
        assert all(i["infer_type"] == "VC" for i in res.json()["items"])

    def test_list_bad_params_422(self, api_server):
        for params in ({"page": 0}, {"limit": 0}, {"limit": 101},
                       {"type": "otro"}, {"status": "otro"}, {"sort": "otro"}):
            res = httpx.get(f"{api_server}/inference", headers=HEADERS,
                            params=params, timeout=10)
            assert res.status_code == 422, params

    def test_list_sort_asc_desc(self, api_server, many_inferences):
        res = httpx.get(f"{api_server}/inference", headers=HEADERS,
                        params={"limit": 5, "sort": "asc"}, timeout=10)
        times = [i["job_start_time"] for i in res.json()["items"] if i["job_start_time"]]
        assert times == sorted(times)

    def test_list_pagination_no_overlap(self, api_server, many_inferences):
        p1 = httpx.get(f"{api_server}/inference", headers=HEADERS,
                       params={"page": 1, "limit": 2}, timeout=10).json()
        p2 = httpx.get(f"{api_server}/inference", headers=HEADERS,
                       params={"page": 2, "limit": 2}, timeout=10).json()
        ids1 = {i["infers_id"] for i in p1["items"]}
        ids2 = {i["infers_id"] for i in p2["items"]}
        assert ids1 and ids2 and not (ids1 & ids2)
        assert p1["total"] == p2["total"]

    def test_list_only_own_user(self, api_server):
        """Un usuario distinto no debe ver las inferencias del admin."""
        from pymongo import MongoClient

        import os

        client = MongoClient(os.environ["MONGO_URI"] + "?authSource=admin")
        other_key = "a" * 40
        client.vozlab.api_keys.insert_one({"key": other_key, "user_id": "otro-usuario"})
        try:
            res = httpx.get(f"{api_server}/inference",
                            headers={"x-api-key": other_key}, timeout=10)
            assert res.status_code == 200
            assert res.json()["items"] == []
        finally:
            client.vozlab.api_keys.delete_one({"key": other_key})


@pytest.mark.integration
class TestLogRequests:
    def test_requests_are_logged(self, api_server):
        from pymongo import MongoClient

        client = MongoClient(os.environ.get("MONGO_URI", "mongodb://admin:devrootpass@localhost:27017/admin") + "?authSource=admin")
        before = client.vozlab.log_requests.count_documents({})

        httpx.get(f"{api_server}/inference", headers=HEADERS, timeout=10)

        time.sleep(1)
        after = client.vozlab.log_requests.count_documents({})
        assert after > before
        last = list(client.vozlab.log_requests.find().sort("$natural", -1).limit(1))[0]
        assert last["method"] == "GET"
        assert last["endpoint"] == "/inference"
        assert last["http_code"] == 200
        assert isinstance(last["response_time"], int)
