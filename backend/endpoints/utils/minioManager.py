#!/usr/bin/env python3
"""
minioManager.py — Upload + presigned URLs en MinIO.
"""

import io
import os

from minio import Minio

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")
MINIO_SECURE = os.getenv("MINIO_SECURE", "false") == "true"
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "vozlab")

EXPIRY_HOURS = 5


class MinioManager:
    def __init__(self):
        self._client = Minio(
            MINIO_ENDPOINT,
            access_key=MINIO_ACCESS_KEY,
            secret_key=MINIO_SECRET_KEY,
            secure=MINIO_SECURE,
        )
        if not self._client.bucket_exists(MINIO_BUCKET):
            self._client.make_bucket(MINIO_BUCKET)

    def upload(self, object_name: str, data: bytes, content_type: str = "audio/wav") -> str:
        """Sube bytes al bucket. Devuelve la url interna (path del objeto)."""
        self._client.put_object(
            MINIO_BUCKET, object_name, io.BytesIO(data), len(data), content_type=content_type
        )
        return f"minio://{MINIO_BUCKET}/{object_name}"

    def download(self, file_url: str) -> bytes:
        """Descarga el objeto cuyo file_url interno guardamos en la BD."""
        object_name = file_url.removeprefix(f"minio://{MINIO_BUCKET}/")
        response = None
        try:
            response = self._client.get_object(MINIO_BUCKET, object_name)
            return response.read()
        finally:
            if response is not None:
                response.close()
                response.release_conn()

    def presigned_url(self, object_name: str) -> str:
        """URL temporal de descarga para el cliente (caduca a las 5h)."""
        from datetime import timedelta

        return self._client.presigned_get_object(
            MINIO_BUCKET, object_name, expires=timedelta(hours=EXPIRY_HOURS)
        )

    def presigned_url_from_file_url(self, file_url: str) -> str:
        """file_url guardado en BD ('minio://bucket/obj') -> presigned nueva."""
        object_name = file_url.removeprefix(f"minio://{MINIO_BUCKET}/")
        return self.presigned_url(object_name)
