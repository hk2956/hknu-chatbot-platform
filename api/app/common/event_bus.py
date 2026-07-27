# app/common/event_bus.py

import asyncio
import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class UIEvent:
    event: str
    data: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=datetime.utcnow)


class InMemoryEventBus:
    def __init__(self):
        self._queues: dict[str, asyncio.Queue[UIEvent | None]] = {}
        self._active_tokens: dict[str, str] = {}
        self._shutdown = False

    def get_queue(self, session_id: str) -> asyncio.Queue[UIEvent | None]:
        if session_id not in self._queues:
            self._queues[session_id] = asyncio.Queue(maxsize=100)
        return self._queues[session_id]

    def remove_queue(self, session_id: str) -> None:
        self._queues.pop(session_id, None)
        self._active_tokens.pop(session_id, None)

    def activate(self, session_id: str) -> str:
        token = str(uuid.uuid4())
        self._active_tokens[session_id] = token
        self.get_queue(session_id)
        return token

    def is_active(self, session_id: str, token: str) -> bool:
        return self._active_tokens.get(session_id) == token

    async def publish(
        self,
        session_id: str,
        event: str,
        data: dict[str, Any] | None = None,
    ) -> None:
        q = self.get_queue(session_id)
        ui_event = UIEvent(event=event, data=data or {})

        # queue가 꽉 차면 오래된 이벤트 하나 버림
        if q.full():
            try:
                dropped_event = q.get_nowait()
                logger.warning(
                    "ui_event_queue_full dropped_event=%s session_id=%s event=%s",
                    dropped_event.event if dropped_event else None,
                    session_id,
                    event,
                )
            except asyncio.QueueEmpty:
                pass

        await q.put(ui_event)
        logger.info(
            "ui_event_published session_id=%s event=%s event_id=%s data=%s queue_size=%s",
            session_id,
            event,
            ui_event.id,
            ui_event.data,
            q.qsize(),
        )

    def shutdown_all(self) -> None:
        self._shutdown = True
        for q in self._queues.values():
            try:
                q.put_nowait(None)
            except asyncio.QueueFull:
                pass

    def is_shutdown(self) -> bool:
        return self._shutdown


event_bus = InMemoryEventBus()


def format_sse(event: UIEvent) -> str:
    payload = json.dumps(event.data, ensure_ascii=False)

    return (
        f"id: {event.id}\n"
        f"event: {event.event}\n"
        f"data: {payload}\n\n"
    )


def heartbeat() -> str:
    return ": ping\n\n"
