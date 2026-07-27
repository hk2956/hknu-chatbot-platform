from __future__ import annotations

import hashlib
import json

from src.database import execute, fetch, fetchrow


def artifact_id(attachment_id: str, artifact_type: str) -> str:
    digest = hashlib.sha1(f"{attachment_id}:{artifact_type}".encode()).hexdigest()
    return f"art_{digest}"


async def upsert_artifact(
    attachment_id: str,
    artifact_type: str,
    *,
    storage_path: str | None = None,
    content: str | None = None,
    metadata: dict | None = None,
) -> None:
    await execute(
        """
        INSERT INTO attachment_artifacts (
            artifact_id, attachment_id, artifact_type, storage_path, content, metadata, updated_at
        )
        VALUES ($1,$2,$3,$4,$5,$6::jsonb,NOW())
        ON CONFLICT (attachment_id, artifact_type) DO UPDATE SET
            storage_path=EXCLUDED.storage_path,
            content=EXCLUDED.content,
            metadata=EXCLUDED.metadata,
            updated_at=NOW()
        """,
        artifact_id(attachment_id, artifact_type),
        attachment_id,
        artifact_type,
        storage_path,
        content,
        json.dumps(metadata or {}),
    )


async def get_artifact(attachment_id: str, artifact_type: str = "html"):
    return await fetchrow(
        """
        SELECT * FROM attachment_artifacts
        WHERE attachment_id=$1 AND artifact_type=$2
        """,
        attachment_id,
        artifact_type,
    )


async def list_artifacts(attachment_id: str):
    return await fetch(
        """
        SELECT * FROM attachment_artifacts
        WHERE attachment_id=$1
        ORDER BY artifact_type
        """,
        attachment_id,
    )
