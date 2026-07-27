from datetime import date

from app.domains.academic_calendar.crawler import crawl_all_calendars
from app.db.repositories.academic_calendar_repository import (
    replace_academic_events,
    search_academic_events,
    get_academic_events_between,
    get_academic_events_by_year,
    get_academic_events_all
)

async def sync_current_academic_calendar() -> dict:
    events = await crawl_all_calendars()

    if not events:
        raise RuntimeError("수집된 학사일정이 없습니다.")

    count = await replace_academic_events(events)

    return {
        "count": count,
        "message": f"학사일정 {count}건 저장 완료",
    }


async def search_events(
    query: str,
    calendar_type: str | None = None,
    limit: int = 20,
) -> list[dict]:
    query = query.strip()
    if not query:
        return []

    return await search_academic_events(
        query=query,
        calendar_type=calendar_type,
        limit=limit,
    )


async def get_events_between(
    from_date: date,
    to_date: date,
    calendar_type: str | None = None,
) -> list[dict]:
    return await get_academic_events_between(
        from_date=from_date,
        to_date=to_date,
        calendar_type=calendar_type,
    )


async def get_events_by_year(
        year: int,
        calendar_type: str | None = None,
) -> list[dict]:
    return await get_academic_events_by_year(year, calendar_type)

async def get_events_all(
        calendar_type: str | None = None
) -> list[dict]:
    return await get_academic_events_all(calendar_type=calendar_type)


def format_events(events: list[dict]) -> str:
    if not events:
        return "관련 학사일정을 찾지 못했습니다."

    lines = []

    for event in events:
        calendar_name = (
            "학부"
            if event["calendar_type"] == "undergraduate"
            else "대학원"
        )

        lines.append(
            f"- [{calendar_name}] "
            f"{event['from_date']} ~ {event['to_date']}: "
            f"{event['comment']}"
        )

    return "\n".join(lines)
