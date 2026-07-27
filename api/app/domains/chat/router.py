from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.core.security import get_current_user
from app.domains.chat.schemas import ChatRequest, ChatMessageResponse
from app.domains.chat.service import (
    clear_chat_session,
    echo_chat,
    get_chat_history,
    stream_chat
)


router = APIRouter(prefix="/api/chat", tags=["chat"])

@router.get("/history", response_model=list[ChatMessageResponse])
async def history(user: dict = Depends(get_current_user)):
    return await get_chat_history(user["user_id"])

@router.delete("/session")
async def delete_session(user: dict = Depends(get_current_user)):
    return await clear_chat_session(user["user_id"])

@router.post("/echo", response_model=ChatMessageResponse)
async def echo(
    request: ChatRequest,
    user: dict = Depends(get_current_user)
):
    return await echo_chat(user["user_id"], request)

@router.post("/stream")
async def stream(
    request: ChatRequest,
    user: dict = Depends(get_current_user)
):
    return StreamingResponse(
        stream_chat(user, request),
        media_type="text/event-stream"
    )