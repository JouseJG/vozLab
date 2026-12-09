"""Tests unitarios de la capa de auth (security) y del ensamblado de rutas.

No tocan Mongo real: la conexion se simula con MagicMock (como test_smoke).
"""

import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

BACKEND = Path(__file__).parent.parent


@pytest.fixture
def security(monkeypatch):
    monkeypatch.setattr("pymongo.MongoClient", MagicMock())
    sys.path.insert(0, str(BACKEND / "endpoints"))
    import utils.security as sec
    return sec


def test_hash_verify_roundtrip(security):
    h = security.hash_password("secreta123")
    assert h.startswith("$2")
    assert security.verify_password({"passwordHash": h}, "secreta123")
    assert not security.verify_password({"passwordHash": h}, "mala")


def test_legacy_sha256_still_verifies(security):
    import hashlib
    salt = "abc"
    legacy = hashlib.sha256((salt + "viejita").encode()).hexdigest()
    doc = {"passwordHash": legacy, "passwordSalt": salt}
    assert security.verify_password(doc, "viejita")
    assert not security.verify_password(doc, "otra")
    assert security.needs_upgrade(doc)


def test_bcrypt_no_needs_upgrade(security):
    h = security.hash_password("x")
    assert not security.needs_upgrade({"passwordHash": h})


def test_jwt_roundtrip(security):
    tok = security.create_token("user-1", True)
    payload = security.decode_token(tok)
    assert payload["sub"] == "user-1"
    assert payload["adm"] is True


def test_jwt_invalid_is_none(security):
    assert security.decode_token(None) is None
    assert security.decode_token("no-es-un-jwt") is None


def test_api_key_prefixed(security):
    k = security.gen_api_key()
    assert k.startswith("voz_")
    assert len(k) > 20


def test_mailer_disabled_sin_host(monkeypatch):
    monkeypatch.delenv("SMTP_HOST", raising=False)
    sys.path.insert(0, str(BACKEND / "endpoints"))
    from utils import mailer

    assert mailer.disponible() is False
    # con SMTP vacio no intenta conectar y devuelve False
    assert mailer.enviar_para("x@y.com", "asunto", "texto") is False
    assert mailer.notificar_alta("x@y.com", "X", "pass", "voz_abc") is False


def test_routes_registered(monkeypatch):
    """Al importar main (con Mongo simulado) las nuevas rutas existen."""
    monkeypatch.setattr("pymongo.MongoClient", MagicMock())
    monkeypatch.setattr("endpoints.utils.mongoConnect.MongoConnector._instance", None)
    sys.path.insert(0, str(BACKEND))
    import importlib
    main = importlib.import_module("main")

    paths = set(main.app.openapi()["paths"].keys())
    for expected in ("/auth/login", "/auth/me", "/auth/request", "/auth/password",
                     "/me/keys", "/admin/requests", "/admin/inference", "/admin/logs",
                     "/admin/models"):
        assert expected in paths, f"falta la ruta {expected}"
