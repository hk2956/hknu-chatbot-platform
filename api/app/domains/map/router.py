from fastapi import APIRouter, Depends, HTTPException, Query
from app.domains.map.service import find_route_by_building_ids
from app.core.security import get_current_user

from app.domains.map.service import (
    sync_map_data_from_json,
    get_full_map_data,
    list_buildings,
    get_building,
    search_map_buildings,
)


router = APIRouter(
    prefix="/api/map",
    tags=["map"],
)


@router.post("/sync")
async def sync_map(user: dict=Depends(get_current_user)):
    if user.get("role") != "admin":
        raise HTTPException(
            status_code=403,
            detail="관리자만 지도 데이터를 동기화할 수 있습니다.",
        )

    return await sync_map_data_from_json()


@router.get("/data")
async def map_data():
    return await get_full_map_data()


@router.get("/buildings")
async def buildings():
    return await list_buildings()


@router.get("/buildings/search")
async def building_search(
    q: str = Query(..., min_length=1),
    limit: int = Query(10, ge=1, le=50),
):
    return await search_map_buildings(q, limit)


@router.get("/buildings/{building_id}")
async def building_detail(
    building_id: int,
):
    building = await get_building(building_id)

    if building is None:
        raise HTTPException(
            status_code=404,
            detail="건물을 찾지 못했습니다.",
        )

    return building

@router.get("/route")
async def route(
    from_id: int,
    to_id: int,
):
    result = await find_route_by_building_ids(
        from_id=from_id,
        to_id=to_id,
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="경로를 찾지 못했습니다.",
        )

    return result