from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from src.repositories import jobs as job_repo

logger = logging.getLogger(__name__)

class JobStopped(Exception):
    pass


@dataclass
class RuntimeJob:
    job_id: str
    name: str
    target_type: str | None = None
    status: str = "running"
    total: int = 0
    done: int = 0
    message: str = "started"
    stop_requested: bool = False
    error: str | None = None
    result: dict[str, Any] | None = None
    started_at: float = field(default_factory=time.monotonic)
    last_persisted_at: float = 0.0

    @property
    def running(self) -> bool:
        return self.status == "running"


class JobContext:
    def __init__(self, runner: JobRunner, state: RuntimeJob) -> None:
        self._runner = runner
        self.state = state

    async def checkpoint(self) -> None:
        if self.state.stop_requested:
            raise JobStopped("job stop requested")
        await self._runner.persist_if_due()

    async def progress(
        self,
        *,
        total: int | None = None,
        done: int | None = None,
        message: str | None = None,
        increment: int = 0,
        force: bool = False,
    ) -> None:
        if total is not None:
            self.state.total = total
        if done is not None:
            self.state.done = done
        if increment:
            self.state.done += increment
        if message is not None:
            self.state.message = message
        if force:
            await self._runner.persist_snapshot()
        else:
            await self._runner.persist_if_due()


JobHandler = Callable[[JobContext], Awaitable[dict[str, Any]]]


class JobRunner:
    def __init__(self, snapshot_interval: float = 3.0) -> None:
        self._snapshot_interval = snapshot_interval
        self._start_guard = asyncio.Lock()
        self._current: RuntimeJob | None = None
        self._task: asyncio.Task | None = None

    async def start(
        self,
        name: str,
        handler: JobHandler,
        *,
        target_type: str | None = None,
    ) -> dict[str, Any]:
        async with self._start_guard:
            if self._current is not None:
                return {
                    "ok": False,
                    "message": "job already running",
                    "job": self.get_state(),
                }
            try:
                state = RuntimeJob(
                    job_id=f"job_{uuid.uuid4().hex}",
                    name=name,
                    target_type=target_type,
                )
                self._current = state
                await job_repo.start_job(state.job_id, name, target_type)
                await self.persist_snapshot()
                self._task = asyncio.create_task(self._run(handler, state))
                return {
                    "ok": True,
                    "job_id": state.job_id,
                    "name": name,
                    "status": state.status,
                }
            except Exception:
                self._current = None
                raise

    async def _run(self, handler: JobHandler, state: RuntimeJob) -> None:
        ctx = JobContext(self, state)
        try:
            result = await handler(ctx)
            state.status = "succeeded"
            state.message = "done"
            state.result = result
            await job_repo.finish_job(
                state.job_id,
                status=state.status,
                total=state.total,
                done=state.done,
                message=state.message,
                result=result,
            )
        except JobStopped as exc:
            state.status = "stopped"
            state.message = str(exc)
            await job_repo.finish_job(
                state.job_id,
                status=state.status,
                total=state.total,
                done=state.done,
                message=state.message,
            )
        except asyncio.CancelledError:
            state.status = "stopped"
            state.message = "server shutdown"
            await job_repo.finish_job(
                state.job_id,
                status=state.status,
                total=state.total,
                done=state.done,
                message=state.message,
            )
            raise
        except Exception as exc:
            logger.exception(
                "background job failed job_id=%s name=%s",
                state.job_id,
                state.name,
            )
            state.status = "failed"
            state.error = str(exc)
            state.message = "failed"
            await job_repo.finish_job(
                state.job_id,
                status=state.status,
                total=state.total,
                done=state.done,
                message=state.message,
                error_message=state.error,
            )
        finally:
            self._current = None
            self._task = None

    def get_state(self) -> dict[str, Any]:
        if not self._current:
            return {
                "running": False,
                "name": None,
                "total": 0,
                "done": 0,
                "message": "idle",
                "stop_requested": False,
                "error": None,
            }
        return {
            "running": self._current.running,
            "job_id": self._current.job_id,
            "name": self._current.name,
            "target_type": self._current.target_type,
            "status": self._current.status,
            "total": self._current.total,
            "done": self._current.done,
            "message": self._current.message,
            "stop_requested": self._current.stop_requested,
            "error": self._current.error,
            "result": self._current.result,
            "elapsed_seconds": round(time.monotonic() - self._current.started_at, 1),
        }

    async def request_stop(self, reason: str = "stop requested") -> dict[str, Any]:
        if not self._current:
            return {"ok": True, "message": "no running job"}
        self._current.stop_requested = True
        self._current.message = reason
        await self.persist_snapshot()
        return {"ok": True, "job_id": self._current.job_id, "message": reason}

    async def persist_if_due(self) -> None:
        if not self._current:
            return
        now = time.monotonic()
        if now - self._current.last_persisted_at >= self._snapshot_interval:
            await self.persist_snapshot()

    async def persist_snapshot(self) -> None:
        if not self._current:
            return
        await job_repo.snapshot_job(
            self._current.job_id,
            status=self._current.status,
            total=self._current.total,
            done=self._current.done,
            message=self._current.message,
            stop_requested=self._current.stop_requested,
            result=self._current.result,
        )
        self._current.last_persisted_at = time.monotonic()

    async def shutdown(self, grace_period: float = 30.0) -> None:
        if not self._task or not self._current:
            return
        await self.request_stop("server shutdown")
        try:
            await asyncio.wait_for(self._task, timeout=grace_period)
        except TimeoutError:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass


job_runner = JobRunner()
