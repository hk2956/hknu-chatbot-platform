from __future__ import annotations

from src.database import execute, fetchrow
from src.models import Notice


async def upsert_notice(notice: Notice) -> None:
    await execute(
        """
        INSERT INTO notices (
            article_id, board_id, board_label, title, content, department,
            author, published_at, article_url, source_url, crawl_status, updated_at
        )
        VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,'crawled',NOW())
        ON CONFLICT (article_id) DO UPDATE SET
            board_id = EXCLUDED.board_id,
            board_label = EXCLUDED.board_label,
            title = EXCLUDED.title,
            content = EXCLUDED.content,
            department = EXCLUDED.department,
            author = EXCLUDED.author,
            published_at = EXCLUDED.published_at,
            article_url = EXCLUDED.article_url,
            source_url = EXCLUDED.source_url,
            crawl_status = 'crawled',
            html_chunk_status = 'pending',
            embedding_status = 'pending',
            updated_at = NOW()
        """,
        notice.article_id,
        notice.board_id,
        notice.board_label,
        notice.title,
        notice.content,
        notice.department,
        notice.author,
        notice.published_at,
        notice.article_url,
        notice.source_url,
    )


async def get_notice(article_id: str):
    return await fetchrow("SELECT * FROM notices WHERE article_id=$1", article_id)


async def list_notices(limit: int = 30, offset: int = 0):
    from src.database import fetch

    return await fetch(
        """
        SELECT
            article_id, board_id, board_label, title, department, author,
            published_at, article_url, html_chunk_status, embedding_status
        FROM notices
        ORDER BY published_at DESC NULLS LAST, created_at DESC
        LIMIT $1 OFFSET $2
        """,
        limit,
        offset,
    )


async def pending_html(limit: int = 100):
    from src.database import fetch

    return await fetch(
        """
        SELECT * FROM notices
        WHERE html_chunk_status='pending'
        ORDER BY published_at DESC NULLS LAST, created_at DESC
        LIMIT $1
        """,
        limit,
    )


async def mark_html_chunked(article_id: str) -> None:
    await execute(
        "UPDATE notices SET html_chunk_status='done', updated_at=NOW() WHERE article_id=$1",
        article_id,
    )
