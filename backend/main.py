import json
import time
from dotenv import load_dotenv
load_dotenv()

from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from endpoints.utils.dbManager import DBManager
from endpoints.utils.mongoConnect import connect  # noqa: E402
from endpoints.utils.limiter import limiter

# ENDPOINTS
from endpoints.post_inference_tts import router as post_tts
from endpoints.post_inference_vc import router as post_vc
from endpoints.post_train_vc import router as post_train_vc
from endpoints.post_train_tts import router as post_train_voice
from endpoints.get_inference import router as get_inference
from endpoints.get_models import router as get_models
from endpoints.post_user import router as post_user
from endpoints.get_users import router as get_users

@asynccontextmanager
async def lifespan(app: FastAPI):
    connect().ensure_collections()
    yield

db = DBManager()

app = FastAPI(lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@app.middleware("http")
async def validate_api_key(request: Request, call_next):
    try:
        header_api_key = request.headers.get("x-api-key")
        apikey_doc = db.find("api_keys", {"key": header_api_key})

        if not apikey_doc:
            return JSONResponse(status_code=403, content={"message": "Forbidden"})

        request.state.user_id = apikey_doc["user_id"]
        user_doc = db.find("users", {"users_id": apikey_doc["user_id"]})
        request.state.is_admin = bool(user_doc and user_doc.get("is_admin"))
    except Exception:
        return JSONResponse(status_code=403, content={"message": "Forbidden"})

    t0 = time.perf_counter()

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
    })
    return response

app.include_router(post_tts)
app.include_router(post_vc)
app.include_router(post_train_vc)
app.include_router(post_train_voice)
app.include_router(get_inference)
app.include_router(get_models)
app.include_router(post_user)
app.include_router(get_users)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
    