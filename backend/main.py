import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

sys.path.insert(0, str(Path(__file__).parent / "endpoints"))

from utils.mongoConnect import connect  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    connect().ensure_collections()
    yield


app = FastAPI(lifespan=lifespan)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
    