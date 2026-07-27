from collections.abc import AsyncIterator

from pydantic_ai.messages import ModelRequest, ModelResponse, TextPart, UserPromptPart
from app.ai.schemas import AgentDeps
from app.ai.stream import stream_chat_response
from app.ai.tour_stream import stream_tour_response

from app.db.repositories.session_repository import (
    clear_session,
    load_session,
    save_session
)
from app.domains.kiosk.service import get_profile_for_kiosk
from app.domains.tour.service import (
    clear_tour,
    is_tour_active,
)

from app.domains.chat.schemas import ChatRequest


def _extract_history(messages: list) -> list[dict]:
    result = list()

    for message in messages:
        if (isinstance(message, ModelRequest)):
            for part in message.parts:
                if(isinstance(part, UserPromptPart)):
                    content = part.content

                    if(isinstance(content, str)):
                        result.append({
                            "role": "user",
                            "content": content
                        })
                    elif(isinstance(content, list)):
                        texts = [p for p in content if isinstance(p, str)]
                        if(texts):
                            result.append({
                                "role":"user",
                                "content":" ".join(texts)
                            })
        elif(isinstance(message, ModelResponse)):
            for part in message.parts:
                if(isinstance(part, TextPart)):
                    result.append({
                        "role":"assistant",
                        "content":part.content
                    })

    return result




async def get_chat_history(user_id: str) -> list[dict]:
    messages= await load_session(user_id)
    return _extract_history(messages)

async def clear_chat_session(user_id: str) -> dict:
    await clear_session(user_id)
    clear_tour(user_id)
    return {"message" : "대화 기록이 초기화되었습니다."}

async def echo_chat(user_id: str, req: ChatRequest) -> dict:
    messages = await load_session(user_id)

    user_message = ModelRequest(
        parts = [
            UserPromptPart(content=req.message)
        ]
    )

    assistant_message = ModelResponse(
        parts = [
            TextPart(content=f"echo: {req.message}")
        ]
    )

    messages.extend([user_message, assistant_message])
    await save_session(user_id, messages)

    return {
        "role" : "assistant",
        "content" : f"echo: {req.message}"
    }


async def create_agent_deps(user: dict) -> AgentDeps:
    role = user["role"]
    kiosk_profile = None

    if role == "kiosk":
        kiosk_profile = await get_profile_for_kiosk(user["user_id"])

    return AgentDeps(
        user_id=user["user_id"],
        user_name=user["name"],
        department=user["department"],
        role=role,
        client_type="kiosk" if role == "kiosk" else "web",
        is_admin=role=="admin",
        kiosk_profile=kiosk_profile,
    )

async def stream_chat(
    user: dict,
    req: ChatRequest
) -> AsyncIterator[str]:
    deps = await create_agent_deps(user)
    user_id = user["user_id"]

    if deps.role == "kiosk" and is_tour_active(user_id):
        async for chunk in stream_tour_response(
            user_id=user_id,
            message=req.message,
            deps=deps,
            images=req.images,
        ):
            yield chunk
        return

    async for chunk in stream_chat_response(
        user_id=user_id,
        message=req.message,
        deps=deps,
        images=req.images,
    ):
        yield chunk
