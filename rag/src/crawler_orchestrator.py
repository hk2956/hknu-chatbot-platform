from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any

from src.artifacts import build_artifacts, save_artifacts
from src.chunking import chunks_from_elements, chunks_from_notice
from src.config import settings
from src.database import init_db
from src.embeddings.service import embed_pending_chunks
from src.hknu.boards import BOARDS
from src.hknu.crawler import HKNUCrawler
from src.jobs import JobContext, job_runner
from src.models import ParsedElement
from src.parsers import ParserError, UnsupportedFileType, get_parser
from src.repositories import attachments as attachment_repo
from src.repositories import artifacts as artifact_repo
from src.repositories import chunks as chunk_repo
from src.repositories import elements as element_repo
from src.repositories import notices as notice_repo
from src.storage.local_storage import download_attachment

logger = logging.getLogger(__name__)


FILE_TYPE_GROUPS = {
    "office": ["doc", "docx", "xls", "xlsx", "xlxs", "hwp", "hwpx"],
    "excel": ["xls", "xlsx", "xlxs"],
    "spreadsheet": ["xls", "xlsx", "xlxs"],
    "word": ["doc", "docx"],
    "presentation": ["ppt", "pptx"],
    "text": ["txt", "csv", "tsv", "md", "markdown", "html", "htm", "xml", "json"],
    "image": ["jpg", "jpeg", "png", "gif", "bmp", "webp", "tif", "tiff"],
}


def get_progress() -> dict[str, Any]:
    return job_runner.get_state()


def get_job() -> dict[str, Any]:
    return job_runner.get_state()


async def request_stop() -> dict[str, Any]:
    return await job_runner.request_stop()


async def run_crawl() -> dict[str, Any]:
    return await job_runner.start("crawl", _run_crawl)


async def _run_crawl(ctx: JobContext) -> dict[str, Any]:
    try:
        await init_db()
        counters = {"crawled": 0, "attachments": 0, "downloaded": 0, "failed": 0}
        await ctx.progress(total=len(BOARDS), message="crawling boards", force=True)
        for board in BOARDS:
            await ctx.checkpoint()
            await ctx.progress(message=f"crawling {board.label}")
            items = await HKNUCrawler(board).crawl()
            for item in items:
                await ctx.checkpoint()
                # One malformed notice must not abort a long multi-board crawl.
                try:
                    await _store_crawled_item(item, counters)
                except Exception:
                    counters["failed"] += 1
                    logger.exception(
                        "crawl_item_failed article_id=%s", item.notice.article_id
                    )
            await ctx.progress(increment=1)
        crawled = counters["crawled"]
        attachments = counters["attachments"]
        downloaded = counters["downloaded"]
        return {
            "ok": True,
            "crawled": crawled,
            "attachments": attachments,
            "downloaded": downloaded,
            "failed": counters["failed"],
        }
    finally:
        await ctx.progress(message="crawl done")


async def _store_crawled_item(item, counters: dict[str, int]) -> None:
    await notice_repo.upsert_notice(item.notice)
    chunks = chunks_from_notice(
        item.notice.article_id,
        item.notice.title,
        item.notice.content,
    )
    await chunk_repo.replace_chunks(item.notice.article_id, None, chunks)
    await notice_repo.mark_html_chunked(item.notice.article_id)
    counters["crawled"] += 1
    for attachment in item.attachments:
        await attachment_repo.upsert_attachment(attachment)
        counters["attachments"] += 1
        if not attachment.original_url:
            continue
        try:
            path, file_size, file_hash = await download_attachment(
                attachment.article_id,
                attachment.filename,
                attachment.original_url,
            )
            await attachment_repo.update_downloaded(
                attachment.attachment_id,
                str(path),
                file_size,
                file_hash,
            )
            counters["downloaded"] += 1
        except Exception as exc:
            await attachment_repo.update_download_failed(
                attachment.attachment_id,
                str(exc),
            )


async def run_index_only() -> dict[str, Any]:
    return await job_runner.start("index_only", _run_index_only)


async def _run_index_only(ctx: JobContext) -> dict[str, Any]:
    try:
        rows = await notice_repo.pending_html(limit=1000)
        await ctx.progress(total=len(rows), message="indexing notice html", force=True)
        for row in rows:
            await ctx.checkpoint()
            chunks = chunks_from_notice(row["article_id"], row["title"], row["content"])
            await chunk_repo.replace_chunks(row["article_id"], None, chunks)
            await notice_repo.mark_html_chunked(row["article_id"])
            await ctx.progress(increment=1)
        return {"ok": True, "indexed": ctx.state.done}
    finally:
        await ctx.progress(message="index done")


async def run_embed_notices(embedder=None) -> dict[str, Any]:
    return await job_runner.start("embed_notices", _run_embed_notices)


async def _run_embed_notices(ctx: JobContext) -> dict[str, Any]:
    try:
        count = await embed_pending_chunks(source_type="html", limit=1000, ctx=ctx)
        return {"ok": True, "embedded": count}
    finally:
        await ctx.progress(message="embed notices done")


async def run_extract_type(file_type: str, force: bool = False) -> dict[str, Any]:
    return await job_runner.start(
        f"extract_{file_type}",
        lambda ctx: _run_extract_type(ctx, file_type, force),
        target_type=file_type,
    )


async def _run_extract_type(ctx: JobContext, file_type: str, force: bool = False) -> dict[str, Any]:
    try:
        types = FILE_TYPE_GROUPS.get(file_type.lower(), [file_type])
        if len(types) == 1:
            rows = await attachment_repo.pending_by_type(types[0], force=force, limit=1000)
        else:
            rows = await attachment_repo.pending_by_types(types, force=force, limit=1000)
        await ctx.progress(total=len(rows), message=f"extracting {file_type}", force=True)
        parsed = 0
        for row in rows:
            await ctx.checkpoint()
            ext = row["file_ext"] or file_type
            try:
                parser = get_parser(ext)
                storage_path = row["storage_path"]
                if not storage_path:
                    raise ParserError("attachment has no storage_path")
                elements = await parser.parse(Path(storage_path))
                await element_repo.replace_elements(row["article_id"], row["attachment_id"], elements)
                notice = await notice_repo.get_notice(row["article_id"])
                chunks = chunks_from_elements(
                    row["article_id"],
                    notice["title"] if notice else "",
                    row["attachment_id"],
                    row["filename"],
                    elements,
                )
                await chunk_repo.replace_chunks(row["article_id"], row["attachment_id"], chunks)
                artifacts = build_artifacts(
                    attachment_id=row["attachment_id"],
                    title=notice["title"] if notice else "",
                    filename=row["filename"],
                    file_ext=row["file_ext"],
                    elements=elements,
                )
                await save_artifacts(row["attachment_id"], artifacts)
                await attachment_repo.update_status(
                    row["attachment_id"],
                    parse_status="parsed",
                    chunk_status="done",
                    embedding_status="pending",
                    parser=parser.name,
                    error_message=None,
                )
                parsed += 1
            except UnsupportedFileType as exc:
                await attachment_repo.update_status(
                    row["attachment_id"],
                    parse_status="unsupported",
                    chunk_status="failed",
                    error_message=str(exc),
                )
            except Exception as exc:
                await attachment_repo.update_status(
                    row["attachment_id"],
                    parse_status="failed",
                    chunk_status="failed",
                    error_message=str(exc),
                )
            await ctx.progress(increment=1, message=f"extracting {file_type}")
        return {"ok": True, "processed": ctx.state.done, "parsed": parsed}
    finally:
        await ctx.progress(message=f"extract {file_type} done")


async def run_embed_type(embedder=None, file_type: str | None = None) -> dict[str, Any]:
    return await job_runner.start(
        f"embed_{file_type or 'all'}",
        lambda ctx: _run_embed_type(ctx, file_type),
        target_type=file_type,
    )


async def _run_embed_type(ctx: JobContext, file_type: str | None = None) -> dict[str, Any]:
    try:
        if file_type:
            types = FILE_TYPE_GROUPS.get(file_type.lower(), [file_type])
            await chunk_repo.reset_failed_embeddings(file_exts=types)
            count = await embed_pending_chunks(file_exts=types, limit=1000, ctx=ctx)
        else:
            await chunk_repo.reset_failed_embeddings()
            count = await embed_pending_chunks(limit=1000, ctx=ctx)
        return {"ok": True, "embedded": count}
    finally:
        await ctx.progress(message=f"embed {file_type or 'all'} done")


async def run_build_artifacts(file_type: str) -> dict[str, Any]:
    return await job_runner.start(
        f"artifacts_{file_type}",
        lambda ctx: _run_build_artifacts(ctx, file_type),
        target_type=file_type,
    )


async def run_restore_artifacts() -> dict[str, Any]:
    return await job_runner.start("restore_artifacts", _run_restore_artifacts)


async def _run_restore_artifacts(ctx: JobContext) -> dict[str, Any]:
    rows = await attachment_repo.list_all_attachments()
    await ctx.progress(total=len(rows), message="restoring previews from disk", force=True)
    restored_artifacts = 0
    restored_text = 0
    for row in rows:
        await ctx.checkpoint()
        root = settings.artifact_dir / row["attachment_id"]
        preview_path = root / "preview.html"
        text_path = root / "content.txt"
        if preview_path.exists():
            await artifact_repo.upsert_artifact(
                row["attachment_id"],
                "html",
                storage_path=str(preview_path),
                content=None,
                metadata={"source": "restored_from_disk"},
            )
            restored_artifacts += 1
        text = ""
        if text_path.exists():
            text = text_path.read_text(encoding="utf-8", errors="ignore").strip()
            await artifact_repo.upsert_artifact(
                row["attachment_id"],
                "text",
                storage_path=str(text_path),
                content=text,
                metadata={"source": "restored_from_disk"},
            )
        if text and row["parse_status"] != "parsed":
            notice = await notice_repo.get_notice(row["article_id"])
            elements = [
                ParsedElement(
                    source_type=(row["file_ext"] or "artifact").lower(),
                    element_type="text",
                    text=text,
                    raw={"parser": "restored_artifact_text", "content_path": str(text_path)},
                    sort_order=0,
                )
            ]
            await element_repo.replace_elements(row["article_id"], row["attachment_id"], elements)
            chunks = chunks_from_elements(
                row["article_id"],
                notice["title"] if notice else "",
                row["attachment_id"],
                row["filename"],
                elements,
            )
            await chunk_repo.replace_chunks(row["article_id"], row["attachment_id"], chunks)
            await attachment_repo.update_status(
                row["attachment_id"],
                parse_status="parsed",
                chunk_status="done",
                embedding_status="pending",
                parser="restored_artifact_text",
                error_message=None,
            )
            restored_text += 1
        await ctx.progress(increment=1, message="restoring previews from disk")
    return {
        "ok": True,
        "checked": ctx.state.done,
        "restored_artifacts": restored_artifacts,
        "restored_text": restored_text,
    }


async def _run_build_artifacts(ctx: JobContext, file_type: str) -> dict[str, Any]:
    try:
        types = FILE_TYPE_GROUPS.get(file_type.lower(), [file_type])
        rows = await attachment_repo.parsed_by_types(types, limit=1000)
        await ctx.progress(total=len(rows), message=f"building {file_type} previews", force=True)
        built = 0
        for row in rows:
            await ctx.checkpoint()
            elements = await element_repo.list_elements(row["article_id"], row["attachment_id"])
            if not elements:
                await ctx.progress(increment=1)
                continue
            notice = await notice_repo.get_notice(row["article_id"])
            parsed_elements = [
                ParsedElement(
                    source_type=el["source_type"],
                    element_type=el["element_type"],
                    page_number=el["page_number"],
                    sheet_name=el["sheet_name"],
                    bbox=el["bbox"],
                    section_title=el["section_title"],
                    text=el["text"],
                    raw=el["raw"] or {},
                    sort_order=el["sort_order"],
                )
                for el in elements
            ]
            artifacts = build_artifacts(
                attachment_id=row["attachment_id"],
                title=notice["title"] if notice else "",
                filename=row["filename"],
                file_ext=row["file_ext"],
                elements=parsed_elements,
            )
            await save_artifacts(row["attachment_id"], artifacts)
            built += 1
            await ctx.progress(increment=1, message=f"building {file_type} previews")
        return {"ok": True, "processed": ctx.state.done, "built": built}
    finally:
        await ctx.progress(message=f"artifacts {file_type} done")


async def crawler_loop(interval_seconds: int = 300) -> None:
    while True:
        await run_crawl()
        await asyncio.sleep(interval_seconds)
