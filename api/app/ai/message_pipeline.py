# app/ai/message_pipeline.py

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable

from pydantic_ai.messages import (
    ModelRequest,
    ModelResponse,
    SystemPromptPart,
    ThinkingPart,
    UserPromptPart,
    ToolReturnPart,
    ToolCallPart,
    TextPart,
)

THINK_MARKER_PATTERN = re.compile(r"</?think>", re.IGNORECASE)
MAX_TOOL_RETURN_CHARS = 6000

MessageTransform = Callable[[list], list]


@dataclass
class MessagePipeline:
    messages: list

    def apply(self, transform: MessageTransform) -> "MessagePipeline":
        self.messages = transform(self.messages)
        return self

    def strip_thinking(self) -> "MessagePipeline":
        self.messages = strip_thinking_parts(self.messages)
        return self

    def strip_system(self) -> "MessagePipeline":
        self.messages = strip_system_parts(self.messages)
        return self

    def strip_images(self) -> "MessagePipeline":
        self.messages = strip_image_parts(self.messages)
        return self

    def normalize_text(self) -> "MessagePipeline":
        # 중요: messages 전체는 normalize_text_parts로 처리해야 한다.
        self.messages = normalize_text_parts(self.messages)
        return self

    def window_by_runs(self, max_runs: int) -> "MessagePipeline":
        self.messages = get_history_by_runs(self.messages, max_runs=max_runs)
        return self

    def strip_tool_parts(self, tool_window: int) -> "MessagePipeline":
        self.messages = strip_tool_parts(self.messages, tool_window=tool_window)
        return self

    def truncate_tool_returns(self) -> "MessagePipeline":
        self.messages = truncate_tool_return_parts(self.messages)
        return self

    def prepend_system_prompt(self, content: str | None) -> "MessagePipeline":
        self.messages = prepend_system_prompt(self.messages, content)
        return self

    def to_list(self) -> list:
        return self.messages


def _rebuild_message(message, parts: list):
    """
    기존 메시지 타입을 유지하면서 parts만 교체한다.
    parts가 비어 있으면 None 반환.
    """
    if not parts:
        return None

    if isinstance(message, ModelRequest):
        return ModelRequest(
            parts=parts,
            timestamp=message.timestamp,
            run_id=message.run_id,
        )

    if isinstance(message, ModelResponse):
        return ModelResponse(
            parts=parts,
            timestamp=message.timestamp,
            run_id=message.run_id,
        )

    return message


def normalize_text_content(content: Any) -> str:
    """
    TextPart.content를 항상 str로 정규화한다.
    - 정상: str 그대로 처리
    - 비정상: list[str]이면 문자열로 합침
    - 그 외: str() 변환
    - <think>, </think> 마커 제거
    """
    if content is None:
        return ""

    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        if all(isinstance(item, str) for item in content):
            text = "".join(content)
        else:
            text = str(content)
    else:
        text = str(content)

    return THINK_MARKER_PATTERN.sub("", text).strip()


def normalize_text_parts(messages: list) -> list:
    """
    ModelResponse의 TextPart.content를 정규화한다.
    messages 전체를 문자열 정규화 함수에 넣으면 안 된다.
    """
    result = []

    for message in messages:
        if not isinstance(message, ModelResponse):
            result.append(message)
            continue

        new_parts = []

        for part in message.parts:
            if isinstance(part, TextPart):
                cleaned = normalize_text_content(part.content)

                if cleaned:
                    new_parts.append(TextPart(content=cleaned))
            else:
                new_parts.append(part)

        rebuilt = _rebuild_message(message, new_parts)
        if rebuilt is not None:
            result.append(rebuilt)

    return result


def strip_thinking_parts(messages: list) -> list:
    """
    ThinkingPart 제거.
    """
    result = []

    for message in messages:
        parts = getattr(message, "parts", None)

        if not parts:
            result.append(message)
            continue

        new_parts = [
            part for part in parts
            if not isinstance(part, ThinkingPart)
        ]

        rebuilt = _rebuild_message(message, new_parts)
        if rebuilt is not None:
            result.append(rebuilt)

    return result


def strip_system_parts(messages: list) -> list:
    """
    SystemPromptPart 제거.
    시스템 프롬프트는 매 요청마다 새로 구성하므로 DB history에 저장하지 않는다.
    """
    result = []

    for message in messages:
        if not isinstance(message, ModelRequest):
            result.append(message)
            continue

        new_parts = [
            part for part in message.parts
            if not isinstance(part, SystemPromptPart)
        ]

        rebuilt = _rebuild_message(message, new_parts)
        if rebuilt is not None:
            result.append(rebuilt)

    return result


def strip_image_parts(messages: list) -> list:
    """
    UserPromptPart에 이미지가 포함된 경우 텍스트만 남긴다.
    이미지 binary/base64를 세션 DB에 계속 저장하지 않기 위함.
    """
    result = []

    for message in messages:
        if not isinstance(message, ModelRequest):
            result.append(message)
            continue

        new_parts = []

        for part in message.parts:
            if isinstance(part, UserPromptPart) and isinstance(part.content, list):
                text_only = " ".join(
                    item for item in part.content
                    if isinstance(item, str)
                ).strip()

                if text_only:
                    new_parts.append(
                        UserPromptPart(
                            content=text_only,
                            timestamp=part.timestamp,
                        )
                    )
            else:
                new_parts.append(part)

        rebuilt = _rebuild_message(message, new_parts)
        if rebuilt is not None:
            result.append(rebuilt)

    return result


def get_history_by_runs(messages: list, max_runs: int = 5) -> list:
    """
    run_id 기준으로 최근 N개의 run만 남긴다.
    tool call / tool return 쌍이 깨지는 것을 줄이기 위해 메시지 단위가 아니라 run 단위로 자른다.
    """
    runs: dict[str, list] = {}

    for message in messages:
        run_id = getattr(message, "run_id", None)

        if run_id is None:
            continue

        if run_id not in runs:
            runs[run_id] = []

        runs[run_id].append(message)

    recent_runs = list(runs.values())[-max_runs:]

    return [
        message
        for run in recent_runs
        for message in run
    ]


def strip_tool_parts(messages: list, tool_window: int) -> list:
    """
    최근 tool_window개의 ToolReturnPart만 유지한다.
    ToolReturnPart를 제거하면 대응되는 ToolCallPart도 함께 제거한다.
    """
    result = []
    skip_next_call = False

    for message in reversed(messages):
        parts = getattr(message, "parts", [])

        is_tool_return = (
            isinstance(message, ModelRequest)
            and any(isinstance(part, ToolReturnPart) for part in parts)
        )

        is_tool_call = (
            isinstance(message, ModelResponse)
            and any(isinstance(part, ToolCallPart) for part in parts)
        )

        if is_tool_return:
            # 기존 코드의 tool_windwo 오타 수정
            if tool_window > 0:
                tool_window -= 1
                result.insert(0, message)
                skip_next_call = False
            else:
                skip_next_call = True

        elif is_tool_call:
            if not skip_next_call:
                result.insert(0, message)
            skip_next_call = False

        else:
            result.insert(0, message)

    return result


def truncate_tool_return_parts(messages: list) -> list:
    """Bound persisted tool results so old RAG output cannot exhaust model context."""
    result = []

    for message in messages:
        parts = getattr(message, "parts", None)
        if not parts:
            result.append(message)
            continue

        new_parts = []
        for part in parts:
            if isinstance(part, ToolReturnPart) and isinstance(part.content, str):
                if len(part.content) > MAX_TOOL_RETURN_CHARS:
                    content = (
                        part.content[:MAX_TOOL_RETURN_CHARS]
                        + "\n\n[이전 도구 결과가 길어 일부만 보존되었습니다.]"
                    )
                    new_parts.append(
                        ToolReturnPart(
                            tool_name=part.tool_name,
                            content=content,
                            tool_call_id=part.tool_call_id,
                            metadata=part.metadata,
                            timestamp=part.timestamp,
                            outcome=part.outcome,
                        )
                    )
                    continue
            new_parts.append(part)

        rebuilt = _rebuild_message(message, new_parts)
        if rebuilt is not None:
            result.append(rebuilt)

    return result


def prepend_system_prompt(messages: list, content: str | None) -> list:
    """
    모델 호출 직전에 SystemPromptPart를 명시적으로 붙인다.
    DB 저장 전에는 strip_system_parts가 제거하므로 세션에는 남지 않는다.
    """
    if not content:
        return messages

    return [
        ModelRequest(parts=[SystemPromptPart(content=content)]),
        *messages,
    ]


def prepare_history_for_agent(
    messages: list,
    *,
    max_runs: int,
    tool_window: int,
    system_prompt: str | None = None,
) -> list:
    """
    모델에 다시 넣을 history 정리용 파이프라인.
    """
    return (
        MessagePipeline(messages)
        .strip_thinking()
        .strip_system()
        .normalize_text()
        .window_by_runs(max_runs=max_runs)
        .strip_tool_parts(tool_window=tool_window)
        .truncate_tool_returns()
        .prepend_system_prompt(system_prompt)
        .to_list()
    )


def prepare_messages_for_save(messages: list) -> list:
    """
    DB 저장 전 정리용 파이프라인.
    """
    return (
        MessagePipeline(messages)
        .strip_thinking()
        .strip_system()
        .strip_images()
        .normalize_text()
        .truncate_tool_returns()
        .to_list()
    )


def merge_new_messages(existing: list, new_messages: list) -> list:
    """
    기존 세션에 새 run만 병합한다.
    같은 run_id가 이미 있으면 중복 저장하지 않는다.
    """
    clean_new = prepare_messages_for_save(new_messages)

    existing_run_ids = {
        getattr(message, "run_id", None)
        for message in existing
        if getattr(message, "run_id", None)
    }

    new_only = [
        message
        for message in clean_new
        if getattr(message, "run_id", None) is not None
        and getattr(message, "run_id", None) not in existing_run_ids
    ]

    return existing + new_only
