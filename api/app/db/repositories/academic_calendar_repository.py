import re
from datetime import date

from app.db.pool import get_pool
from app.domains.academic_calendar.crawler import AcademicEvent


async def replace_academic_events(events: list[AcademicEvent]) -> int:
    if not events:
        raise ValueError("저장할 학사일정이 없습니다.")

    pool = await get_pool()

    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("DELETE FROM academic_events")

            await conn.executemany(
                """
                INSERT INTO academic_events (
                    calendar_type,
                    from_date,
                    to_date,
                    comment
                )
                VALUES ($1, $2, $3, $4)
                """,
                [
                    (
                        event.calendar_type,
                        event.from_date,
                        event.to_date,
                        event.comment,
                    )
                    for event in events
                ],
            )

    return len(events)

async def search_academic_events(
    query: str,
    calendar_type: str | None = None,
    limit: int = 20,
) -> list[dict]:
    pool = await get_pool()
    exact_query = _compact_search_text(query)
    fallback_terms = _build_fallback_search_terms(query)

    async with pool.acquire() as conn:
        if calendar_type:
            rows = await conn.fetch(
                """
                SELECT calendar_type, from_date, to_date, comment
                FROM academic_events
                WHERE calendar_type = $1
                  AND REPLACE(comment, ' ', '') ILIKE '%' || $2 || '%'
                ORDER BY from_date ASC
                LIMIT $3
                """,
                calendar_type,
                exact_query,
                limit,
            )
        else:
            rows = await conn.fetch(
                """
                SELECT calendar_type, from_date, to_date, comment
                FROM academic_events
                WHERE REPLACE(comment, ' ', '') ILIKE '%' || $1 || '%'
                ORDER BY from_date ASC
                LIMIT $2
                """,
                exact_query,
                limit,
            )

        if rows or not fallback_terms:
            return [dict(row) for row in rows]

        if calendar_type:
            rows = await conn.fetch(
                """
                SELECT calendar_type, from_date, to_date, comment
                FROM academic_events
                WHERE calendar_type = $1
                  AND comment ILIKE ANY($2::text[])
                ORDER BY (
                    SELECT max(length(value))
                    FROM unnest($3::text[]) AS term(value)
                    WHERE comment ILIKE '%' || value || '%'
                ) DESC NULLS LAST, from_date ASC
                LIMIT $4
                """,
                calendar_type,
                [f"%{term}%" for term in fallback_terms],
                fallback_terms,
                limit,
            )
        else:
            rows = await conn.fetch(
                """
                SELECT calendar_type, from_date, to_date, comment
                FROM academic_events
                WHERE comment ILIKE ANY($1::text[])
                ORDER BY (
                    SELECT max(length(value))
                    FROM unnest($2::text[]) AS term(value)
                    WHERE comment ILIKE '%' || value || '%'
                ) DESC NULLS LAST, from_date ASC
                LIMIT $3
                """,
                [f"%{term}%" for term in fallback_terms],
                fallback_terms,
                limit,
            )

    return [dict(row) for row in rows]


def _compact_search_text(value: str) -> str:
    return re.sub(r"\s+", "", value.strip())


def _build_fallback_search_terms(query: str) -> list[str]:
    compact = _compact_search_text(query)
    if len(compact) < 4:
        return []

    terms: list[str] = []
    seen: set[str] = set()

    def add(term: str) -> None:
        if len(term) < 2 or term in seen:
            return
        seen.add(term)
        terms.append(term)

    for token in re.findall(r"[0-9A-Za-z가-힣]+", compact):
        for size in range(min(4, len(token) - 1), 1, -1):
            for start in range(0, len(token) - size + 1):
                add(token[start:start + size])

    return terms

async def get_academic_events_by_year(
        year: int,
        calendar_type: str | None = None
) -> list[dict]:
    from_date = date(year, 1, 1)
    to_date = date(year, 12, 31)

    return await get_academic_events_between(
        from_date=from_date,
        to_date=to_date,
        calendar_type=calendar_type
    )

async def get_academic_events_between(
    from_date: date,
    to_date: date,
    calendar_type: str | None = None,
) -> list[dict]:
    pool = await get_pool()

    async with pool.acquire() as conn:
        if calendar_type:
            rows = await conn.fetch(
                """
                SELECT calendar_type, from_date, to_date, comment
                FROM academic_events
                WHERE calendar_type = $1
                  AND from_date <= $3
                  AND to_date >= $2
                ORDER BY from_date ASC
                """,
                calendar_type,
                from_date,
                to_date,
            )
        else:
            rows = await conn.fetch(
                """
                SELECT calendar_type, from_date, to_date, comment
                FROM academic_events
                WHERE from_date <= $2
                  AND to_date >= $1
                ORDER BY from_date ASC
                """,
                from_date,
                to_date,
            )

    return [dict(row) for row in rows]


async def get_academic_events_all(
        calendar_type: str | None = None
)-> list[dict]:
    pool = await get_pool()

    async with pool.acquire() as conn:
        if calendar_type:
            rows = await conn.fetch(
                """
                SELECT calendar_type, from_date, to_date, comment
                FROM academic_events
                WHERE calendar_type = $1
                ORDER BY from_date ASC
                """,
                calendar_type
            )
        else:
            rows = await conn.fetch(
                """
                SELECT calendar_type, from_date, to_date, comment
                FROM academic_events
                ORDER BY from_date ASC
                """
            )

    return [dict(row) for row in rows]
