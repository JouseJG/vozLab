"""Tests de smoke: main.py compila y los modulos importan sin side effects."""

import ast
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

BACKEND = Path(__file__).parent.parent


def _mock_external(monkeypatch):
    """Evita abrir red real al instanciar managers."""
    monkeypatch.setattr("pymongo.MongoClient", MagicMock())


def test_main_compiles():
    src = (BACKEND / "main.py").read_text(encoding="utf-8")
    ast.parse(src)  # no ejecuta, solo AST -> no abre conexion


def test_import_utils(monkeypatch):
    _mock_external(monkeypatch)
    sys.path.insert(0, str(BACKEND / "endpoints"))
    from utils.mongoConnect import MongoConnector  # noqa: F401
    from utils.dbManager import DBManager  # noqa: F401


def test_lifespan_no_fails(monkeypatch):
    """El arranque no debe petar si Mongo simula bien."""
    _mock_external(monkeypatch)
    sys.path.insert(0, str(BACKEND / "endpoints"))
    from utils.mongoConnect import connect, MongoConnector

    MongoConnector._instance = None  # reset para usar el mock
    conn = connect()
    assert conn is not None
