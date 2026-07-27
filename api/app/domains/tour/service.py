import logging

from app.common.ui_events import open_map
from app.domains.tour.graph import (
    TourEnd,
    TourState,
    TourStep,
    tour_graph,
    tour_steps_from_home,
)


logger = logging.getLogger(__name__)

_tour_states: dict[str, TourState] = {}


def is_tour_active(session_id: str) -> bool:
    return session_id in _tour_states


def get_tour_state(session_id: str) -> TourState | None:
    return _tour_states.get(session_id)


def clear_tour(session_id: str) -> None:
    removed = _tour_states.pop(session_id, None)
    logger.info(
        "tour_state_cleared session_id=%s existed=%s",
        session_id,
        removed is not None,
    )


def _tour_steps_from_home(home_building_id: int) -> list[dict]:
    return tour_steps_from_home(home_building_id)


async def start_tour(
    session_id: str,
    home_building_id: int,
    home_building_name: str | None = None,
) -> dict:
    existing_state = _tour_states.get(session_id)
    if existing_state is not None:
        logger.info(
            "tour_start_requested_while_active session_id=%s status=%s current_building_id=%s remaining_count=%s",
            session_id,
            existing_state.status,
            existing_state.current_building_id,
            len(existing_state.remaining_steps),
        )
        if existing_state.last_result:
            return {
                **existing_state.last_result,
                "message": "이미 진행 중인 투어가 있습니다. 이어서 진행할 수 있습니다.",
            }

    state = TourState(
        session_id=session_id,
        home_building_id=home_building_id,
        home_building_name=home_building_name,
        remaining_steps=_tour_steps_from_home(home_building_id),
        current_step=None,
        current_building_id=home_building_id,
    )
    _tour_states[session_id] = state

    logger.info(
        "tour_state_started session_id=%s home_building_id=%s home_building_name=%s total_steps=%s",
        session_id,
        home_building_id,
        home_building_name,
        len(state.remaining_steps),
    )

    await open_map(session_id=session_id, building_id=home_building_id)
    return await _run_tour_step(state)


async def advance_tour(session_id: str) -> dict:
    state = _tour_states.get(session_id)

    if state is None:
        logger.info("tour_advance_without_state session_id=%s", session_id)
        return {
            "status": "not_started",
            "message": "진행 중인 투어가 없습니다.",
        }

    logger.info(
        "tour_advance_requested session_id=%s status=%s current_building_id=%s remaining_count=%s",
        session_id,
        state.status,
        state.current_building_id,
        len(state.remaining_steps),
    )
    result = await _run_tour_step(state)

    if result.get("status") == "ended":
        clear_tour(session_id)

    return result


async def finish_tour(session_id: str, return_home: bool = True) -> dict:
    state = _tour_states.get(session_id)

    if state is None:
        logger.info(
            "tour_finish_without_state session_id=%s return_home=%s",
            session_id,
            return_home,
        )
        return {
            "status": "not_started",
            "message": "진행 중인 투어가 없습니다.",
        }

    logger.info(
        "tour_finish_requested session_id=%s return_home=%s status=%s current_building_id=%s",
        session_id,
        return_home,
        state.status,
        state.current_building_id,
    )
    result = await _run_tour_end(state, return_home=return_home)
    clear_tour(session_id)
    return result


def get_tour_prompt_context(session_id: str) -> str:
    state = _tour_states.get(session_id)

    if state is None:
        return ""

    lines = ["## 현재 투어 진행 상태"]

    if state.current_step:
        lines.append(
            f"- 현재 단계: {state.current_step['step']}단계 {state.current_step['name']}"
        )
        lines.append(f"- 현재 위치 building_id: {state.current_building_id}")
        lines.append(f"- 투어 상태: {state.status}")
    else:
        lines.append("- 현재 단계: 시작 전")

    if state.remaining_steps:
        remaining = ", ".join(
            f"{step['step']}단계 {step['name']}"
            for step in state.remaining_steps
        )
        lines.append(f"- 남은 단계: {remaining}")
    else:
        lines.append("- 남은 단계: 없음")

    if state.remaining_steps:
        lines.append("- 단계 안내 후에는 다음 장소로 이동할지 물어본다.")
    else:
        lines.append("- 현재 장소가 마지막 단계이므로 투어를 마치고 돌아갈지 물어본다.")
    return "\n".join(lines)


async def _run_tour_step(state: TourState) -> dict:
    logger.info(
        "tour_graph_run_step session_id=%s status=%s remaining_count=%s",
        state.session_id,
        state.status,
        len(state.remaining_steps),
    )
    result = await tour_graph.run(TourStep(), state=state)
    logger.info(
        "tour_graph_run_step_done session_id=%s output_status=%s output=%s",
        state.session_id,
        result.output.get("status"),
        result.output,
    )
    return result.output


async def _run_tour_end(state: TourState, return_home: bool) -> dict:
    logger.info(
        "tour_graph_run_end session_id=%s return_home=%s status=%s",
        state.session_id,
        return_home,
        state.status,
    )
    result = await tour_graph.run(TourEnd(return_home=return_home), state=state)
    logger.info(
        "tour_graph_run_end_done session_id=%s output_status=%s output=%s",
        state.session_id,
        result.output.get("status"),
        result.output,
    )
    return result.output
