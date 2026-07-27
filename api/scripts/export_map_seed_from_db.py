import asyncio
import json
from pathlib import Path

from app.db.pool import get_pool


BASE_DIR = Path(__file__).resolve().parents[1]
MAP_DIR = BASE_DIR / "app" / "data" / "map"


async def export_buildings(conn):
    building_rows = await conn.fetch("""
        SELECT id, name, x, y, latitude, longitude, description
        FROM map_buildings
        WHERE is_active = TRUE
        ORDER BY id
    """)

    alias_rows = await conn.fetch("""
        SELECT building_id, alias
        FROM map_building_aliases
        ORDER BY building_id, alias
    """)

    aliases_by_building = {}
    for row in alias_rows:
        aliases_by_building.setdefault(row["building_id"], []).append(row["alias"])

    buildings = []
    for row in building_rows:
        item = dict(row)
        item["image_url"] = None
        item["aliases"] = aliases_by_building.get(row["id"], [])
        buildings.append(item)

    return buildings


async def export_waypoints(conn):
    rows = await conn.fetch("""
        SELECT id, name, x, y
        FROM map_waypoints
        WHERE is_active = TRUE
        ORDER BY id
    """)

    return [dict(row) for row in rows]


async def export_edges(conn):
    rows = await conn.fetch("""
        SELECT from_id, to_id
        FROM map_edges
        WHERE is_active = TRUE
        ORDER BY id
    """)

    return [dict(row) for row in rows]


def write_json(filename: str, data):
    path = MAP_DIR / filename

    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"exported {filename}: {len(data)} rows")


async def main():
    pool = await get_pool()

    async with pool.acquire() as conn:
        buildings = await export_buildings(conn)
        waypoints = await export_waypoints(conn)
        edges = await export_edges(conn)

    write_json("buildings.json", buildings)
    write_json("waypoints.json", waypoints)
    write_json("edges.json", edges)


if __name__ == "__main__":
    asyncio.run(main())