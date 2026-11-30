"""Fixtures comunes para los tests."""

import socket
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from dotenv import load_dotenv

BACKEND = Path(__file__).parent.parent
load_dotenv(BACKEND / ".env")
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "endpoints"))


def mongo_available() -> bool:
    try:
        socket.create_connection(("localhost", 27017), timeout=1).close()
        return True
    except OSError:
        return False


@pytest.fixture(scope="session")
def mongo_up():
    if not mongo_available():
        pytest.skip("Mongo no esta en localhost:27017 (docker compose up -d mongo)")


@pytest.fixture
def mock_mongo():
    """Simula pymongo.MongoClient: no abre red (prueba logica sin servidor)."""
    with patch("pymongo.MongoClient", MagicMock()) as client:
        yield client
