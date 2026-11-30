#!/usr/bin/env python3
"""
dbManager.py — Consultas a MongoDB. Usa mongoConnect.
"""

import uuid

from .mongoConnect import connect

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

    def insert(self, collection: str, query: dict) -> str:
        """Inserta un documento (debe traer su id/_id). Devuelve su id."""
        self.col(collection).insert_one(query)
        return query.get("_id") or query.get("id")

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

    # ------------------------------------------------------------------
    # Cola FIFO (sobre 'infers' con status pending/processing)
    # ------------------------------------------------------------------
    def claim_next(self, collection: str, worker_id: str,
                   types: tuple = ("TTS", "VC")) -> dict | None:
        """Pilla el job pendiente mas antiguo (FIFO) de forma atomica.

        El orden se marca por el momento de entrada en cola: no hay que
        reasignar job_start_time (el worker lo pisa al claimar).
        """
        from datetime import datetime, timezone

        from pymongo import ReturnDocument

        return self.col(collection).find_one_and_update(
            {"status": "pending", "infer_type": {"$in": list(types)}},
            {"$set": {
                "status": "processing",
                "worker_id": worker_id,
            }},
            sort=[("job_start_time", 1)],
            return_document=ReturnDocument.AFTER,
        )

    def finish(self, collection: str, infers_id: str, status: str,
               fields: dict | None = None) -> int:
        """Cierra un job: completed|error + campos extra (file_url...).

        job_start_time: si es None (job en cola) lo pone ahora si es completed;
        si viene de un worker, lo deja intacto (ya lo puso el claim).
        """
        from datetime import datetime, timezone

        update = {"status": status, "job_end_time": datetime.now(timezone.utc)}
        update.update(fields or {})
        return self.update(collection, {"infers_id": infers_id}, update)

    def reclaim_stale(self, collection: str, stale_seconds: int,
                      max_retries: int) -> int:
        """Reintegra jobs 'processing' de workers muertos (job_start_time viejo)."""
        from datetime import datetime, timedelta, timezone

        cutoff = datetime.now(timezone.utc) - timedelta(seconds=stale_seconds)
        result = self.col(collection).update_many(
            {"status": "processing", "job_start_time": {"$lt": cutoff}},
            [
                {"$set": {
                    "job_retries": {"$add": [{"$ifNull": ["$job_retries", 0]}, 1]},
                }},
                {"$set": {
                    "status": {"$cond": [
                        {"$gt": ["$job_retries", max_retries]}, "error", "pending"]},
                    "worker_id": None,
                    "job_start_time": None,
                }},
            ],
        )
        return result.modified_count
