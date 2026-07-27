from urllib.parse import quote

import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

from app.core.config import get_settings
from app.domains.notice.service import (
    get_notice,
    get_notice_admin_job,
    get_notice_admin_stats,
    get_notice_attachments,
    get_notice_bundle,
    list_notices,
    restore_notice_artifacts,
    search_notices,
    _notice_url,
)


router = APIRouter(prefix="/api/notices", tags=["notices"])


class NoticeSearchRequest(BaseModel):
    query: str
    k: int = 5


def _raise_notice_error(exc: Exception) -> None:
    if isinstance(exc, httpx.HTTPStatusError):
        status_code = exc.response.status_code
        detail = exc.response.text or "NOTICE server returned an error."
        raise HTTPException(status_code=status_code, detail=detail)

    if isinstance(exc, httpx.RequestError):
        raise HTTPException(
            status_code=503,
            detail="NOTICE server is unavailable.",
        )

    raise HTTPException(status_code=500, detail="NOTICE request failed.")


def _rewrite_notice_urls(value):
    if isinstance(value, list):
        return [_rewrite_notice_urls(item) for item in value]

    if not isinstance(value, dict):
        return value

    result = {}

    for key, item in value.items():
        if key in {"file_url", "view_url", "artifact_url"} and isinstance(item, str):
            result[key] = _rewrite_notice_url(item)
        else:
            result[key] = _rewrite_notice_urls(item)

    return result


def _rewrite_notice_url(url: str) -> str:
    if url.startswith("/files/"):
        return f"/api/notices{url}"

    if url.startswith("/view/"):
        return f"/api/notices{url}"

    if url.startswith("/artifacts/"):
        return f"/api/notices{url}"

    return url


def _quote_path(value: str) -> str:
    return quote(value, safe="/")


def _proxy_request_headers(request: Request) -> dict[str, str]:
    headers = {}
    range_header = request.headers.get("range")

    if range_header:
        headers["range"] = range_header

    return headers


def _proxy_response_headers(response: httpx.Response) -> dict[str, str]:
    headers = {}

    for name in (
        "content-type",
        "content-disposition",
        "cache-control",
        "accept-ranges",
        "content-range",
        "etag",
        "last-modified",
    ):
        value = response.headers.get(name)
        if value:
            headers[name] = value

    return headers


async def _close_notice_stream(
    response: httpx.Response,
    client: httpx.AsyncClient,
) -> None:
    await response.aclose()
    await client.aclose()


async def _proxy_notice_response(path: str, request: Request) -> StreamingResponse:
    client: httpx.AsyncClient | None = None
    response: httpx.Response | None = None

    try:
        settings = get_settings()
        settings_timeout = httpx.Timeout(settings.rag_timeout)
        client = httpx.AsyncClient(timeout=settings_timeout)
        response = await client.send(
            client.build_request(
                "GET",
                _notice_url(path),
                headers=_proxy_request_headers(request),
            ),
            stream=True,
        )
        response.raise_for_status()
    except Exception as exc:
        if response is not None:
            try:
                await response.aread()
            except Exception:
                pass
            await response.aclose()
        if client is not None:
            await client.aclose()
        _raise_notice_error(exc)

    return StreamingResponse(
        response.aiter_bytes(),
        status_code=response.status_code,
        headers=_proxy_response_headers(response),
        background=BackgroundTask(_close_notice_stream, response, client),
    )


@router.get("")
async def notices(
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    try:
        return _rewrite_notice_urls(await list_notices(limit=limit, offset=offset))
    except Exception as exc:
        _raise_notice_error(exc)


@router.post("/search")
async def notice_search(req: NoticeSearchRequest):
    try:
        return _rewrite_notice_urls(await search_notices(query=req.query, k=req.k))
    except Exception as exc:
        _raise_notice_error(exc)


@router.get("/admin/stats")
async def notice_admin_stats():
    try:
        return await get_notice_admin_stats()
    except Exception as exc:
        _raise_notice_error(exc)


@router.get("/admin/job")
async def notice_admin_job():
    try:
        return await get_notice_admin_job()
    except Exception as exc:
        _raise_notice_error(exc)


@router.post("/admin/restore-artifacts")
async def notice_admin_restore_artifacts():
    try:
        return await restore_notice_artifacts()
    except Exception as exc:
        _raise_notice_error(exc)


@router.get("/{article_id}")
async def notice(article_id: str):
    try:
        return _rewrite_notice_urls(await get_notice(article_id))
    except Exception as exc:
        _raise_notice_error(exc)


@router.get("/{article_id}/bundle")
async def notice_bundle(article_id: str):
    try:
        return _rewrite_notice_urls(await get_notice_bundle(article_id))
    except Exception as exc:
        _raise_notice_error(exc)


@router.get("/{article_id}/attachments")
async def notice_attachments(article_id: str):
    try:
        return {
            "attachments": _rewrite_notice_urls(
                await get_notice_attachments(article_id)
            )
        }
    except Exception as exc:
        _raise_notice_error(exc)


@router.get("/files/{article_id}/{filename:path}")
async def notice_file(article_id: str, filename: str, request: Request):
    return await _proxy_notice_response(
        f"/files/{quote(article_id, safe='')}/{_quote_path(filename)}",
        request,
    )


@router.get("/view/{article_id}/{filename:path}")
async def notice_view(article_id: str, filename: str, request: Request):
    return await _proxy_notice_response(
        f"/view/{quote(article_id, safe='')}/{_quote_path(filename)}",
        request,
    )


@router.get("/artifacts/{attachment_id}")
async def notice_artifact(attachment_id: str, request: Request):
    return await _proxy_notice_response(
        f"/artifacts/{quote(attachment_id, safe='')}",
        request,
    )


@router.get("/artifacts/{attachment_id}/{artifact_type}")
async def notice_artifact_by_type(
    attachment_id: str,
    artifact_type: str,
    request: Request,
):
    return await _proxy_notice_response(
        f"/artifacts/{quote(attachment_id, safe='')}/{quote(artifact_type, safe='')}",
        request,
    )
