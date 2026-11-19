from __future__ import annotations

from src.database import execute, fetch, fetchrow
from src.models import Attachment


async def upsert_attachment(att: Attachment) -> None:
    # A notice edited on the site can re-upload a file under the same name with a
    # new download URL (hence a new attachment_id). Drop the stale row so the
    # UNIQUE (article_id, filename) constraint does not abort the whole crawl;
    # its artifacts/chunks cascade away and the new file is re-processed.
    await execute(
        """
        DELETE FROM notice_attachments
        WHERE article_id = $1 AND filename = $2 AND attachment_id <> $3
        """,
        att.article_id,
        att.filename,
        att.attachment_id,
    )
    await execute(
        """
        INSERT INTO notice_attachments (
            attachment_id, article_id, filename, original_url, storage_path,
            content_type, file_ext, file_size, file_hash, parser, updated_at
        )
        VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,NOW())
        ON CONFLICT (attachment_id) DO UPDATE SET
            filename = EXCLUDED.filename,
            original_url = EXCLUDED.original_url,
            storage_path = COALESCE(EXCLUDED.storage_path, notice_attachments.storage_path),
            content_type = EXCLUDED.content_type,
            file_ext = EXCLUDED.file_ext,
            file_size = COALESCE(EXCLUDED.file_size, notice_attachments.file_size),
            file_hash = COALESCE(EXCLUDED.file_hash, notice_attachments.file_hash),
            parser = EXCLUDED.parser,
            updated_at = NOW()
        """,
        att.attachment_id,
        att.article_id,
        att.filename,
        att.original_url,
        att.storage_path,
        att.content_type,
        att.file_ext,
        att.file_size,
        att.file_hash,
        att.parser,
    )


async def list_attachments(article_id: str):
    return await fetch(
        "SELECT * FROM notice_attachments WHERE article_id=$1 ORDER BY filename",
        article_id,
    )


async def list_all_attachments():
    return await fetch(
        "SELECT * FROM notice_attachments ORDER BY created_at, attachment_id",
    )


async def get_attachment(article_id: str, filename: str):
    return await fetchrow(
        "SELECT * FROM notice_attachments WHERE article_id=$1 AND filename=$2",
        article_id,
        filename,
    )


async def pending_by_type(file_type: str, force: bool = False, limit: int = 100):
    status_clause = "" if force else "AND parse_status='pending'"
    return await fetch(
        f"""
        SELECT * FROM notice_attachments
        WHERE lower(file_ext)=lower($1) {status_clause}
        ORDER BY created_at
        LIMIT $2
        """,
        file_type.lstrip("."),
        limit,
    )


async def pending_by_types(file_types: list[str], force: bool = False, limit: int = 100):
    status_clause = "" if force else "AND parse_status='pending'"
    return await fetch(
        f"""
        SELECT * FROM notice_attachments
        WHERE lower(file_ext)=ANY($1::text[]) {status_clause}
        ORDER BY created_at
        LIMIT $2
        """,
        [file_type.lower().lstrip(".") for file_type in file_types],
        limit,
    )


async def parsed_by_types(file_types: list[str], limit: int = 1000):
    return await fetch(
        """
        SELECT * FROM notice_attachments
        WHERE lower(file_ext)=ANY($1::text[])
          AND parse_status='parsed'
        ORDER BY updated_at DESC
        LIMIT $2
        """,
        [file_type.lower().lstrip(".") for file_type in file_types],
        limit,
    )


async def update_downloaded(attachment_id: str, storage_path: str, file_size: int, file_hash: str) -> None:
    await execute(
        """
        UPDATE notice_attachments
        SET storage_path=$2, file_size=$3, file_hash=$4,
            download_status='done', updated_at=NOW()
        WHERE attachment_id=$1
        """,
        attachment_id,
        storage_path,
        file_size,
        file_hash,
    )


async def update_download_failed(attachment_id: str, error_message: str) -> None:
    await execute(
        """
        UPDATE notice_attachments
        SET download_status='failed', error_message=$2, updated_at=NOW()
        WHERE attachment_id=$1
        """,
        attachment_id,
        error_message,
    )


async def update_status(
    attachment_id: str,
    *,
    parse_status: str | None = None,
    chunk_status: str | None = None,
    embedding_status: str | None = None,
    parser: str | None = None,
    error_message: str | None = None,
) -> None:
    await execute(
        """
        UPDATE notice_attachments
        SET parse_status=COALESCE($2, parse_status),
            chunk_status=COALESCE($3, chunk_status),
            embedding_status=COALESCE($4, embedding_status),
            parser=COALESCE($5, parser),
            error_message=$6,
            updated_at=NOW()
        WHERE attachment_id=$1
        """,
        attachment_id,
        parse_status,
        chunk_status,
        embedding_status,
        parser,
        error_message,
    )
