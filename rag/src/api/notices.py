from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, HTTPException

from src.repositories import artifacts as artifact_repo
from src.repositories import attachments as attachment_repo
from src.repositories import chunks as chunk_repo
from src.repositories import notices as notice_repo

router = APIRouter()


@router.get("/v1/notice/{article_id}")
@router.get("/notice/{article_id}")
async def get_notice(article_id: str):
    notice = await notice_repo.get_notice(article_id)
    if not notice:
        raise HTTPException(status_code=404, detail="notice not found")
    return dict(notice)


@router.get("/notices")
async def list_notices(limit: int = 30, offset: int = 0):
    limit = max(1, min(limit, 100))
    offset = max(0, offset)
    rows = await notice_repo.list_notices(limit=limit, offset=offset)
    return {"notices": [dict(row) for row in rows], "limit": limit, "offset": offset}


@router.get("/notices/{article_id}/attachments")
async def list_attachments(article_id: str):
    return {"attachments": await _attachment_payload(article_id)}


@router.get("/notices/{article_id}/bundle")
async def notice_bundle(article_id: str):
    notice = await notice_repo.get_notice(article_id)
    if not notice:
        raise HTTPException(status_code=404, detail="notice not found")
    attachments = await _attachment_payload(article_id)
    tabs = [
        {
            "id": "notice",
            "type": "notice",
            "label": "공지",
            "title": notice["title"],
            "article_url": notice["article_url"],
            "primary_url": notice["article_url"],
            "content_text": notice["content"] or "",
            "view_url": None,
        }
    ]
    for idx, attachment in enumerate(attachments, start=1):
        tabs.append(
            {
                "id": attachment["attachment_id"],
                "type": "attachment",
                "label": f"첨부파일 {idx}",
                "title": attachment["filename"],
                "file_ext": attachment["file_ext"],
                "parse_status": attachment["parse_status"],
                "download_status": attachment["download_status"],
                "view_url": attachment["view_url"],
                "artifact_url": attachment["artifact_url"],
                "file_url": attachment["file_url"],
                "has_artifact": attachment["has_artifact"],
            }
        )
    return {"notice": dict(notice), "attachments": attachments, "tabs": tabs}


async def _attachment_payload(article_id: str):
    rows = await attachment_repo.list_attachments(article_id)
    payload = []
    for row in rows:
        chunks = await chunk_repo.chunks_for_attachment(article_id, row["attachment_id"])
        artifact = await artifact_repo.get_artifact(row["attachment_id"], "html")
        text = "\n\n".join(chunk["content"] for chunk in chunks)
        filename_url = quote(row["filename"], safe="")
        payload.append(
            {
                "attachment_id": row["attachment_id"],
                "filename": row["filename"],
                "file_ext": row["file_ext"],
                "has_text": bool(text),
                "has_artifact": bool(artifact),
                "text": text,
                "parse_status": row["parse_status"],
                "download_status": row["download_status"],
                "error_message": row["error_message"],
                "file_url": f"/files/{article_id}/{filename_url}",
                "view_url": f"/view/{article_id}/{filename_url}",
                "artifact_url": f"/artifacts/{row['attachment_id']}" if artifact else None,
            }
        )
    return payload
