from __future__ import annotations

import html
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

from src.repositories import artifacts as artifact_repo
from src.repositories import attachments as attachment_repo

router = APIRouter()


@router.get("/files/{article_id}/{filename}")
async def get_file(article_id: str, filename: str):
    row = await attachment_repo.get_attachment(article_id, filename)
    if not row or not row["storage_path"]:
        raise HTTPException(status_code=404, detail="file not found")
    path = Path(row["storage_path"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="file missing from storage")
    return FileResponse(
        path,
        filename=row["filename"],
        media_type=row["content_type"],
        content_disposition_type="inline",
    )


@router.get("/view/{article_id}/{filename}")
async def view_file(article_id: str, filename: str):
    row = await attachment_repo.get_attachment(article_id, filename)
    if not row:
        raise HTTPException(status_code=404, detail="file not found")
    ext = (row["file_ext"] or "").lower()
    if ext == "pdf":
        file_url = f"/files/{article_id}/{quote(filename, safe='')}"
        return HTMLResponse(
            f"""
            <!doctype html>
            <html><head><meta charset="utf-8"><title>{html.escape(row["filename"])}</title></head>
            <body style="margin:0">
              <iframe src="{file_url}" style="border:0;width:100vw;height:100vh"></iframe>
            </body></html>
            """
        )
    if ext in {"jpg", "jpeg", "png", "gif", "bmp", "webp"}:
        return HTMLResponse(
            f"""
            <!doctype html>
            <html><head><meta charset="utf-8"><title>{html.escape(row["filename"])}</title></head>
            <body style="margin:0;background:#111;display:grid;place-items:center;min-height:100vh">
              <img src="/files/{article_id}/{quote(filename, safe='')}" style="max-width:100vw;max-height:100vh">
            </body></html>
            """
        )
    artifact = await artifact_repo.get_artifact(row["attachment_id"], "html")
    content = _artifact_content(artifact) if artifact else None
    if content:
        return HTMLResponse(content)
    return _no_preview(row, article_id, filename)


@router.get("/artifacts/{attachment_id}")
async def get_default_artifact(attachment_id: str):
    return await get_artifact(attachment_id, "html")


@router.get("/artifacts/{attachment_id}/{artifact_type}")
async def get_artifact(attachment_id: str, artifact_type: str):
    artifact = await artifact_repo.get_artifact(attachment_id, artifact_type)
    if not artifact:
        raise HTTPException(status_code=404, detail="artifact not found")
    content = _artifact_content(artifact)
    if artifact_type == "html":
        return HTMLResponse(content or "")
    return content or ""


def _artifact_content(artifact) -> str | None:
    if artifact and artifact["content"]:
        return artifact["content"]
    if not artifact or not artifact["storage_path"]:
        return None
    path = Path(artifact["storage_path"])
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8", errors="ignore")


def _no_preview(row, article_id: str, filename: str) -> HTMLResponse:
    file_url = f"/files/{article_id}/{quote(filename, safe='')}"
    return HTMLResponse(
        f"""
        <!doctype html>
        <html lang="ko">
        <head>
          <meta charset="utf-8">
          <meta name="viewport" content="width=device-width, initial-scale=1">
          <title>{html.escape(row["filename"])}</title>
          <style>
            body {{
              margin:0;
              background:#f5f7f8;
              color:#182026;
              font-family:ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
            }}
            main {{
              max-width:720px;
              margin:80px auto;
              padding:24px;
              background:#fff;
              border:1px solid #d9e0e4;
              border-radius:8px;
            }}
            h1 {{ font-size:20px; margin:0 0 12px; }}
            p {{ color:#5f6c73; line-height:1.55; }}
            a {{
              display:inline-block;
              margin-top:12px;
              color:#0b6f77;
              font-weight:700;
            }}
          </style>
        </head>
        <body>
          <main>
            <h1>미리보기를 제공할 수 없습니다.</h1>
            <p>{html.escape(row["filename"])} 파일은 현재 브라우저 미리보기 또는 변환본이 없습니다.</p>
            <p>파일 형식: {html.escape(row["file_ext"] or "unknown")} · 파싱 상태: {html.escape(row["parse_status"])}</p>
            <a href="{file_url}" target="_blank">원본 파일 열기</a>
          </main>
        </body>
        </html>
        """
    )
