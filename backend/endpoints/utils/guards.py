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
