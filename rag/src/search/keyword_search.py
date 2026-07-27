from __future__ import annotations

from src.database import fetch


async def keyword_search(query: str, k: int):
    return await fetch(
        """
        SELECT
            c.chunk_id, c.article_id, c.attachment_id, c.source_type, c.title,
            c.filename, c.section_title, c.page_number, c.bbox, c.content,
            ts_rank_cd(c.content_tsv, plainto_tsquery('simple', $1)) AS score,
            n.published_at, n.article_url
        FROM notice_chunks c
        JOIN notices n ON n.article_id = c.article_id
        WHERE c.content_tsv @@ plainto_tsquery('simple', $1)
        ORDER BY score DESC, n.published_at DESC NULLS LAST
        LIMIT $2
        """,
        query,
        k,
    )


async def title_filename_search(query: str, k: int):
    return await fetch(
        """
        SELECT
            c.chunk_id, c.article_id, c.attachment_id, c.source_type, c.title,
            c.filename, c.section_title, c.page_number, c.bbox, c.content,
            GREATEST(similarity(c.title, $1), similarity(COALESCE(c.filename,''), $1)) AS score,
            n.published_at, n.article_url
        FROM notice_chunks c
        JOIN notices n ON n.article_id = c.article_id
        WHERE similarity(c.title, $1) > 0.1 OR similarity(COALESCE(c.filename,''), $1) > 0.1
        ORDER BY score DESC, n.published_at DESC NULLS LAST
        LIMIT $2
        """,
        query,
        k,
    )
