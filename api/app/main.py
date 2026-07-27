# app/main.py

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.core.lifespan import lifespan
from app.domains.auth.router import router as auth_router
from app.domains.chat.router import router as chat_router
from app.domains.academic_calendar.router import router as academic_calendar_router
from app.domains.events.router import router as event_router
from app.domains.kiosk.router import router as kiosk_router
from app.domains.map.router import router as map_router
from app.domains.notice.router import router as notice_router

BASE_DIR = Path(__file__).resolve().parent.parent
DIST_DIR = BASE_DIR / "dist"
ASSETS_DIR = DIST_DIR / "assets"

app = FastAPI(
    title="HKNU AI Chatbot API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# API 라우터는 반드시 먼저 등록
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(academic_calendar_router)
app.include_router(event_router)
app.include_router(map_router)
app.include_router(kiosk_router)
app.include_router(notice_router)

app.mount("/admin", StaticFiles(directory="app/static/admin", html=True), name="admin")
app.mount("/map", StaticFiles(directory="app/static/map"), name="map")

@app.get("/health")
async def health_check():
    return {"status": "ok"}


# Vite/React/Vue assets
if ASSETS_DIR.exists():
    app.mount(
        "/assets",
        StaticFiles(directory=ASSETS_DIR),
        name="assets",
    )


@app.get("/{full_path:path}")
async def serve_frontend(full_path: str):
    """
    SPA dist 서빙.
    - 실제 파일이 있으면 그 파일 반환
    - 확장자가 있는 파일인데 없으면 404
    - 그 외 라우트는 index.html fallback
    """
    index_file = DIST_DIR / "index.html"

    # / 요청
    if full_path == "":
        if index_file.exists():
            return FileResponse(index_file)
        raise HTTPException(status_code=404, detail="dist/index.html not found")

    requested_file = DIST_DIR / full_path

    # dist 내부 실제 파일이면 그대로 반환
    if requested_file.exists() and requested_file.is_file():
        return FileResponse(requested_file)

    # .js, .css, .wasm, .png 같은 파일 요청인데 없으면 index.html 주면 안 됨
    if Path(full_path).suffix:
        raise HTTPException(status_code=404, detail=f"Static file not found: {full_path}")

    # SPA route fallback
    if index_file.exists():
        return FileResponse(index_file)

    raise HTTPException(status_code=404, detail="dist/index.html not found")
