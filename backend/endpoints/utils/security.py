#!/usr/bin/env python3
"""
security.py — Hashing de contraseñas, JWT de sesion y helpers de claves.

Autenticacion del navegador: sesion JWT en cookie httpOnly (NO api key).
Uso programatico (API): api key en cabecera 'x-api-key' (los usuarios se la
generan desde su cuenta). Ambos mecanicos coexisten en el middleware.

El hash de contrasena es bcrypt. Se mantiene compatibilidad con el viejo
hash sha256(salt+pw) para migrar usuarios existentes al primer login correcto.
"""

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

JWT_ALG = "HS256"
SESSION_COOKIE = "vozlab_session"


def _secret() -> str:
    """Secreto para firmar JWT. Usa JWT_SECRET; si falta, un fallback de dev."""
    secret = os.getenv("JWT_SECRET")
    if not secret:
        secret = "vozlab-dev-secret-cambia-esto-en-produccion"
    return secret


def session_ttl() -> int:
    """Duracion de la sesion en segundos (defecto 8h)."""
    return int(os.getenv("SESSION_TTL_SECONDS", "28800"))


def cookie_secure() -> bool:
    """Cookie 'Secure' (activar en produccion HTTPS)."""
    return os.getenv("COOKIE_SECURE", "false").lower() in ("1", "true", "yes")


# ----------------------------------------------------------------------
# Contrasenas
# ----------------------------------------------------------------------
def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def _legacy_hash(salt: str, plain: str) -> str:
    """Hash antiguo (sha256 con salt). Solo para verificar/migrar."""
    return hashlib.sha256((salt + plain).encode()).hexdigest()


def verify_password(user_doc: dict, plain: str) -> bool:
    stored = user_doc.get("passwordHash", "")
    if stored.startswith("$2"):  # bcrypt
        try:
            return bcrypt.checkpw(plain.encode(), stored.encode())
        except ValueError:
            return False
    salt = user_doc.get("passwordSalt", "")
    return hmac.compare_digest(stored, _legacy_hash(salt, plain))


def needs_upgrade(user_doc: dict) -> bool:
    """True si el hash almacenado aun es el viejo sha256 (migrar a bcrypt)."""
    return not user_doc.get("passwordHash", "").startswith("$2")


# ----------------------------------------------------------------------
# JWT de sesion
# ----------------------------------------------------------------------
def create_token(users_id: str, is_admin: bool) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": users_id,
        "adm": bool(is_admin),
        "iat": now,
        "exp": now + timedelta(seconds=session_ttl()),
    }
    return jwt.encode(payload, _secret(), algorithm=JWT_ALG)


def decode_token(token: str | None) -> dict | None:
    """Decodifica y valida el JWT. Devuelve el payload o None si es invalido."""
    if not token:
        return None
    try:
        return jwt.decode(token, _secret(), algorithms=[JWT_ALG])
    except jwt.PyJWTError:
        return None


# ----------------------------------------------------------------------
# Claves de usuario
# ----------------------------------------------------------------------
def gen_api_key() -> str:
    """Api key legible con prefijo (facil de identificar como de VozLab)."""
    return "voz_" + secrets.token_hex(20)


def gen_temp_password() -> str:
    """Contrasena temporal legible que el admin comunica al usuario."""
    return secrets.token_urlsafe(9)
