import traceback
import base64
from collections import deque
from collections.abc import AsyncIterator
from typing import Any, Literal

from pydantic_ai import BinaryContent, UsageLimits
from pydantic_ai.messages import (
    PartStartEvent,
    TextPart,
    TextPartDelta,
    ThinkingPart,
    ThinkingPartDelta,
    PartDeltaEvent,
    ToolCallPart
)

from app.ai.agent import hankyung_agent
from app.ai.prompt_builder import build_system_prompt
from app.ai.schemas import AgentDeps
from app.ai.tools import chat_toolset, tour_toolset
from app.db.repositories.session_repository import load_session, save_session

from app.core.config import get_settings

from app.ai.sse import (
    error_event,
    text_event,
    think_event,
    tool_event
)
from app.ai.message_pipeline import prepare_history_for_agent


EMOTION_MAX_LEN = 20



def _get_tool_query(part: ToolCallPart) -> str | None:
    """
    ToolCallPart에서 화면 표시용 query 추출
    """
    try:
        args = part.args_as_dict()
    except Exception:
        return None

    for key in (
        "query",
        "expression",
        "operation",
        "building_id",
        "from_building",
        "to_building",
        "from_date",
        "to_date",
    ):
        value = args.get(key)
        if(value):
            return str(value)

    return None


def _buffer_text_for_emotion(content: str, buffer: deque[str]) -> list[str]:
    chunks: list[str] = []

    for char in content:
        buffer.append(char)

        if char == "]":
            buffered = list(buffer)

            try:
                bracket_index = len(buffered) - 1 - buffered[::-1].index("[")
            except ValueError:
                bracket_index = -1

            if bracket_index > 0:
                chunks.append("".join(buffered[:bracket_index]))
                tag = "".join(buffered[bracket_index:])
            else:
                tag = "".join(buffered)

            chunks.append(tag)
            buffer.clear()
            continue

        if len(buffer) <= EMOTION_MAX_LEN:
            continue

        buffered = list(buffer)

        try:
            bracket_index = buffered.index("[")
        except ValueError:
            chunks.append("".join(buffer))
            buffer.clear()
            continue

        if bracket_index > 0:
            chunks.append("".join(buffered[:bracket_index]))
            buffer.clear()
            buffer.extend(buffered[bracket_index:])

        elif not "".join(buffered).startswith("[EMOTION:"):
            chunks.append(buffer.popleft())

    return [chunk for chunk in chunks if chunk]


def _flush_emotion_buffer(buffer: deque[str]) -> str | None:
    if not buffer:
        return None

    content = "".join(buffer)
    buffer.clear()
    return content


def _build_prompt(message: str, images: list[Any] | None):
    if not images:
        return message

    text = message.strip() or "첨부된 이미지를 보고 사용자가 알아야 할 내용을 설명해 주세요."
    prompt: list[Any] = [text]

    for image in images:
        prompt.append(
            BinaryContent(
                data=base64.b64decode(image.base64),
                media_type=image.media_type or "image/jpeg",
            )
        )

    return prompt


def _part_start_content(event: PartStartEvent) -> tuple[str, str] | None:
    part = event.part

    if isinstance(part, TextPart) and part.content:
        return "text", part.content

    if isinstance(part, ThinkingPart) and part.content:
        return "thinking", part.content

    return None


async def stream_chat_response(
    user_id: str,
    message: str,
    deps: AgentDeps,
    images: list[Any] | None = None,
    tool_mode: Literal["chat", "tour"] = "chat",
    include_history: bool = True,
) -> AsyncIterator[str]:

    settings = get_settings()
    full_history = await load_session(user_id) if include_history else []
    system_prompt = build_system_prompt(deps)

    history = prepare_history_for_agent(
        full_history,
        max_runs=settings.chat_window_size,
        tool_window=settings.tool_window_size,
        system_prompt=system_prompt,
    )
    prompt = _build_prompt(message, images)
    if tool_mode == "tour":
        toolsets = [tour_toolset]
    else:
        toolsets = [chat_toolset]

    try:
        async with hankyung_agent.iter(
            prompt,
            message_history=history,
            deps=deps,
            usage_limits=UsageLimits(
                request_limit=10,
                tool_calls_limit=20,
            ),
            toolsets=toolsets
        ) as agent_run:
            async for node in agent_run:
                if(hankyung_agent.is_model_request_node(node)):
                    async with node.stream(agent_run.ctx) as stream:
                        emotion_buffer: deque[str] = deque()

                        async for event in stream:
                            if isinstance(event, PartStartEvent):
                                start_content = _part_start_content(event)

                                if start_content is None:
                                    continue

                                kind, content = start_content

                                if kind == "thinking":
                                    yield think_event(content)
                                else:
                                    for chunk in _buffer_text_for_emotion(
                                        content,
                                        emotion_buffer,
                                    ):
                                        yield text_event(chunk)

                                continue

                            if not isinstance(event, PartDeltaEvent):
                                continue

                            if(isinstance(event.delta, ThinkingPartDelta)):
                                content = event.delta.content_delta
                                if(content):
                                    yield think_event(content)

                            if(isinstance(event.delta, TextPartDelta)):
                                content = event.delta.content_delta
                                if content:
                                    for chunk in _buffer_text_for_emotion(
                                        content,
                                        emotion_buffer,
                                    ):
                                        yield text_event(chunk)

                        remaining = _flush_emotion_buffer(emotion_buffer)

                        if remaining:
                            yield text_event(remaining)

                elif(hankyung_agent.is_call_tools_node(node)):
                    for part in node.model_response.parts:
                        if(isinstance(part, ToolCallPart)):
                            yield tool_event(
                                name=part.tool_name,
                                query=_get_tool_query(part)
                            )

                    async with node.stream(agent_run.ctx) as tool_stream:
                        async for _ in tool_stream:
                            pass

                elif(hankyung_agent.is_end_node(node)):
                    new_messages = agent_run.result.all_messages()
                    await save_session(user_id, new_messages)
                    # yield done_event()

    except Exception as e:
        if(settings.app_env == "local"):
            print("\n" + "=" * 80)
            print(f"[AI STREAM ERROR] {type(e).__name__}: {e}")
            traceback.print_exc()
            print("=" * 80 + "\n")

        yield error_event("일시적인 오류가 발생했습니다. 다시 시도해 주세요.")
