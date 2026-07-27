from collections.abc import AsyncIterator
import logging
from typing import Literal

from pydantic import BaseModel
from pydantic_ai import Agent, UsageLimits

from app.ai.agent import _get_model
from app.ai.schemas import AgentDeps
from app.ai.sse import tool_event
from app.ai.stream import stream_chat_response
from app.domains.tour.service import advance_tour, finish_tour


logger = logging.getLogger(__name__)


class TourIntent(BaseModel):
    intent: Literal["proceed", "chat", "stop"]


tour_intent_agent = Agent(
    _get_model(),
    output_type=TourIntent,
    system_prompt=(
        "사용자의 메시지를 보고 캠퍼스 투어 진행 의도를 분류하라.\n\n"
        "반드시 다음 셋 중 하나만 선택한다.\n"
        "proceed - 다음 장소로 진행하길 원함. 예: 응, 네, 좋아, 다음, 계속, 가자\n"
        "chat - 현재 투어 장소에 대한 질문, 일반 질문, 잡담, 애매한 응답\n"
        "stop - 투어를 중단하거나 종료하길 원함. 예: 그만, 종료, 취소, 중단, 싫어\n\n"
        "확실하지 않으면 chat으로 분류한다."
    ),
)


async def _determine_tour_intent(message: str, deps: AgentDeps) -> str:
    try:
        result = await tour_intent_agent.run(
            message,
            deps=deps,
            usage_limits=UsageLimits(request_limit=5, tool_calls_limit=0),
        )
        logger.info(
            "tour_intent_classified user_id=%s intent=%s message=%s",
            deps.user_id,
            result.output.intent,
            message,
        )
        return result.output.intent
    except Exception:
        logger.exception(
            "tour_intent_classification_failed user_id=%s message=%s",
            deps.user_id,
            message,
        )
        return "chat"


def _tour_step_prompt(result: dict) -> str:
    if result.get("status") == "route_failed":
        return (
            f"[투어 경로 오류] {result.get('name')}까지 이동하는 경로를 찾지 못했다.\n"
            "사용자에게 경로를 찾지 못했다고 짧게 알리고, 잠시 후 다시 시도하거나 투어를 종료할지 물어봐라."
        )

    description = result.get("description")
    description_text = f"\n건물 설명: {description}" if description else ""

    if result.get("status") == "final_step":
        next_instruction = (
            "이 장소가 마지막 투어 장소다. 다음 장소로 이동하자고 말하지 말고, "
            "투어를 마치고 출발지로 돌아갈지 물어봐라."
        )
    else:
        next_instruction = "안내 후 다음 장소로 이동할지 물어봐라."

    return (
        f"[투어 {result['step']}단계] 지금 {result['name']}으로 이동하는 경로가 "
        f"지도에 표시됐다.\n"
        f"반드시 {result['name']} 건물만 안내해라. 다른 투어 장소를 앞서 말하지 마라."
        f"{description_text}\n"
        f"남은 장소 수: {result['remaining_count']}\n"
        f"{next_instruction}"
    )


def _tour_end_prompt(result: dict) -> str:
    if result.get("return_route_found") is False:
        route_text = "출발지로 돌아가는 경로는 찾지 못했다고 알려라.\n"
    else:
        route_text = "출발지로 돌아가는 경로도 지도에 표시됐다고 알려라.\n"

    return (
        "투어가 모두 끝났다. 짧게 마무리 인사를 해라. "
        f"{route_text}"
        f"서버 결과: {result.get('message', '')}"
    )


async def stream_tour_response(
    user_id: str,
    message: str,
    deps: AgentDeps,
    images: list | None = None,
) -> AsyncIterator[str]:
    if images:
        logger.info(
            "tour_stream_images_passthrough user_id=%s image_count=%s",
            user_id,
            len(images),
        )
        async for chunk in stream_chat_response(
            user_id=user_id,
            message=message,
            deps=deps,
            images=images,
            tool_mode="tour",
        ):
            yield chunk
        return

    intent = await _determine_tour_intent(message, deps)
    logger.info("tour_stream_intent user_id=%s intent=%s", user_id, intent)

    if intent == "proceed":
        yield tool_event("continue_campus_tour")
        result = await advance_tour(user_id)
        logger.info("tour_stream_advance_result user_id=%s result=%s", user_id, result)
        prompt = (
            _tour_end_prompt(result)
            if result.get("status") == "ended"
            else _tour_step_prompt(result)
        )
        include_history = result.get("status") != "ended"
    elif intent == "stop":
        yield tool_event("stop_campus_tour")
        result = await finish_tour(user_id, return_home=True)
        logger.info("tour_stream_finish_result user_id=%s result=%s", user_id, result)
        prompt = _tour_end_prompt(result)
        include_history = False
    else:
        prompt = message
        include_history = True

    async for chunk in stream_chat_response(
        user_id=user_id,
        message=prompt,
        deps=deps,
        tool_mode="tour",
        include_history=include_history,
    ):
        yield chunk
