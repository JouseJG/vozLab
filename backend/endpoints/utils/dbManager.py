#!/usr/bin/env python3
"""
dbManager.py — Consultas a MongoDB. Usa mongoConnect.
"""

from utils.mongoConnect import connect


class DBManager:
    def __init__(self):
        self._conn = connect()

    @property
    def db(self):
        return self._conn.db()

    def col(self, name: str):
        return self.db[name]
