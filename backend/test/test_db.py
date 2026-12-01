"""Tests de la capa de datos (mongoConnect + dbManager).

Usan una base de pruebas separada (vozlab_test) para no tocar datos reales.
Requiere Mongo accesible segun el .env.
"""

import os
from unittest.mock import patch

import pytest

DB_TEST = "vozlab_test"


@pytest.fixture(scope="module")
def db():
    from utils.mongoConnect import MongoConnector
    from utils.dbManager import DBManager

    with patch.dict(os.environ, {"MONGO_DB": DB_TEST}):
        MongoConnector._instance = None
        manager = DBManager()
        yield manager
        for name in ("test_docs", "masks"):
            try:
                manager.col(name).drop()
            except Exception:
                pass
        MongoConnector._instance = None


class TestCrud:
    def test_new_id(self, db):
        a, b = db.new_id(), db.new_id()
        assert a != b and len(a) == 36

    def test_insert_find(self, db):
        _id = db.new_id()
        db.insert("test_docs", {"_id": _id, "name": "doc1"})
        assert db.find("test_docs", {"_id": _id})["name"] == "doc1"

    def test_update(self, db):
        _id = db.new_id()
        db.insert("test_docs", {"_id": _id, "name": "viejo"})
        assert db.update("test_docs", {"_id": _id}, {"name": "nuevo"}) == 1
        assert db.find("test_docs", {"_id": _id})["name"] == "nuevo"

    def test_delete(self, db):
        _id = db.new_id()
        db.insert("test_docs", {"_id": _id})
        assert db.delete("test_docs", {"_id": _id}) == 1
        assert db.find("test_docs", {"_id": _id}) is None

    def test_find_page(self, db):
        db.col("test_docs").delete_many({})
        for i in range(5):
            db.insert("test_docs", {"_id": db.new_id(), "n": i})
        page = db.find_page("test_docs", sort_by="n", direction=1, skip=1, limit=2)
        assert [d["n"] for d in page] == [1, 2]
        assert db.count("test_docs") == 5


class TestMasks:
    def test_mask_roundtrip(self, db):
        real = db.new_id()
        mask = db.create_mask(real)
        assert db.resolve_id(mask, is_mask=True) == real
        assert db.resolve_id(real, is_mask=False) == mask

    def test_mask_unknown_raises(self, db):
        with pytest.raises(ValueError):
            db.resolve_id("no-existe", is_mask=True)
        with pytest.raises(ValueError):
            db.resolve_id("no-existe", is_mask=False)


class TestInitAdmin:
    """La creacion de 'users' (cuando no existe) debe generar el admin."""

    def test_ensure_collections_creates_admin(self, db):
        db.col("users").drop()
        db.col("api_keys").drop()
        from utils.mongoConnect import MongoConnector

        conn = MongoConnector()
        conn._client = None  # fuerza reconexon para el entorno patched
        conn.ensure_collections()
        admin = db.find("users", {"name": "admin"})
        assert admin is not None
        assert admin["is_admin"] is True
        assert admin["passwordHash"] and admin["passwordSalt"]
        key = db.find("api_keys", {"user_id": admin["users_id"]})
        assert key is not None and len(key["key"]) == 40

    def test_admin_password_verificable(self, db):
        """passwordHash debe poder verificarse con salt + password."""
        import hashlib

        admin = db.find("users", {"name": "admin"})
        computed = hashlib.sha256((admin["passwordSalt"] + "admin").encode()).hexdigest()
        assert computed == admin["passwordHash"]

    def test_existing_users_no_recreate(self, db):
        """Si 'users' ya existe (con admin), ensure_collections no lo duplica."""
        from utils.mongoConnect import MongoConnector

        conn = MongoConnector()
        conn._client = None
        conn.ensure_collections()
        conn.ensure_collections()  # doble invocation
        assert db.col("users").count_documents({"name": "admin"}) == 1
