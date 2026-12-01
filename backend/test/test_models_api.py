"""Tests de integracion de GET /models y GET /models/{id}.

Usan el servidor externo si TEST_API_URL esta definido (recomendado:
arranca `python3 main.py` y pasa su apikey). Requiere MinIO + Mongo up.
"""

import os

import httpx
import pytest

API_KEY = os.getenv("TEST_API_KEY")
BASE_URL = None  # la pone el fixture api_server
HEADERS = {"x-api-key": API_KEY}

PUBLIC_FIELDS = {"models_id", "name", "model_type", "is_public", "lang", "status"}



@pytest.fixture(scope="module")
def kokoro_mask(mongo):
    """Mascara de la voz stock af_heart."""
    doc = mongo.models.find_one({"file_tts_url": "voices/af_heart.pt"})
    if not doc:
        pytest.fail("modelo por defecto af_heart no registrado")
    return mongo.masks.find_one({"object_id": doc["models_id"]})["masks_id"]


@pytest.mark.integration
class TestModels:
    def test_reject_no_key(self, api_server):
        assert httpx.get(f"{api_server}/models", timeout=10).status_code == 403

    def test_list_structure(self, api_server):
        res = httpx.get(f"{api_server}/models", headers=HEADERS, timeout=10)
        assert res.status_code == 200
        body = res.json()
        assert set(body) == {"page", "limit", "total", "pages", "items"}
        assert body["total"] >= 54

    def test_only_public_fields(self, api_server):
        res = httpx.get(f"{api_server}/models", headers=HEADERS, timeout=10)
        for item in res.json()["items"]:
            assert set(item) == PUBLIC_FIELDS
            assert "model_propietary" not in item
            assert "file_tts_url" not in item
            assert "is_kokoro" not in item

    def test_filter_type(self, api_server):
        res = httpx.get(f"{api_server}/models", headers=HEADERS,
                        params={"type": "TTS"}, timeout=10)
        assert res.status_code == 200
        assert all(i["model_type"] == "TTS" for i in res.json()["items"])

        res = httpx.get(f"{api_server}/models", headers=HEADERS,
                        params={"type": "VC"}, timeout=10)
        assert all(i["model_type"] == "VC" for i in res.json()["items"])

    def test_filter_bad_type_422(self, api_server):
        res = httpx.get(f"{api_server}/models", headers=HEADERS,
                        params={"type": "otro"}, timeout=10)
        assert res.status_code == 422

    def test_sort_by_name(self, api_server):
        res = httpx.get(f"{api_server}/models", headers=HEADERS,
                        params={"sort": "asc", "limit": 10}, timeout=10)
        names = [i["name"] for i in res.json()["items"]]
        assert names == sorted(names)

    def test_detail_by_mask(self, api_server, kokoro_mask):
        res = httpx.get(f"{api_server}/models/{kokoro_mask}", headers=HEADERS, timeout=10)
        assert res.status_code == 200
        doc = res.json()
        assert doc["models_id"] == kokoro_mask
        assert doc["model_type"] == "TTS"
        assert doc["lang"] == "a"
        assert doc["status"] == "completed"

    def test_detail_unknown_404(self, api_server):
        res = httpx.get(f"{api_server}/models/no-existe", headers=HEADERS, timeout=10)
        assert res.status_code == 404

    def test_real_id_not_exposed_as_mask(self, api_server, mongo):
        """La id real NO debe servir: solo mascaras."""
        doc = mongo.models.find_one({"file_tts_url": "voices/af_heart.pt"})
        res = httpx.get(f"{api_server}/models/{doc['models_id']}", headers=HEADERS, timeout=10)
        assert res.status_code == 404

    def test_pagination_no_overlap(self, api_server):
        p1 = httpx.get(f"{api_server}/models", headers=HEADERS,
                       params={"page": 1, "limit": 5}, timeout=10).json()
        p2 = httpx.get(f"{api_server}/models", headers=HEADERS,
                       params={"page": 2, "limit": 5}, timeout=10).json()
        assert p1["total"] == p2["total"]
        assert not ({i["models_id"] for i in p1["items"]}
                    & {i["models_id"] for i in p2["items"]})

    def test_search_by_name(self, api_server):
        res = httpx.get(f"{api_server}/models", headers=HEADERS,
                        params={"search": "japones"}, timeout=10)
        assert res.status_code == 200
        items = res.json()["items"]
        assert len(items) >= 4  # 5 voces jp (alpha/gongitsune/nezumi/tebukuro/kumo)
        assert all("japones" in i["name"].lower() for i in items)

    def test_search_case_insensitive(self, api_server):
        a = httpx.get(f"{api_server}/models", headers=HEADERS,
                      params={"search": "JAPONES"}, timeout=10).json()
        b = httpx.get(f"{api_server}/models", headers=HEADERS,
                      params={"search": "japones"}, timeout=10).json()
        assert a["total"] == b["total"] > 0

    def test_search_regex_injected_is_literal(self, api_server):
        """Caracteres regex en 'search' no deben romper ni inyectar."""
        res = httpx.get(f"{api_server}/models", headers=HEADERS,
                        params={"search": "a.*z"}, timeout=10)
        assert res.status_code == 200
        assert res.json()["total"] == 0  # nada se llama literal 'a.*z'

    def test_search_empty_422(self, api_server):
        res = httpx.get(f"{api_server}/models", headers=HEADERS,
                        params={"search": ""}, timeout=10)
        assert res.status_code == 422

    def test_search_privado_ajeno_no_aparece(self, api_server, mongo):
        """Un modelo privado de otro usuario no sale ni buscando por su nombre."""
        import uuid

        priv = str(uuid.uuid4())
        mongo.models.insert_one({
            "models_id": priv, "name": "Privado ajenisimo", "model_type": "TTS",
            "model_propietary": "otro-usuario-xyz", "is_public": False,
            "lang": "a", "status": "completed", "file_tts_url": "voices/x.pt",
        })
        try:
            res = httpx.get(f"{api_server}/models", headers=HEADERS,
                            params={"search": "ajenisimo"}, timeout=10)
            assert res.status_code == 200
            assert res.json()["total"] == 0
        finally:
            mongo.models.delete_many({"model_propietary": "otro-usuario-xyz"})

    def test_search_combinado_con_type(self, api_server):
        """search + type se aplican a la vez (no se anulan)."""
        res = httpx.get(f"{api_server}/models", headers=HEADERS,
                        params={"search": "ingles", "type": "TTS"}, timeout=10)
        assert res.status_code == 200
        assert res.json()["total"] > 0
        res = httpx.get(f"{api_server}/models", headers=HEADERS,
                        params={"search": "ingles", "type": "VC"}, timeout=10)
        assert res.json()["total"] == 0
