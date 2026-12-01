from slowapi import Limiter
from fastapi import Request

def _limiter_get_user_id(request: Request):
    return request.state.user_id

limiter = Limiter(key_func=_limiter_get_user_id)