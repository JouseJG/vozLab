from slowapi import Limiter
from fastapi import Request


def _limiter_key(request: Request):
    """Limite por usuario autenticado; en rutas publicas (login, alta) por IP."""
    user_id = getattr(request.state, "user_id", None)
    if user_id:
        return user_id
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


limiter = Limiter(key_func=_limiter_key)
