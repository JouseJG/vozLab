from dotenv import load_dotenv
load_dotenv()

import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from utils.mongoConnect import connect  # noqa: E402
from endpoints.utils.limiter import limiter

# ENDPOINTS
from endpoints.post_inference_tts import router as post_tts
from endpoints.get_inference import router as get_inference

@asynccontextmanager
async def lifespan(app: FastAPI):
    connect().ensure_collections()
    yield


app = FastAPI(lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


app.include_router(post_tts)
app.include_router(get_inference)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
    