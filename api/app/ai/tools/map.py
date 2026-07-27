import logging
import re

from pydantic_ai import RunContext

from app.ai.schemas import AgentDeps
from app.common.ui_events import open_map, show_route
from app.domains.map.service import (
    find_route_by_building_ids,
    get_building,
    search_map_buildings,
)

ID_PATTERN = re.compile(r"^id=(\d+)$")
logger = logging.getLogger(__name__)


def _session_id(ctx: RunContext[AgentDeps]) -> str:
    return ctx.deps.user_id


async def _resolve_building(query: str) -> tuple[dict | None, str | None]:
    query = query.strip()
    id_match = ID_PATTERN.match(query)

    if id_match:
        building_id = int(id_match.group(1))
        building = await get_building(building_id)
        if building is None:
            return None, f"id={building_id}에 해당하는 건물이 없습니다."
        return building, None

    results = await search_map_buildings(query, limit=5)

    if not results:
        return None, f"'{query}'에 해당하는 건물을 찾을 수 없습니다."

    if len(results) > 1:
        names = ", ".join(f"id={item['id']} {item['name']}" for item in results)
        return None, f"건물 이름이 모호합니다. 후보: {names}"

    return results[0], None


async def open_campus_map(ctx: RunContext[AgentDeps]) -> str:
    """
    캠퍼스 지도를 화면에 표시합니다.

    사용자가 지도, 캠퍼스, 건물 위치, 경로 선택 화면을 요청하면 호출합니다.
    특정 건물을 바로 강조해야 하면 highlight_building을 사용합니다.
    """
    logger.info("map_tool_open user_id=%s", _session_id(ctx))
    await open_map(session_id=_session_id(ctx))
    return "사용자에게 지도를 표시했습니다."


async def search_campus_building(ctx: RunContext[AgentDeps], query: str) -> str:
    """
    캠퍼스 건물을 이름이나 별칭으로 검색합니다.

    건물 위치, 시설, 학과 건물, 경로 안내 목적지를 찾을 때 먼저 호출합니다.
    display_route를 호출하기 전에는 가능하면 이 툴로 id를 확인합니다.
    """
    results = await search_map_buildings(query, limit=10)
    logger.info(
        "map_tool_search_building user_id=%s query=%s result_count=%s",
        _session_id(ctx),
        query,
        len(results),
    )

    if not results:
        return f"'{query}'에 해당하는 건물을 찾을 수 없습니다."

    lines = []
    for building in results:
        aliases = building.get("aliases", [])
        alias_text = f" (별칭: {', '.join(aliases)})" if aliases else ""
        description = building.get("description")
        description_text = f" - {description}" if description else ""
        lines.append(
            f"- id={building['id']} | {building['name']}{alias_text}{description_text}"
        )

    prefix = "후보 건물 목록:" if len(results) > 1 else "검색 결과:"
    return prefix + "\n" + "\n".join(lines)


async def highlight_building(ctx: RunContext[AgentDeps], building_id: int) -> str:
    """
    지도에서 특정 건물을 강조 표시합니다.

    building_id는 search_campus_building 결과의 id를 사용합니다.
    이 툴은 지도를 열면서 건물까지 함께 강조합니다.
    """
    building = await get_building(building_id)
    logger.info(
        "map_tool_highlight_building user_id=%s building_id=%s found=%s",
        _session_id(ctx),
        building_id,
        building is not None,
    )

    if building is None:
        return f"id={building_id}에 해당하는 건물이 없습니다."

    await open_map(session_id=_session_id(ctx), building_id=building_id)
    return f"{building['name']} 건물을 지도에 표시했습니다."


async def display_route(
    ctx: RunContext[AgentDeps],
    from_building: str,
    to_building: str,
) -> str:
    """
    두 건물 사이 경로를 지도에 표시합니다.

    from_building, to_building은 "id=숫자" 형식을 권장합니다.
    이름을 받으면 건물 검색으로 하나의 건물만 확정되는 경우에만 경로를 표시합니다.
    """
    if not from_building or not to_building:
        logger.info(
            "map_tool_display_route_missing_args user_id=%s from_building=%s to_building=%s",
            _session_id(ctx),
            from_building,
            to_building,
        )
        return "from_building과 to_building 값이 필요합니다."

    from_item, from_error = await _resolve_building(from_building)
    if from_error:
        logger.info(
            "map_tool_display_route_from_error user_id=%s from_building=%s error=%s",
            _session_id(ctx),
            from_building,
            from_error,
        )
        return from_error

    to_item, to_error = await _resolve_building(to_building)
    if to_error:
        logger.info(
            "map_tool_display_route_to_error user_id=%s to_building=%s error=%s",
            _session_id(ctx),
            to_building,
            to_error,
        )
        return to_error

    assert from_item is not None
    assert to_item is not None

    if from_item["id"] == to_item["id"]:
        logger.info(
            "map_tool_display_route_same_building user_id=%s building_id=%s",
            _session_id(ctx),
            from_item["id"],
        )
        return "출발지와 목적지가 같습니다."

    route = await find_route_by_building_ids(
        from_id=from_item["id"],
        to_id=to_item["id"],
    )

    if route is None:
        logger.warning(
            "map_tool_display_route_not_found user_id=%s from_id=%s to_id=%s",
            _session_id(ctx),
            from_item["id"],
            to_item["id"],
        )
        return "경로를 찾을 수 없습니다."

    logger.info(
        "map_tool_display_route_found user_id=%s from_id=%s to_id=%s distance=%s path_ids=%s",
        _session_id(ctx),
        from_item["id"],
        to_item["id"],
        route["distance"],
        route["path_ids"],
    )
    await show_route(
        session_id=_session_id(ctx),
        from_id=from_item["id"],
        to_id=to_item["id"],
    )

    via = [
        step["name"]
        for step in route["steps"][1:-1]
        if step.get("type") == "building" and step.get("name")
    ]
    via_text = f", 경유 건물: {' -> '.join(via)}" if via else ""

    return (
        f"from_name={route['from_name']}, to_name={route['to_name']}, "
        f"distance={route['distance']}{via_text}"
    )
