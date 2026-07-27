from __future__ import annotations

import json

from src.database import execute, fetch, fetchrow


async def start_job(job_id: str, job_type: str, target_type: str | None = None) -> None:
    await execute(
        """
        INSERT INTO admin_jobs (
            job_id, job_type, target_type, status, total, done, message,
            started_at, created_at, updated_at
        )
        VALUES ($1,$2,$3,'running',0,0,'started',NOW(),NOW(),NOW())
        """,
        job_id,
        job_type,
        target_type,
    )


async def snapshot_job(
    job_id: str,
    *,
    status: str,
    total: int,
    done: int,
    message: str,
    stop_requested: bool,
    result: dict | None = None,
) -> None:
    await execute(
        """
        UPDATE admin_jobs
        SET status=$2,
            total=$3,
            done=$4,
            message=$5,
            stop_requested=$6,
            result=$7::jsonb,
            updated_at=NOW()
        WHERE job_id=$1
        """,
        job_id,
        status,
        total,
        done,
        message,
        stop_requested,
        json.dumps(result) if result is not None else None,
    )


async def finish_job(
    job_id: str,
    *,
    status: str,
    total: int,
    done: int,
    message: str,
    error_message: str | None = None,
    result: dict | None = None,
) -> None:
    await execute(
        """
        UPDATE admin_jobs
        SET status=$2,
            total=$3,
            done=$4,
            message=$5,
            error_message=$6,
            result=$7::jsonb,
            finished_at=NOW(),
            updated_at=NOW()
        WHERE job_id=$1
        """,
        job_id,
        status,
        total,
        done,
        message,
        error_message,
        json.dumps(result) if result is not None else None,
    )


async def latest_job():
    return await fetchrow(
        """
        SELECT * FROM admin_jobs
        ORDER BY created_at DESC
        LIMIT 1
        """
    )


async def list_jobs(limit: int = 20):
    return await fetch(
        """
        SELECT *
        FROM admin_jobs
        ORDER BY created_at DESC
        LIMIT $1
        """,
        max(1, min(limit, 100)),
    )
