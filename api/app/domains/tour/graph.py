from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic_graph import BaseNode, End, Graph, GraphRunContext

from app.common.ui_events import open_map, push_ui_event, show_route
from app.domains.map.service import find_route_by_building_ids, get_building


logger = logging.getLogger(__name__)


TOUR_STEPS = [
    {"step": 1, "name": "대학본부", "building_id": 5},
    {"step": 2, "name": "중앙도서관", "building_id": 20},
    {"step": 3, "name": "학생회관", "building_id": 18},
    {"step": 4, "name": "미래융합기술연구센터", "building_id": 25},
    {"step": 5, "name": "지역문화복합관", "building_id": 23},
]


@dataclass
class TourState:
    session_id: str
    home_building_id: int
    home_building_name: str | None
    remaining_steps: list[dict[str, Any]]
    current_step: dict[str, Any] | None
    current_building_id: int
    status: Literal["ready", "waiting", "final_step", "ended"] = "ready"
    last_result: dict[str, Any] = field(default_factory=dict)


@dataclass
class TourStep(BaseNode[TourState, None, dict]):
    async def run(
        self,
        ctx: GraphRunContext[TourState],
    ) -> WaitForUser | TourEnd:
        state = ctx.state
        logger.info(
            "tour_graph_step_start session_id=%s status=%s current_building_id=%s remaining_count=%s",
            state.session_id,
            state.status,
            state.current_building_id,
            len(state.remaining_steps),
        )

        if not state.remaining_steps:
            logger.info(
                "tour_graph_step_no_remaining session_id=%s return_home=True",
                state.session_id,
            )
            return TourEnd(return_home=True)

        step = state.remaining_steps.pop(0)
        from_id = state.current_building_id
        to_id = step["building_id"]

        state.current_step = step
        state.current_building_id = to_id
        is_final_step = not state.remaining_steps
        state.status = "final_step" if is_final_step else "waiting"

        route = await find_route_by_building_ids(from_id=from_id, to_id=to_id)
        if route is None:
            logger.error(
                "tour_graph_route_missing session_id=%s step=%s from_id=%s to_id=%s",
                state.session_id,
                step["step"],
                from_id,
                to_id,
            )
            state.status = "waiting"
            state.current_building_id = from_id
            state.remaining_steps.insert(0, step)
            state.last_result = {
                "status": "route_failed",
                "step": step["step"],
                "name": step["name"],
                "building_id": to_id,
                "remaining_count": len(state.remaining_steps),
                "is_final_step": is_final_step,
                "message": f"{step['name']}까지 이동하는 경로를 찾지 못했습니다.",
            }
            await push_ui_event(
                session_id=state.session_id,
                event="tour.route_failed",
                data={
                    "step": step["step"],
                    "name": step["name"],
                    "from_id": from_id,
                    "to_id": to_id,
                },
            )
            return WaitForUser()

        await open_map(session_id=state.session_id, building_id=to_id)
        await show_route(session_id=state.session_id, from_id=from_id, to_id=to_id)
        await push_ui_event(
            session_id=state.session_id,
            event="map.background",
            data={"building_id": to_id},
        )

        building = await get_building(to_id)
        description = building.get("description") if building else None

        state.last_result = {
            "status": state.status,
            "step": step["step"],
            "name": step["name"],
            "building_id": to_id,
            "description": description,
            "remaining_count": len(state.remaining_steps),
            "is_final_step": is_final_step,
            "route_distance": route["distance"],
            "route_path_ids": route["path_ids"],
            "message": f"{step['name']}으로 이동하는 경로를 표시했습니다.",
        }

        logger.info(
            "tour_graph_step_ready session_id=%s step=%s name=%s from_id=%s to_id=%s status=%s remaining_count=%s route_distance=%s path_ids=%s",
            state.session_id,
            step["step"],
            step["name"],
            from_id,
            to_id,
            state.status,
            len(state.remaining_steps),
            route["distance"],
            route["path_ids"],
        )

        await push_ui_event(
            session_id=state.session_id,
            event="tour.step",
            data={
                "step": state.last_result["step"],
                "name": state.last_result["name"],
                "building_id": state.last_result["building_id"],
                "remaining_count": state.last_result["remaining_count"],
                "is_final_step": state.last_result["is_final_step"],
            },
        )

        if is_final_step:
            await push_ui_event(
                session_id=state.session_id,
                event="tour.final_step",
                data={
                    "step": state.last_result["step"],
                    "name": state.last_result["name"],
                    "building_id": state.last_result["building_id"],
                },
            )

        return WaitForUser()


@dataclass
class WaitForUser(BaseNode[TourState, None, dict]):
    async def run(self, ctx: GraphRunContext[TourState]) -> End[dict]:
        logger.info(
            "tour_graph_wait_for_user session_id=%s status=%s current_step=%s",
            ctx.state.session_id,
            ctx.state.status,
            ctx.state.current_step,
        )
        return End(ctx.state.last_result)


@dataclass
class TourEnd(BaseNode[TourState, None, dict]):
    return_home: bool = True

    async def run(self, ctx: GraphRunContext[TourState]) -> End[dict]:
        state = ctx.state
        logger.info(
            "tour_graph_end_start session_id=%s return_home=%s current_building_id=%s home_building_id=%s",
            state.session_id,
            self.return_home,
            state.current_building_id,
            state.home_building_id,
        )
        return_route_found = (
            not self.return_home or state.current_building_id == state.home_building_id
        )

        if self.return_home and state.current_building_id != state.home_building_id:
            route = await find_route_by_building_ids(
                from_id=state.current_building_id,
                to_id=state.home_building_id,
            )
            if route is None:
                logger.error(
                    "tour_graph_return_route_missing session_id=%s from_id=%s to_id=%s",
                    state.session_id,
                    state.current_building_id,
                    state.home_building_id,
                )
            else:
                logger.info(
                    "tour_graph_return_route_ready session_id=%s distance=%s path_ids=%s",
                    state.session_id,
                    route["distance"],
                    route["path_ids"],
                )
                return_route_found = True
                await show_route(
                    session_id=state.session_id,
                    from_id=state.current_building_id,
                    to_id=state.home_building_id,
                )
                await push_ui_event(
                    session_id=state.session_id,
                    event="map.background",
                    data={"building_id": state.home_building_id},
                )

        home_name = state.home_building_name or f"id={state.home_building_id}"
        state.status = "ended"
        message = (
            f"투어를 종료하고 {home_name}으로 돌아가는 경로를 표시했습니다."
            if return_route_found
            else f"투어를 종료했지만 {home_name}으로 돌아가는 경로를 찾지 못했습니다."
        )
        state.last_result = {
            "status": "ended",
            "home_building_id": state.home_building_id,
            "home_building_name": home_name,
            "return_route_found": return_route_found,
            "message": message,
        }

        await push_ui_event(
            session_id=state.session_id,
            event="tour.end",
            data={
                "home_building_id": state.home_building_id,
                "home_building_name": home_name,
                "return_home": self.return_home,
            },
        )

        logger.info(
            "tour_graph_end_done session_id=%s return_home=%s home_building_id=%s",
            state.session_id,
            self.return_home,
            state.home_building_id,
        )
        return End(state.last_result)


tour_graph = Graph(
    nodes=[TourStep, WaitForUser, TourEnd],
    name="campus_tour",
)


def tour_steps_from_home(home_building_id: int) -> list[dict[str, Any]]:
    return [
        step.copy()
        for step in TOUR_STEPS
        if step["building_id"] != home_building_id
    ]
