#!/usr/bin/env python3
"""
mongoConnect.py — Conexión única a MongoDB + verificación de colecciones.

Devuelve un cliente singleton para el dbManager.
"""

import os

from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
MONGO_DB = os.getenv("MONGO_DB", "vozlab")

COLLECTIONS = (
    "models",
    "users",
    "infers",
    "masks",
    "api_keys",
    "log_requests",
)


class MongoConnector:
    """Conexión singleton + creación de colecciones."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._client = None
        return cls._instance

    def connect(self) -> MongoClient:
        if self._client is not None:
            return self._client
        try:
            self._client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
            self._client.admin.command("ping")
        except (ConnectionFailure, ServerSelectionTimeoutError) as exc:
            raise ConnectionError(f"MongoDB no disponible: {exc}") from exc
        return self._client

    def db(self):
        return self.connect()[MONGO_DB]

    def ensure_collections(self) -> None:
        db = self.db()
        existing = set(db.list_collection_names())
        for name in COLLECTIONS:
            if name not in existing:
                db.create_collection(name)
                print(f"[INIT] coleccion creada: {name}")
            else:
                print(f"[INIT] coleccion existente: {name}")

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
