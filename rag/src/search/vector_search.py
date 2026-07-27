from __future__ import annotations

from src.config import settings
from src.database import fetch
from src.models import to_pgvector


async def vector_search(query_embedding: list[float], k: int):
    return await fetch(
        """
        SELECT
            c.chunk_id, c.article_id, c.attachment_id, c.source_type, c.title,
            c.filename, c.section_title, c.page_number, c.bbox, c.content,
            1.0 - (c.embedding <=> $1::vector) AS score,
            n.published_at, n.article_url
        FROM notice_chunks c
        JOIN notices n ON n.article_id = c.article_id
        WHERE c.embedding_status='done'
          AND c.embedding_model=$2
        ORDER BY c.embedding <=> $1::vector
        LIMIT $3
        """,
        to_pgvector(query_embedding),
        settings.embedding_model,
        k,
    )
