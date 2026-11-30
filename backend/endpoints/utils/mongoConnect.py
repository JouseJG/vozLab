#!/usr/bin/env python3
"""
mongoConnect.py — Conexión única a MongoDB + verificación de colecciones.

Devuelve un cliente singleton para el dbManager.
"""

import os

from pymongo import MongoClient
from pymongo.errors import CollectionInvalid, ConnectionFailure, ServerSelectionTimeoutError

MONGO_URI = lambda: os.getenv("MONGO_URI", "mongodb://localhost:27017/")
MONGO_DB = lambda: os.getenv("MONGO_DB", "vozlab")

COLLECTIONS = {
    "models": [("models_id", 1)],
    "users": [("users_id", 1), ("email", 1)],
    "infers": [("infers_id", 1), ("job_start_time", -1)],
    "masks": [("masks_id", 1), ("object_id", 1)],
    "api_keys": [("key", 1)],
    "log_requests": [("user_id", 1), ("endpoint", 1)],
}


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
            else:
                print(f"[INIT] coleccion existente: {name}")
            for field, direction in indexes:
                db[name].create_index([(field, direction)], unique=(field.endswith("_id")))

    def _create_admin(self, db) -> None:
        """Crea el usuario admin inicial (is_admin=True) + su api key."""
        import hashlib
        import secrets
        import uuid
        from datetime import datetime, timezone

        password = os.getenv("ADMIN_PASSWORD", "admin")
        salt = secrets.token_hex(16)
        pw_hash = hashlib.sha256((salt + password).encode()).hexdigest()
        users_id = str(uuid.uuid4())
        api_key = secrets.token_hex(20)

        db["users"].insert_one({
            "users_id": users_id,
            "email": "admin@vozlab.local",
            "name": "admin",
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
            "passwordHash": pw_hash,
            "passwordSalt": salt,
            "is_admin": True,
        })
        db["api_keys"].insert_one({"key": api_key, "user_id": users_id})
        print(f"[INIT] usuario admin creado (apikey: {api_key})")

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
