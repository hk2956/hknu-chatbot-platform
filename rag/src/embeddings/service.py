from __future__ import annotations

import hashlib
import logging

from src.config import settings
from src.embeddings.llama_cpp_client import create_embedding
from src.jobs.runner import JobContext
from src.repositories import chunks as chunk_repo

logger = logging.getLogger(__name__)

# llama.cpp embedding server in this deployment uses a physical batch size of
# 512 tokens. Korean text and table-heavy chunks can tokenize densely, so keep a
# conservative character guard before sending text to the server. 480 chars was
# still observed around 522 tokens on dense PDF chunks, so keep a wider margin.
MAX_EMBED_CHARS = 360


async def embed_text(text: str) -> list[float]:
    return await create_embedding(text)


async def embed_pending_chunks(
    source_type: str | None = None,
    file_exts: list[str] | None = None,
    limit: int = 100,
    ctx: JobContext | None = None,
) -> int:
    rows = await chunk_repo.pending_embeddings(
        source_type=source_type,
        file_exts=file_exts,
        limit=limit,
    )
    if ctx:
        await ctx.progress(total=len(rows), done=0, message="embedding chunks", force=True)
    embedded = 0
    for processed, row in enumerate(rows, start=1):
        if ctx:
            await ctx.checkpoint()
        try:
            content = _trim_for_embedding(row["content"])
            embedding = await create_embedding(content)
            await chunk_repo.save_embedding(row["chunk_id"], embedding, settings.embedding_model)
            embedded += 1
        except Exception:
            logger.exception(
                "chunk embedding failed chunk_id=%s source_type=%s",
                row["chunk_id"],
                row["source_type"],
            )
            await chunk_repo.mark_embedding_failed(row["chunk_id"])
        if ctx:
            await ctx.progress(done=processed, message=f"embedding {row['source_type']}")
    return embedded


def _trim_for_embedding(text: str) -> str:
    if len(text) <= MAX_EMBED_CHARS:
        return text
    # Last-resort guard for llama.cpp physical batch limits. Normal chunking
    # should keep content below this; this prevents one large legacy chunk from
    # failing the whole job.
    prefix = text[:MAX_EMBED_CHARS]
    digest = hashlib.sha1(text.encode()).hexdigest()[:10]
    return f"{prefix}\n[TRUNCATED:{digest}]"
