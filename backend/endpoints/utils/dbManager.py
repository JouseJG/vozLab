#!/usr/bin/env python3
"""
dbManager.py — Consultas a MongoDB. Usa mongoConnect.
"""

import uuid

from utils.mongoConnect import connect


class DBManager:
    def __init__(self):
        self._conn = connect()

    @property
    def db(self):
        return self._conn.db()

    def col(self, name: str):
        return self.db[name]

    # ------------------------------------------------------------------
    # CRUD generico
    # ------------------------------------------------------------------
    @staticmethod
    def new_id() -> str:
        """Devuelve una UUID nueva para usar como id en cualquier coleccion."""
        return str(uuid.uuid4())

    # def insert(self, collection: str, query: dict) -> str:
    #     """Inserta un documento (debe traer su id/_id). Devuelve su id."""
    #     self.col(collection).insert_one(query)
    #     return query.get("_id") or query.get("id")

    def find(self, collection: str, query: dict) -> dict | None:
        """Busca un documento. Devuelve el primero o None."""
        return self.col(collection).find_one(query)

    def find_all(self, collection: str, query: dict | None = None) -> list[dict]:
        """Busca todos los que coinciden. Devuelve lista."""
        return list(self.col(collection).find(query or {}))

    def count(self, collection: str, query: dict | None = None) -> int:
        """Numero de documentos que coinciden."""
        return self.col(collection).count_documents(query or {})

    def find_page(self, collection: str, query: dict | None = None,
                  sort_by: str = "job_start_time", direction: int = -1,
                  skip: int = 0, limit: int = 20) -> list[dict]:
        """Paginacion: pagina de resultados ordenados."""
        cursor = (self.col(collection)
                  .find(query or {})
                  .sort(sort_by, direction)
                  .skip(skip)
                  .limit(limit))
        return list(cursor)

    def update(self, collection: str, query: dict, new_data: dict) -> int:
        """Actualiza el primer documento que coincide. Devuelve modificados."""
        return self.col(collection).update_one(query, {"$set": new_data}).modified_count

    def delete(self, collection: str, query: dict) -> int:
        """Borra el primer documento que coincide. Devuelve borrados."""
        return self.col(collection).delete_one(query).deleted_count

    def create_mask(self, object_id: str) -> str:
        """Crea una mascara (uuid publica) para un object_id real. Devuelve la mascara."""
        mask_id = self.new_id()
        self.col("masks").insert_one({"masks_id": mask_id, "object_id": object_id})
        return mask_id

    def resolve_id(self, id_: str, is_mask: bool) -> str:
        """is_mask=True: id_ es mascara -> devuelve la real.
        is_mask=False: id_ es real -> devuelve su mascara."""
        masks = self.col("masks")
        if is_mask:
            doc = masks.find_one({"masks_id": id_})
            if not doc:
                raise ValueError(f"mascara no encontrada: {id_}")
            return doc["object_id"]
        doc = masks.find_one({"object_id": id_})
        if not doc:
            raise ValueError(f"id real sin mascara: {id_}")
        return doc["masks_id"]
