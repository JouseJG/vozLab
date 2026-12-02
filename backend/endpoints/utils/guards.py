#!/usr/bin/env python3
"""
guards.py — Protectores de autorizacion reutilizables en endpoints.
"""

from fastapi import HTTPException, Request


def require_admin(request: Request) -> str:
    """Lanza 403 si el usuario de la apikey no es admin. Devuelve user_id."""
    if not getattr(request.state, "is_admin", False):
        raise HTTPException(403, "se requiere rol de administrador")
    return request.state.user_id


def require_user(request: Request) -> str:
    """Devuelve el user_id autenticado (api key o sesion). Lanza 401 si no hay."""
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(401, "autenticacion requerida")
    return user_id
