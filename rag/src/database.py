from __future__ import annotations

import asyncpg

from src.config import settings


_pool: asyncpg.Pool | None = None


async def connect() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(dsn=settings.database_url)
    return _pool


async def close() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


async def fetch(query: str, *args):
    pool = await connect()
    async with pool.acquire() as conn:
        return await conn.fetch(query, *args)


async def fetchrow(query: str, *args):
    pool = await connect()
    async with pool.acquire() as conn:
        return await conn.fetchrow(query, *args)


async def execute(query: str, *args) -> str:
    pool = await connect()
    async with pool.acquire() as conn:
        return await conn.execute(query, *args)


async def init_db() -> None:
    pool = await connect()
    async with pool.acquire() as conn:
        await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        await conn.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notices (
                article_id TEXT PRIMARY KEY,
                board_id TEXT,
                board_label TEXT,
                title TEXT NOT NULL,
                content TEXT,
                department TEXT,
                author TEXT,
                published_at TIMESTAMP,
                article_url TEXT NOT NULL UNIQUE,
                source_url TEXT,
                crawl_status TEXT NOT NULL DEFAULT 'crawled',
                html_chunk_status TEXT NOT NULL DEFAULT 'pending',
                embedding_status TEXT NOT NULL DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW()
            )
            """
        )
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notice_attachments (
                attachment_id TEXT PRIMARY KEY,
                article_id TEXT NOT NULL REFERENCES notices(article_id) ON DELETE CASCADE,
                filename TEXT NOT NULL,
                original_url TEXT,
                storage_path TEXT,
                content_type TEXT,
                file_ext TEXT,
                file_size BIGINT,
                file_hash TEXT,
                parser TEXT,
                download_status TEXT NOT NULL DEFAULT 'pending',
                parse_status TEXT NOT NULL DEFAULT 'pending',
                chunk_status TEXT NOT NULL DEFAULT 'pending',
                embedding_status TEXT NOT NULL DEFAULT 'pending',
                error_message TEXT,
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW(),
                UNIQUE(article_id, filename)
            )
            """
        )
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS document_elements (
                element_id TEXT PRIMARY KEY,
                article_id TEXT NOT NULL REFERENCES notices(article_id) ON DELETE CASCADE,
                attachment_id TEXT REFERENCES notice_attachments(attachment_id) ON DELETE CASCADE,
                source_type TEXT NOT NULL,
                element_type TEXT,
                page_number INTEGER,
                sheet_name TEXT,
                bbox JSONB,
                section_title TEXT,
                text TEXT NOT NULL,
                raw JSONB DEFAULT '{}'::jsonb,
                sort_order INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT NOW()
            )
            """
        )
        await conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS notice_chunks (
                chunk_id TEXT PRIMARY KEY,
                article_id TEXT NOT NULL REFERENCES notices(article_id) ON DELETE CASCADE,
                attachment_id TEXT REFERENCES notice_attachments(attachment_id) ON DELETE CASCADE,
                source_type TEXT NOT NULL,
                chunk_type TEXT NOT NULL DEFAULT 'text',
                title TEXT,
                filename TEXT,
                section_title TEXT,
                page_number INTEGER,
                bbox JSONB,
                content TEXT NOT NULL,
                content_tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED,
                metadata JSONB DEFAULT '{{}}'::jsonb,
                embedding vector({settings.embedding_dimension}),
                embedding_model TEXT,
                embedding_status TEXT NOT NULL DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW()
            )
            """
        )
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS attachment_artifacts (
                artifact_id TEXT PRIMARY KEY,
                attachment_id TEXT NOT NULL REFERENCES notice_attachments(attachment_id) ON DELETE CASCADE,
                artifact_type TEXT NOT NULL,
                storage_path TEXT,
                content TEXT,
                metadata JSONB DEFAULT '{}'::jsonb,
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW(),
                UNIQUE(attachment_id, artifact_type)
            )
            """
        )
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS admin_jobs (
                job_id TEXT PRIMARY KEY,
                job_type TEXT NOT NULL,
                target_type TEXT,
                status TEXT NOT NULL,
                total INTEGER NOT NULL DEFAULT 0,
                done INTEGER NOT NULL DEFAULT 0,
                message TEXT,
                error_message TEXT,
                stop_requested BOOLEAN NOT NULL DEFAULT FALSE,
                result JSONB,
                started_at TIMESTAMP,
                finished_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW()
            )
            """
        )
        await _create_indexes(conn)


async def _create_indexes(conn: asyncpg.Connection) -> None:
    statements = [
        "CREATE INDEX IF NOT EXISTS notices_published_at_idx ON notices(published_at DESC)",
        "CREATE INDEX IF NOT EXISTS notices_title_trgm_idx ON notices USING gin (title gin_trgm_ops)",
        "CREATE INDEX IF NOT EXISTS notice_attachments_article_id_idx ON notice_attachments(article_id)",
        "CREATE INDEX IF NOT EXISTS notice_attachments_filename_trgm_idx ON notice_attachments USING gin (filename gin_trgm_ops)",
        "CREATE INDEX IF NOT EXISTS document_elements_article_id_idx ON document_elements(article_id)",
        "CREATE INDEX IF NOT EXISTS document_elements_attachment_id_idx ON document_elements(attachment_id)",
        "CREATE INDEX IF NOT EXISTS notice_chunks_article_id_idx ON notice_chunks(article_id)",
        "CREATE INDEX IF NOT EXISTS notice_chunks_attachment_id_idx ON notice_chunks(attachment_id)",
        "CREATE INDEX IF NOT EXISTS notice_chunks_content_tsv_idx ON notice_chunks USING gin(content_tsv)",
        "CREATE INDEX IF NOT EXISTS notice_chunks_embedding_hnsw_idx ON notice_chunks USING hnsw (embedding vector_cosine_ops)",
        "CREATE INDEX IF NOT EXISTS attachment_artifacts_attachment_id_idx ON attachment_artifacts(attachment_id)",
        "CREATE INDEX IF NOT EXISTS admin_jobs_created_at_idx ON admin_jobs(created_at DESC)",
        "CREATE INDEX IF NOT EXISTS admin_jobs_status_idx ON admin_jobs(status)",
    ]
    for statement in statements:
        await conn.execute(statement)
