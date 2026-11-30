"""Fixtures comunes para los tests."""

import os
import socket
import sys
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import pytest
import uvicorn
from dotenv import load_dotenv

BACKEND = Path(__file__).parent.parent
load_dotenv(BACKEND / ".env")
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "endpoints"))


def mongo_uri() -> str:
    uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017/")
    if "/admin" in uri and "authSource" not in uri:
        uri += "?authSource=admin"
    return uri


@pytest.fixture(scope="session")
def api_server():
    """Servidor uvicorn en puerto libre, o reusa TEST_API_URL si esta definido."""
    if os.getenv("TEST_API_URL"):
        yield os.environ["TEST_API_URL"]
        return

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    sys.path.insert(0, str(BACKEND))
    from main import app

    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = __import__("threading").Thread(target=srv.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            httpx.get(f"{base_url}/openapi.json", timeout=1)
            break
        except Exception:
            time.sleep(0.2)
    else:
        pytest.fail("el servidor de tests no arranco")
    yield base_url
    srv.should_exit = True
    time.sleep(0.5)


@pytest.fixture(scope="session")
def mongo():
    from pymongo import MongoClient

    client = MongoClient(mongo_uri())
    yield client[os.environ.get("MONGO_DB", "vozlab")]
    client.close()
