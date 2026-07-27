from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db.init import init_db
from app.db.pool import close_pool
from app.domains.map.service import ensure_map_data_from_json
from app.domains.notice.service import close_notice_client

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    map_status = await ensure_map_data_from_json()
    if map_status["restored"]:
        print(f"[MAP] seed restored: {map_status}")
    yield
    await close_notice_client()
    await close_pool()
