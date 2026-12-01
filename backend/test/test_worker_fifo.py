"""Tests de la cola FIFO de 'infers' (claim / finish / reconciliacion)."""

import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest


@pytest.fixture
def qdb(mongo):
    """Cola de pruebas aislada (coleccion test_infers) con los helpers del DBManager."""
    from endpoints.utils.dbManager import DBManager

    dbm = DBManager()
    dbm.col("test_infers").drop()
    yield dbm
    dbm.col("test_infers").drop()


def seed(dbm, n=3, status="pending", minutes_ago=0):
    """Inserta n jobs con job_start_time creciente."""
    base = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    for i in range(n):
        dbm.insert("test_infers", {
            "infers_id": str(uuid.uuid4()),
            "infer_type": "TTS",
            "infer_propietary": "u-test",
            "models_id": None,
            "status": status,
            "file_url": None,
            "options": {},
            "job_start_time": base + timedelta(minutes=i),
            "job_end_time": None,
        })


class TestFifo:
    def test_claim_order(self, qdb):
        seed(qdb, 3)
        first = qdb.col("test_infers").find({"status": "pending"}).sort("job_start_time", 1)[0]
        job = qdb.claim_next("test_infers", "w1")
        assert job["infers_id"] == first["infers_id"]
        assert job["status"] == "processing"
        assert job["worker_id"] == "w1"

    def test_claim_empty_returns_none(self, qdb):
        assert qdb.claim_next("test_infers", "w1") is None

    def test_two_workers_never_same_job(self, qdb):
        seed(qdb, 2)
        a = qdb.claim_next("test_infers", "wA")
        b = qdb.claim_next("test_infers", "wB")
        assert a and b and a["infers_id"] != b["infers_id"]

    def test_finish_completed(self, qdb):
        seed(qdb, 1)
        job = qdb.claim_next("test_infers", "w1")
        assert qdb.finish("test_infers", job["infers_id"], "completed",
                          {"file_url": "minio://x/y.wav"}) == 1
        doc = qdb.find("test_infers", {"infers_id": job["infers_id"]})
        assert doc["status"] == "completed"
        assert doc["file_url"] == "minio://x/y.wav"
        assert doc["job_end_time"] is not None


class TestReclaim:
    def test_stale_back_to_pending(self, qdb):
        seed(qdb, 1)
        job = qdb.claim_next("test_infers", "w1")
        # simular worker muerto: job_start_time en el pasado
        qdb.update("test_infers", {"infers_id": job["infers_id"]},
                   {"job_start_time": datetime.now(timezone.utc)
                    - timedelta(seconds=30)})
        assert qdb.reclaim_stale("test_infers", stale_seconds=10,
                                 max_retries=2) == 1
        doc = qdb.find("test_infers", {"infers_id": job["infers_id"]})
        assert doc["status"] == "pending"
        assert doc["job_retries"] == 1

    def test_stale_to_error_after_max_retries(self, qdb):
        seed(qdb, 1)
        job = qdb.claim_next("test_infers", "w1")
        qdb.update("test_infers", {"infers_id": job["infers_id"]},
                   {"job_start_time": datetime.now(timezone.utc)
                    - timedelta(seconds=30), "job_retries": 3})
        qdb.reclaim_stale("test_infers", stale_seconds=10, max_retries=2)
        assert qdb.find("test_infers", {"infers_id": job["infers_id"]})["status"] == "error"

    def test_fresh_processing_untouched(self, qdb):
        seed(qdb, 1)
        job = qdb.claim_next("test_infers", "w1")
        assert qdb.reclaim_stale("test_infers", stale_seconds=600,
                                 max_retries=2) == 0
        assert qdb.find("test_infers", {"infers_id": job["infers_id"]})["status"] == "processing"
