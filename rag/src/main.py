from __future__ import annotations

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from src.api import admin, files, notices, search
from src.config import settings
from src.database import close, init_db
from src.embeddings.llama_cpp_client import close_embedding_client
from src.jobs import job_runner


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.attachment_dir.mkdir(parents=True, exist_ok=True)
    settings.artifact_dir.mkdir(parents=True, exist_ok=True)
    await init_db()
    yield
    await job_runner.shutdown(grace_period=30)
    await close_embedding_client()
    await close()


app = FastAPI(title="HKNU Notice RAG", lifespan=lifespan)
app.include_router(search.router)
app.include_router(notices.router)
app.include_router(files.router)
app.include_router(admin.router)


@app.get("/health")
async def health():
    return {"ok": True}


if __name__ == "__main__":
    uvicorn.run("src.main:app", host=settings.app_host, port=settings.app_port, reload=False)
