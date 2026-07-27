from __future__ import annotations

import json

from src.database import execute, fetch
from src.models import Chunk, to_pgvector


async def replace_chunks(article_id: str, attachment_id: str | None, chunks: list[Chunk]) -> None:
    if attachment_id:
        await execute("DELETE FROM notice_chunks WHERE attachment_id=$1", attachment_id)
    else:
        await execute(
            "DELETE FROM notice_chunks WHERE article_id=$1 AND attachment_id IS NULL",
            article_id,
        )
    for chunk in chunks:
        await execute(
            """
            INSERT INTO notice_chunks (
                chunk_id, article_id, attachment_id, source_type, chunk_type,
                title, filename, section_title, page_number, bbox, content, metadata
            )
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10::jsonb,$11,$12::jsonb)
            ON CONFLICT (chunk_id) DO UPDATE SET
                content=EXCLUDED.content,
                metadata=EXCLUDED.metadata,
                embedding_status='pending',
                updated_at=NOW()
            """,
            chunk.chunk_id,
            chunk.article_id,
            chunk.attachment_id,
            chunk.source_type,
            chunk.chunk_type,
            chunk.title,
            chunk.filename,
            chunk.section_title,
            chunk.page_number,
            json.dumps(chunk.bbox) if chunk.bbox is not None else None,
            chunk.content,
            json.dumps(chunk.metadata),
        )


async def pending_embeddings(
    *,
    source_type: str | None = None,
    file_exts: list[str] | None = None,
    limit: int = 100,
):
    if file_exts:
        return await fetch(
            """
            SELECT c.* FROM notice_chunks c
            JOIN notice_attachments a ON a.attachment_id = c.attachment_id
            WHERE c.embedding_status='pending'
              AND lower(a.file_ext)=ANY($1::text[])
            ORDER BY c.created_at
            LIMIT $2
            """,
            [ext.lower().lstrip(".") for ext in file_exts],
            limit,
        )
    if source_type:
        return await fetch(
            """
            SELECT * FROM notice_chunks
            WHERE embedding_status='pending' AND source_type=$1
            ORDER BY created_at
            LIMIT $2
            """,
            source_type,
            limit,
        )
    return await fetch(
        """
        SELECT * FROM notice_chunks
        WHERE embedding_status='pending'
        ORDER BY created_at
        LIMIT $1
        """,
        limit,
    )


async def save_embedding(chunk_id: str, embedding: list[float], model: str) -> None:
    await execute(
        """
        UPDATE notice_chunks
        SET embedding=$2::vector,
            embedding_model=$3,
            embedding_status='done',
            updated_at=NOW()
        WHERE chunk_id=$1
        """,
        chunk_id,
        to_pgvector(embedding),
        model,
    )


async def mark_embedding_failed(chunk_id: str) -> None:
    await execute(
        "UPDATE notice_chunks SET embedding_status='failed', updated_at=NOW() WHERE chunk_id=$1",
        chunk_id,
    )


async def reset_failed_embeddings(file_exts: list[str] | None = None) -> int:
    if file_exts:
        status = await execute(
            """
            UPDATE notice_chunks c
            SET embedding_status='pending', updated_at=NOW()
            FROM notice_attachments a
            WHERE a.attachment_id = c.attachment_id
              AND c.embedding_status='failed'
              AND lower(a.file_ext)=ANY($1::text[])
            """,
            [ext.lower().lstrip(".") for ext in file_exts],
        )
    else:
        status = await execute(
            """
            UPDATE notice_chunks
            SET embedding_status='pending', updated_at=NOW()
            WHERE embedding_status='failed'
            """
        )
    return int(status.split()[-1])


async def chunks_for_attachment(article_id: str, attachment_id: str):
    return await fetch(
        """
        SELECT * FROM notice_chunks
        WHERE article_id=$1 AND attachment_id=$2
        ORDER BY page_number NULLS LAST, created_at
        """,
        article_id,
        attachment_id,
    )


async def html_context_for_articles(
    article_ids: list[str],
    per_article: int = 4,
):
    if not article_ids:
        return []

    return await fetch(
        """
        WITH ranked AS (
            SELECT
                article_id,
                content,
                ROW_NUMBER() OVER (
                    PARTITION BY article_id
                    ORDER BY created_at, chunk_id
                ) AS row_number
            FROM notice_chunks
            WHERE article_id=ANY($1::text[])
              AND attachment_id IS NULL
        )
        SELECT article_id, content
        FROM ranked
        WHERE row_number <= $2
        ORDER BY article_id, row_number
        """,
        article_ids,
        per_article,
    )
