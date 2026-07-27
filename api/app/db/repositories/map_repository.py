from typing import Any

from app.db.pool import get_pool


async def replace_map_data(
    buildings: list[dict[str, Any]],
    waypoints: list[dict[str, Any]],
    edges: list[dict[str, Any]],
) -> dict:
    if not buildings:
        raise ValueError("저장할 건물 데이터가 없습니다.")

    pool = await get_pool()

    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("DELETE FROM map_edges")
            await conn.execute("DELETE FROM map_building_aliases")
            await conn.execute("DELETE FROM map_waypoints")
            await conn.execute("DELETE FROM map_buildings")

            await conn.executemany(
                """
                INSERT INTO map_buildings (
                    id,
                    name,
                    x,
                    y,
                    latitude,
                    longitude,
                    description,
                    is_active
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, TRUE)
                """,
                [
                    (
                        building["id"],
                        building["name"],
                        building["x"],
                        building["y"],
                        building.get("latitude"),
                        building.get("longitude"),
                        building.get("description"),
                    )
                    for building in buildings
                ],
            )

            alias_rows: list[tuple[int, str]] = []

            for building in buildings:
                for alias in building.get("aliases", []):
                    alias_rows.append((building["id"], alias))

            if alias_rows:
                await conn.executemany(
                    """
                    INSERT INTO map_building_aliases (
                        building_id,
                        alias
                    )
                    VALUES ($1, $2)
                    """,
                    alias_rows,
                )

            if waypoints:
                await conn.executemany(
                    """
                    INSERT INTO map_waypoints (
                        id,
                        name,
                        x,
                        y,
                        is_active
                    )
                    VALUES ($1, $2, $3, $4, TRUE)
                    """,
                    [
                        (
                            waypoint["id"],
                            waypoint["name"],
                            waypoint["x"],
                            waypoint["y"],
                        )
                        for waypoint in waypoints
                    ],
                )

            if edges:
                await conn.executemany(
                    """
                    INSERT INTO map_edges (
                        from_id,
                        to_id,
                        is_active
                    )
                    VALUES ($1, $2, TRUE)
                    """,
                    [
                        (
                            edge["from_id"],
                            edge["to_id"],
                        )
                        for edge in edges
                    ],
                )

    return {
        "buildings": len(buildings),
        "waypoints": len(waypoints),
        "edges": len(edges),
    }


async def get_map_data() -> dict:
    pool = await get_pool()

    async with pool.acquire() as conn:
        building_rows = await conn.fetch(
            """
            SELECT
                id,
                name,
                x,
                y,
                latitude,
                longitude,
                description
            FROM map_buildings
            WHERE is_active = TRUE
            ORDER BY id
            """
        )

        alias_rows = await conn.fetch(
            """
            SELECT building_id, alias
            FROM map_building_aliases
            ORDER BY building_id, alias
            """
        )

        waypoint_rows = await conn.fetch(
            """
            SELECT
                id,
                name,
                x,
                y
            FROM map_waypoints
            WHERE is_active = TRUE
            ORDER BY id
            """
        )

        edge_rows = await conn.fetch(
            """
            SELECT
                from_id,
                to_id
            FROM map_edges
            WHERE is_active = TRUE
            ORDER BY id
            """
        )

    aliases_by_building: dict[int, list[str]] = {}

    for row in alias_rows:
        aliases_by_building.setdefault(row["building_id"], []).append(row["alias"])

    buildings = []

    for row in building_rows:
        building = dict(row)
        building["aliases"] = aliases_by_building.get(row["id"], [])
        buildings.append(building)

    return {
        "buildings": buildings,
        "waypoints": [dict(row) for row in waypoint_rows],
        "edges": [dict(row) for row in edge_rows],
    }


async def get_buildings() -> list[dict]:
    data = await get_map_data()
    return data["buildings"]


async def get_building_by_id(building_id: int) -> dict | None:
    pool = await get_pool()

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT
                id,
                name,
                x,
                y,
                latitude,
                longitude,
                description
            FROM map_buildings
            WHERE id = $1
              AND is_active = TRUE
            """,
            building_id,
        )

        if row is None:
            return None

        alias_rows = await conn.fetch(
            """
            SELECT alias
            FROM map_building_aliases
            WHERE building_id = $1
            ORDER BY alias
            """,
            building_id,
        )

    building = dict(row)
    building["aliases"] = [r["alias"] for r in alias_rows]
    return building


async def search_buildings(query: str, limit: int = 10) -> list[dict]:
    query = query.strip()

    if not query:
        return []

    pool = await get_pool()

    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT DISTINCT
                b.id,
                b.name,
                b.x,
                b.y,
                b.latitude,
                b.longitude,
                b.description
            FROM map_buildings b
            LEFT JOIN map_building_aliases a
                ON b.id = a.building_id
            WHERE b.is_active = TRUE
              AND (
                b.name ILIKE '%' || $1 || '%'
                OR a.alias ILIKE '%' || $1 || '%'
              )
            ORDER BY b.id
            LIMIT $2
            """,
            query,
            limit,
        )

        building_ids = [row["id"] for row in rows]

        alias_rows = []
        if building_ids:
            alias_rows = await conn.fetch(
                """
                SELECT building_id, alias
                FROM map_building_aliases
                WHERE building_id = ANY($1::int[])
                ORDER BY building_id, alias
                """,
                building_ids,
            )

    aliases_by_building: dict[int, list[str]] = {}

    for row in alias_rows:
        aliases_by_building.setdefault(row["building_id"], []).append(row["alias"])

    results = []

    for row in rows:
        building = dict(row)
        building["aliases"] = aliases_by_building.get(row["id"], [])
        results.append(building)

    return results



async def get_graph_data() -> dict:
    pool = await get_pool()

    async with pool.acquire() as conn:
        building_rows = await conn.fetch(
            """
            SELECT
                id,
                name,
                x,
                y,
                latitude,
                longitude,
                description
            FROM map_buildings
            WHERE is_active = TRUE
            """
        )

        waypoint_rows = await conn.fetch(
            """
            SELECT
                id,
                name,
                x,
                y
            FROM map_waypoints
            WHERE is_active = TRUE
            """
        )

        edge_rows = await conn.fetch(
            """
            SELECT
                from_id,
                to_id
            FROM map_edges
            WHERE is_active = TRUE
            """
        )

    return {
        "buildings": [dict(row) for row in building_rows],
        "waypoints": [dict(row) for row in waypoint_rows],
        "edges": [dict(row) for row in edge_rows],
    }