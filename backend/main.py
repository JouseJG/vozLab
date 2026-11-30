from dotenv import load_dotenv
load_dotenv()

from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request

from endpoints.utils.dbManager import DBManager
from endpoints.utils.mongoConnect import connect  # noqa: E402
from endpoints.utils.limiter import limiter

# ENDPOINTS
from endpoints.post_inference_tts import router as post_tts
from endpoints.get_inference import router as get_inference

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
        response=db.find("api_keys", {"key": header_api_key})
        
        if response:
            request.state.user_id = response['user_id']
            response = await call_next(request)
            return response
        
        return JSONResponse(status_code=403, content={"message": "Forbidden"})
    except:
        return JSONResponse(status_code=403, content={"message": "Forbidden"})

app.include_router(post_tts)
app.include_router(get_inference)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
    