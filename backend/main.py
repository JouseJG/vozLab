import json
import time
from dotenv import load_dotenv
load_dotenv()

from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from endpoints.utils.dbManager import DBManager
from endpoints.utils.mongoConnect import connect  # noqa: E402
from endpoints.utils.limiter import limiter
from endpoints.utils.auth import resolve_caller

# ENDPOINTS
from endpoints.auth import router as auth
from endpoints.me import router as me
from endpoints.post_inference_tts import router as post_tts
from endpoints.post_inference_vc import router as post_vc
from endpoints.post_train_vc import router as post_train_vc
from endpoints.get_inference import router as get_inference
from endpoints.get_models import router as get_models
from endpoints.post_user import router as post_user
from endpoints.get_users import router as get_users
from endpoints.admin_requests import router as admin_requests
from endpoints.admin_overview import router as admin_overview
from endpoints.admin_models import router as admin_models

# Rutas publicas (sin api key ni sesion): login y solicitud de cuenta.
# La documentacion de FastAPI (/docs, /redoc, /openapi.json) esta desactivada
# abajo (ver FastAPI(...)) para no exponer los endpoints de admin.
PUBLIC_PATHS = (
    "/auth/login", "/auth/logout", "/auth/request", "/favicon.ico",
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    connect().ensure_collections()
    yield

db = DBManager()

app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@app.middleware("http")
async def authenticate(request: Request, call_next):
    """Autentica con api key (uso API) O con cookie de sesion (web).

    Las rutas publicas se saltean. Si no hay credenciales validas -> 403.
    """
    if request.method == "OPTIONS" or request.url.path.startswith(PUBLIC_PATHS):
        return await call_next(request)

    caller = resolve_caller(request)
    if caller is None:
        return JSONResponse(status_code=403, content={"message": "Forbidden"})

    request.state.user_id = caller["user_id"]
    request.state.is_admin = caller["is_admin"]

    t0 = time.perf_counter()

    # capturar el body ANTES: Starlette lo cachea en _body y la ruta puede releerlo
    body = b""
    if request.method in ("POST", "PUT", "PATCH"):
        try:
            body = await request.body()
        except Exception:
            body = b""

    # procesar la peticion (la ruta puede leer el body aqui)
    response = await call_next(request)

    request_data = None
    if body:
        try:
            request_data = json.loads(body)
        except Exception:
            request_data = body.decode("utf-8", errors="ignore")[:2000]

    db.insert("log_requests", {
        "request_id": db.new_id(),
        "user_id": getattr(request.state, "user_id", None),
        "method": request.method,
        "endpoint": str(request.url.path),
        "request_data": request_data,
        "http_code": int(response.status_code),
        "response_time": int((time.perf_counter() - t0) * 1000),
        "created_at": datetime.now(timezone.utc),
    })
    return response

app.include_router(auth)
app.include_router(me)
app.include_router(post_tts)
app.include_router(post_vc)
app.include_router(post_train_vc)
app.include_router(get_inference)
app.include_router(get_models)
app.include_router(post_user)
app.include_router(get_users)
app.include_router(admin_requests)
app.include_router(admin_overview)
app.include_router(admin_models)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
    