import heapq
import logging
import math

from app.domains.map.loader import (
    load_buildings,
    load_waypoints,
    load_edges,
)
from app.db.repositories.map_repository import (
    get_buildings,
    get_building_by_id,
    get_graph_data,
    get_map_data,
    replace_map_data,
    search_buildings,
)


logger = logging.getLogger(__name__)


async def sync_map_data_from_json() -> dict:
    buildings = load_buildings()
    waypoints = load_waypoints()
    edges = load_edges()

    result = await replace_map_data(
        buildings=buildings,
        waypoints=waypoints,
        edges=edges,
    )

    return {
        "message": "지도 데이터 저장 완료",
        **result,
    }


async def ensure_map_data_from_json() -> dict:
    """Restore the canonical map seed when a database volume is empty or incomplete."""
    buildings = load_buildings()
    waypoints = load_waypoints()
    edges = load_edges()
    current = await get_map_data()

    expected = (len(buildings), len(waypoints), len(edges))
    actual = (
        len(current["buildings"]),
        len(current["waypoints"]),
        len(current["edges"]),
    )

    if actual == expected:
        return {"restored": False, "buildings": actual[0], "waypoints": actual[1], "edges": actual[2]}

    result = await replace_map_data(
        buildings=buildings,
        waypoints=waypoints,
        edges=edges,
    )
    logger.warning("map_seed_restored expected=%s actual=%s", expected, actual)
    return {"restored": True, **result}


async def get_full_map_data() -> dict:
    return await get_map_data()


async def list_buildings() -> list[dict]:
    return await get_buildings()


async def get_building(building_id: int) -> dict | None:
    return await get_building_by_id(building_id)


async def search_map_buildings(query: str, limit: int = 10) -> list[dict]:
    return await search_buildings(query, limit)


def _distance(a: dict, b: dict) -> float:
    dx = a["x"] - b["x"]
    dy = a["y"] - b["y"]
    return math.sqrt(dx * dx + dy * dy)


def _build_graph(graph_data: dict) -> tuple[dict[int, dict], dict[int, list[tuple[int, float]]]]:
    nodes: dict[int, dict] = {}
    graph: dict[int, list[tuple[int, float]]] = {}
    skipped_edges = 0

    for building in graph_data["buildings"]:
        nodes[building["id"]] = {
            "id": building["id"],
            "type": "building",
            "name": building["name"],
            "x": building["x"],
            "y": building["y"],
        }

    for waypoint in graph_data["waypoints"]:
        nodes[waypoint["id"]] = {
            "id": waypoint["id"],
            "type": "waypoint",
            "name": waypoint["name"],
            "x": waypoint["x"],
            "y": waypoint["y"],
        }

    for node_id in nodes:
        graph[node_id] = []

    for edge in graph_data["edges"]:
        from_id = edge["from_id"]
        to_id = edge["to_id"]

        if from_id not in nodes or to_id not in nodes:
            skipped_edges += 1
            logger.warning(
                "map_graph_skip_edge missing_node from_id=%s to_id=%s",
                from_id,
                to_id,
            )
            continue

        weight = _distance(nodes[from_id], nodes[to_id])

        # 현재 edges는 방향성 구분이 없으니 양방향으로 처리
        graph[from_id].append((to_id, weight))
        graph[to_id].append((from_id, weight))

    logger.info(
        "map_graph_built buildings=%s waypoints=%s edges=%s nodes=%s skipped_edges=%s adjacency_entries=%s",
        len(graph_data["buildings"]),
        len(graph_data["waypoints"]),
        len(graph_data["edges"]),
        len(nodes),
        skipped_edges,
        sum(len(edges) for edges in graph.values()),
    )

    return nodes, graph


def _dijkstra(
    graph: dict[int, list[tuple[int, float]]],
    start_id: int,
    end_id: int,
) -> tuple[list[int], float] | None:
    distances: dict[int, float] = {start_id: 0.0}
    previous: dict[int, int | None] = {start_id: None}
    queue: list[tuple[float, int]] = [(0.0, start_id)]
    visited_count = 0
    relax_count = 0

    logger.info(
        "map_dijkstra_start start_id=%s end_id=%s graph_nodes=%s",
        start_id,
        end_id,
        len(graph),
    )

    while queue:
        current_distance, current_id = heapq.heappop(queue)

        if current_id == end_id:
            break

        if current_distance > distances.get(current_id, float("inf")):
            continue

        visited_count += 1

        for next_id, weight in graph.get(current_id, []):
            new_distance = current_distance + weight

            if new_distance < distances.get(next_id, float("inf")):
                distances[next_id] = new_distance
                previous[next_id] = current_id
                heapq.heappush(queue, (new_distance, next_id))
                relax_count += 1

    if end_id not in distances:
        logger.warning(
            "map_dijkstra_no_path start_id=%s end_id=%s visited_count=%s relax_count=%s",
            start_id,
            end_id,
            visited_count,
            relax_count,
        )
        return None

    path = []
    current: int | None = end_id

    while current is not None:
        path.append(current)
        current = previous.get(current)

    path.reverse()

    logger.info(
        "map_dijkstra_done start_id=%s end_id=%s distance=%s path_len=%s visited_count=%s relax_count=%s path_ids=%s",
        start_id,
        end_id,
        round(distances[end_id], 2),
        len(path),
        visited_count,
        relax_count,
        path,
    )

    return path, distances[end_id]

async def find_route_by_building_ids(
    from_id: int,
    to_id: int,
) -> dict | None:
    logger.info("map_route_requested from_id=%s to_id=%s", from_id, to_id)
    graph_data = await get_graph_data()
    nodes, graph = _build_graph(graph_data)

    if from_id not in nodes:
        logger.warning(
            "map_route_failed reason=from_missing from_id=%s to_id=%s",
            from_id,
            to_id,
        )
        return None

    if to_id not in nodes:
        logger.warning(
            "map_route_failed reason=to_missing from_id=%s to_id=%s",
            from_id,
            to_id,
        )
        return None

    if nodes[from_id]["type"] != "building":
        logger.warning(
            "map_route_failed reason=from_not_building from_id=%s to_id=%s",
            from_id,
            to_id,
        )
        return None

    if nodes[to_id]["type"] != "building":
        logger.warning(
            "map_route_failed reason=to_not_building from_id=%s to_id=%s",
            from_id,
            to_id,
        )
        return None

    result = _dijkstra(
        graph=graph,
        start_id=from_id,
        end_id=to_id,
    )

    if result is None:
        logger.warning(
            "map_route_failed reason=no_path from_id=%s to_id=%s",
            from_id,
            to_id,
        )
        return None

    path_ids, distance = result
    logger.info(
        "map_route_found from_id=%s to_id=%s distance=%s path_len=%s path_ids=%s",
        from_id,
        to_id,
        round(distance, 2),
        len(path_ids),
        path_ids,
    )

    # path = [
    # {
    #     "id": node_id,
    #     "type": nodes[node_id]["type"],
    #     "name": nodes[node_id]["name"],
    #     "x": nodes[node_id]["x"],
    #     "y": nodes[node_id]["y"],
    # }
    #     for node_id in path_ids
    # ]

    # return {
    #     "from_id": from_id,
    #     "from_building_name": nodes[from_id]["name"],
    #     "to_id": to_id,
    #     "to_building_name": nodes[to_id]["name"],
    #     "path_ids": path_ids,
    #     "path": path,
    #     "distance": round(distance, 2),
    # }

    return {
        "from_id": from_id,
        "from_name": nodes[from_id]["name"],
        "to_id": to_id,
        "to_name": nodes[to_id]["name"],
        "path_ids": path_ids,
        "steps": [
            {
                "id": node_id,
                "type": nodes[node_id]["type"],
                "name": nodes[node_id]["name"],
                "x": nodes[node_id]["x"],
                "y": nodes[node_id]["y"],
            }
            for node_id in path_ids
        ],
        "distance": round(distance, 2),
    }
