from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.security import get_current_user

from app.domains.academic_calendar.service import (
    sync_current_academic_calendar,
    search_events,
    get_events_between,
    get_events_by_year,
    get_events_all
)

router = APIRouter(
    prefix="/api/academic-calendar",
    tags=["academic-calendar"]
)

def _validate_calendar_type(calendar_type: str | None) -> str | None:
    if(calendar_type is None):
        return None

    if(calendar_type not in ("undergraduate", "graduate")):
        raise HTTPException(
            status_code=400,
            detail="calendar_type은 undergraduate 또는 graduate만 허용됨"
        )

    return calendar_type


@router.post("/sync")
async def sync_academic_calendar_route(user:dict = Depends(get_current_user)):
    if(user.get("role") != "admin"):
        raise HTTPException(
            status_code=403,
            detail="admin만 학사일정을 동기화할 수 있습니다."
        )

    return await sync_current_academic_calendar()


@router.get("/events")
async def get_academic_calendar_events(
    from_date: date = Query(...),
    to_date: date = Query(...),
    calendar_type: str | None = Query(None),
    user = Depends(get_current_user)
):
    calendar_type = _validate_calendar_type(calendar_type)

    if(from_date > to_date):
        raise HTTPException(
            status_code = 400,
            detail = "from_date는 to_date보다 늦을 수 없음"
        )

    return await get_events_between(
        from_date=from_date,
        to_date=to_date,
        calendar_type=calendar_type
    )

@router.get("/events/all")
async def get_academic_calendar_events_all(
    calendar_type: str | None = Query(None),
    user=Depends(get_current_user)
):
    calendar_type = _validate_calendar_type(calendar_type)

    return await get_events_all(calendar_type=calendar_type)


@router.get("/events/{year}")
async def get_academic_calendar_events_by_year(
    year: int,
    calendar_type: str | None = Query(None),
    user=Depends(get_current_user),
):
    calendar_type = _validate_calendar_type(calendar_type)

    if year < 2000 or year > 2100:
        raise HTTPException(
            status_code=400,
            detail="year 값이 올바르지 않습니다.",
        )

    return await get_events_by_year(
        year=year,
        calendar_type=calendar_type,
    )


@router.get("/search")
async def search_academic_calendar(
    q: str = Query(..., min_length=1),
    calendar_type: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    user=Depends(get_current_user),
):
    calendar_type = _validate_calendar_type(calendar_type)

    return await search_events(
        query=q,
        calendar_type=calendar_type,
        limit=limit,
    )
