import logging

from pydantic_ai import RunContext

from app.ai.schemas import AgentDeps
from app.domains.tour.service import advance_tour, finish_tour, start_tour


logger = logging.getLogger(__name__)


def _kiosk_home(deps: AgentDeps) -> tuple[int | None, str | None]:
    profile = deps.kiosk_profile or {}
    return profile.get("building_id"), profile.get("building_name")


async def start_campus_tour(ctx: RunContext[AgentDeps]) -> str:
    """
    키오스크 캠퍼스 투어를 시작합니다.
    사용자가 투어 시작, 캠퍼스 안내, 학교 구경을 원하면 호출합니다.
    키오스크 계정에서만 사용할 수 있습니다.
    """
    if ctx.deps.role != "kiosk":
        logger.info("tour_tool_start_denied user_id=%s role=%s", ctx.deps.user_id, ctx.deps.role)
        return "캠퍼스 투어는 키오스크에서만 시작할 수 있습니다."

    building_id, building_name = _kiosk_home(ctx.deps)

    if building_id is None:
        logger.warning("tour_tool_start_missing_home user_id=%s", ctx.deps.user_id)
        return "키오스크 설치 건물 정보가 없어 투어를 시작할 수 없습니다."

    logger.info(
        "tour_tool_start user_id=%s home_building_id=%s home_building_name=%s",
        ctx.deps.user_id,
        building_id,
        building_name,
    )
    result = await start_tour(
        session_id=ctx.deps.user_id,
        home_building_id=building_id,
        home_building_name=building_name,
    )

    return _format_tour_result(result)


async def continue_campus_tour(ctx: RunContext[AgentDeps]) -> str:
    """
    진행 중인 캠퍼스 투어를 다음 장소로 이동합니다.
    사용자가 다음, 계속, 좋아, 가자처럼 진행 의사를 보이면 호출합니다.
    """
    if ctx.deps.role != "kiosk":
        logger.info("tour_tool_continue_denied user_id=%s role=%s", ctx.deps.user_id, ctx.deps.role)
        return "캠퍼스 투어는 키오스크에서만 진행할 수 있습니다."

    logger.info("tour_tool_continue user_id=%s", ctx.deps.user_id)
    result = await advance_tour(ctx.deps.user_id)
    return _format_tour_result(result)


async def stop_campus_tour(ctx: RunContext[AgentDeps]) -> str:
    """
    진행 중인 캠퍼스 투어를 종료합니다.
    사용자가 그만, 종료, 취소처럼 중단 의사를 보이면 호출합니다.
    """
    if ctx.deps.role != "kiosk":
        logger.info("tour_tool_stop_denied user_id=%s role=%s", ctx.deps.user_id, ctx.deps.role)
        return "캠퍼스 투어는 키오스크에서만 종료할 수 있습니다."

    logger.info("tour_tool_stop user_id=%s", ctx.deps.user_id)
    result = await finish_tour(ctx.deps.user_id, return_home=True)
    return _format_tour_result(result)


def _format_tour_result(result: dict) -> str:
    status = result.get("status")

    if status in {"waiting", "final_step"}:
        description = result.get("description")
        desc_text = f" 설명: {description}" if description else ""
        next_text = (
            " 모든 투어 장소 안내가 완료되었습니다. 출발지로 돌아갈지 물어보세요."
            if status == "final_step"
            else ""
        )
        return (
            f"{result['step']}단계 {result['name']}으로 이동하는 경로를 표시했습니다."
            f" 남은 장소는 {result['remaining_count']}곳입니다.{desc_text}{next_text}"
        )

    return result.get("message", "투어 상태가 변경되었습니다.")
