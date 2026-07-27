# app/domains/events/router.py

import asyncio

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.common.event_bus import event_bus, format_sse, heartbeat
from app.core.security import decode_access_token


router = APIRouter(prefix="/api/events", tags=["events"])
security = HTTPBearer()


def get_current_session(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> str:
    payload = decode_access_token(credentials.credentials)

    if not payload:
        raise HTTPException(status_code=401, detail="유효하지 않은 토큰입니다.")

    session_id = payload.get("user_id") or payload.get("kiosk_id")

    if not session_id:
        raise HTTPException(status_code=401, detail="토큰에 식별자가 없습니다.")

    return session_id


async def event_generator(session_id: str, token: str):
    q = event_bus.get_queue(session_id)

    try:
        yield heartbeat()

        while True:
            if not event_bus.is_active(session_id, token):
                return

            try:
                event = await asyncio.wait_for(q.get(), timeout=25)

                if event is None:
                    return

                if not event_bus.is_active(session_id, token):
                    return

                yield format_sse(event)

            except asyncio.TimeoutError:
                if event_bus.is_shutdown():
                    return

                yield heartbeat()

    except asyncio.CancelledError:
        raise

    finally:
        if event_bus.is_active(session_id, token):
            event_bus.remove_queue(session_id)


@router.get("/stream")
async def events_stream(session_id: str = Depends(get_current_session)):
    token = event_bus.activate(session_id)

    return StreamingResponse(
        event_generator(session_id, token),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

class TestEventRequest(BaseModel):
    event: str = "ui.toast"
    data: dict = {"message": "SSE test"}


@router.post("/test")
async def publish_test_event(
    req: TestEventRequest,
    session_id: str = Depends(get_current_session),
):
    await event_bus.publish(
        session_id=session_id,
        event=req.event,
        data=req.data,
    )
    return {"ok": True}
