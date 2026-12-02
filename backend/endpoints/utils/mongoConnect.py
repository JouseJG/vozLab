#!/usr/bin/env python3
"""
mongoConnect.py — Conexión única a MongoDB + verificación de colecciones.

Devuelve un cliente singleton para el dbManager.
"""

import os

from pymongo import MongoClient
from pymongo.errors import CollectionInvalid, ConnectionFailure, OperationFailure, ServerSelectionTimeoutError

MONGO_URI = lambda: os.getenv("MONGO_URI", "mongodb://localhost:27017/")
MONGO_DB = lambda: os.getenv("MONGO_DB", "vozlab")

UNIQUE_FIELDS = ("models_id", "users_id", "infers_id", "trains_id", "masks_id", "object_id", "key")

COLLECTIONS = {
    "models": [("models_id", 1)],
    "users": [("users_id", 1), ("email", 1)],
    "infers": [("infers_id", 1), ("job_start_time", -1)],
    "trains": [("trains_id", 1), ("job_start_time", -1)],
    "masks": [("masks_id", 1), ("object_id", 1)],
    "api_keys": [("key", 1)],
    "log_requests": [("user_id", 1), ("endpoint", 1)],
    "access_requests": [("email", 1), ("created_at", -1)],
}

# campos NO unicos de cada coleccion (el resto de *_id/clave son unicos)
NON_UNIQUE_INDEX = {"log_requests": {"user_id", "endpoint"}, "infers": {"job_start_time"},
                    "trains": {"job_start_time"}, "access_requests": {"email", "created_at"}}


class MongoConnector:
    """Conexión singleton + creación de colecciones."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._client = None
        return cls._instance

    @staticmethod
    def _uri() -> str:
        uri = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
        if "/admin" in uri and "authSource" not in uri:
            uri = f"{uri}?authSource=admin"
        return uri

    def connect(self) -> MongoClient:
        if self._client is not None:
            return self._client
        try:
            self._client = MongoClient(
                self._uri(),
                serverSelectionTimeoutMS=5000,
            )
            self._client[MONGO_DB()].command({"ping": 1})
        except (ConnectionFailure, ServerSelectionTimeoutError) as exc:
            raise ConnectionError(f"MongoDB no disponible: {exc}") from exc
        return self._client

    def db(self):
        return self.connect()[MONGO_DB()]

    def ensure_collections(self) -> None:
        db = self.db()
        existing = set(db.list_collection_names())
        for name, indexes in COLLECTIONS.items():
            if name not in existing:
                try:
                    db.create_collection(name)
                except CollectionInvalid:
                    pass  # otra instancia la creo primero
                print(f"[INIT] coleccion creada: {name}")
                if name == "users":
                    self._create_admin(db)
                if name == "models":
                    from .modelCatalog import ensure_default_models

                    ensure_default_models(db)
            else:
                print(f"[INIT] coleccion existente: {name}")
            for field, direction in indexes:
                unique = field in UNIQUE_FIELDS and field not in NON_UNIQUE_INDEX.get(name, set())
                self._ensure_index(db[name], field, direction, unique)
            self._ensure_queue_index(db[name], name)

    @staticmethod
    def _ensure_queue_index(collection, name: str) -> None:
        """Indices compuestos de soporte de cola/consultas."""
        if name == "infers":
            collection.create_index(
                [("status", 1), ("job_start_time", 1)],
                name="queue_fifo",
                partialFilterExpression={"status": "pending"},
            )
        elif name == "trains":
            collection.create_index(
                [("status", 1), ("job_start_time", 1)],
                name="queue_fifo",
                partialFilterExpression={"status": "pending"},
            )
        elif name == "log_requests":
            collection.create_index(
                [("created_at", -1)],
                name="recent",
            )
        elif name == "access_requests":
            # evita solicitudes duplicadas pendientes del mismo email
            collection.create_index(
                [("email", 1)],
                name="pending_unique",
                unique=True,
                partialFilterExpression={"status": "pending"},
            )

    @staticmethod
    def _ensure_index(collection, field: str, direction: int, unique: bool) -> None:
        try:
            collection.create_index([(field, direction)], unique=unique)
        except OperationFailure:  # ya existe con otra definicion: re-crear
            try:
                collection.drop_index(f"{field}_1" if direction == 1 else f"{field}_{direction}")
            except Exception:
                pass
            collection.create_index([(field, direction)], unique=unique)

    def _create_admin(self, db) -> None:
        """Crea el usuario admin inicial (is_admin=True) + su api key."""
        import secrets
        import uuid
        from datetime import datetime, timezone

        from .security import hash_password

        password = os.getenv("ADMIN_PASSWORD", "admin")
        users_id = str(uuid.uuid4())
        api_key = "voz_" + secrets.token_hex(20)
        now = datetime.now(timezone.utc)

        db["users"].insert_one({
            "users_id": users_id,
            "email": "admin@vozlab.local",
            "name": "admin",
            "created_at": now,
            "updated_at": now,
            "passwordHash": hash_password(password),
            "is_admin": True,
            "is_active": True,
        })
        db["api_keys"].insert_one({
            "key_id": str(uuid.uuid4()),
            "key": api_key,
            "name": "bootstrap",
            "user_id": users_id,
            "created_at": now,
        })
        print(f"[INIT] usuario admin creado (apikey: {api_key})")
        from .modelCatalog import ensure_default_models

        ensure_default_models(db)

    def close(self) -> None:
        if self._client:
            self._client.close()
            self._client = None


def connect() -> MongoConnector:
    """Devuelve la conexión singleton (singleton)."""
    conn = MongoConnector()
    conn.connect()
    return conn


if __name__ == "__main__":
    conn = connect()
    conn.ensure_collections()
    conn.close()
