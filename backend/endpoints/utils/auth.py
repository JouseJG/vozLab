#!/usr/bin/env python3
"""
auth.py — Autenticacion de peticiones (api key O sesion JWT) y cookies.

Lo consume el middleware de main.py. Devuelve el caller resuelto (user_id +
is_admin) o None. La autorizacion por rol se hace luego con guards.
"""

from fastapi import Request, Response

from .dbManager import DBManager
from .security import SESSION_COOKIE, cookie_secure, create_token, decode_token, session_ttl

_db = DBManager()


def resolve_caller(request: Request) -> dict | None:
    """Resuelve quien llama. Prioridad: cabecera x-api-key, luego cookie de sesion.

    Devuelve {'user_id':..., 'is_admin':...} si el usuario existe y esta activo,
    o None si no hay credenciales validas.
    """
    user_id = None

    api_key = request.headers.get("x-api-key")
    if api_key:
        key_doc = _db.find("api_keys", {"key": api_key})
        if key_doc:
            user_id = key_doc.get("user_id")

    if user_id is None:
        payload = decode_token(request.cookies.get(SESSION_COOKIE))
        if payload:
            user_id = payload.get("sub")

    if user_id is None:
        return None

    user = _db.find("users", {"users_id": user_id})
    if not user or user.get("is_active", True) is False:
        return None

    return {"user_id": user_id, "is_admin": bool(user.get("is_admin"))}


def set_session_cookie(response: Response, users_id: str, is_admin: bool) -> None:
    """Fija la cookie de sesion (JWT) httpOnly tras un login correcto."""
    response.set_cookie(
        key=SESSION_COOKIE,
        value=create_token(users_id, is_admin),
        max_age=session_ttl(),
        path="/",
        httponly=True,
        secure=cookie_secure(),
        samesite="lax",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE, path="/")
