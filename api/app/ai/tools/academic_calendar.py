from datetime import date

from pydantic_ai import RunContext

from app.ai.schemas import AgentDeps
from app.common.ui_events import show_calendar_events
from app.domains.academic_calendar.service import (
    format_events,
    get_events_between,
    search_events,
)


async def search_academic_calendar(
    ctx: RunContext[None],
    query: str,
) -> str:
    """
    한경국립대학교 학사일정을 키워드 하나로 검색합니다.

    사용자가 "기말이 언제야", "수강신청 기간 알려줘"처럼 학사일정 날짜를 물으면
    먼저 이 도구로 일정을 찾습니다. 결과의 from_date와 to_date는 답변에 사용하고,
    화면 표시가 가능하면 같은 날짜를 highlight_academic_calendar에 전달합니다.

    Args:
        query: 검색어입니다. 예: "기말시험", "수강신청", "개강"

    검색 결과에는 일정 기간(from_date, to_date)이 포함됩니다.
    """
    events = await search_events(
        query=query,
        calendar_type=None,
        limit=20,
    )

    return format_events(events)


async def get_academic_calendar_between(
    ctx: RunContext[AgentDeps],
    from_date: str,
    to_date: str,
    calendar_type: str | None = None,
) -> str:
    """
    특정 기간과 겹치는 한경국립대학교 학사일정을 조회합니다.

    from_date, to_date는 YYYY-MM-DD 형식입니다.
    calendar_type은 undergraduate, graduate 또는 None입니다.
    """
    try:
        start = date.fromisoformat(from_date)
        end = date.fromisoformat(to_date)
    except ValueError:
        return "날짜 형식이 올바르지 않습니다. YYYY-MM-DD 형식으로 입력해야 합니다."

    if start > end:
        return "from_date는 to_date보다 늦을 수 없습니다."

    events = await get_events_between(
        from_date=start,
        to_date=end,
        calendar_type=calendar_type,
    )

    return format_events(events)


async def highlight_academic_calendar(
    ctx: RunContext[AgentDeps],
    from_date: str,
    to_date: str,
) -> str:
    """
    지정한 날짜 기간과 겹치는 학사일정을 프론트 화면에 표시합니다.

    사용자가 학사일정을 화면에 보여달라, 캘린더에 띄워달라,
    일정 카드를 보여달라, 특정 일정을 하이라이트해달라고 요청하면 호출합니다.
    또한 "기말이 언제야"처럼 날짜를 묻는 학사일정 검색에서 의도한 일정이
    명확히 확인되면, search_academic_calendar 결과의 날짜로 이 도구를 호출해
    화면에도 함께 표시합니다.

    Args:
        from_date: 화면에 표시할 시작 날짜입니다. YYYY-MM-DD 형식입니다.
        to_date: 화면에 표시할 종료 날짜입니다. YYYY-MM-DD 형식입니다.

    검색어를 받지 않습니다. 검색 결과에서 확인한 from_date와 to_date를 전달해야 합니다.
    """
    try:
        start = date.fromisoformat(from_date)
        end = date.fromisoformat(to_date)
    except ValueError:
        return "날짜 형식이 올바르지 않습니다. YYYY-MM-DD 형식으로 입력해야 합니다."

    if start > end:
        return "from_date는 to_date보다 늦을 수 없습니다."

    await show_calendar_events(
        session_id=ctx.deps.user_id,
        events=[],
        from_date=start,
        to_date=end,
    )

    events = await get_events_between(
        from_date=start,
        to_date=end,
        calendar_type=None,
    )

    if not events:
        return "달력을 열었지만 표시할 학사일정을 찾지 못했습니다."

    await show_calendar_events(
        session_id=ctx.deps.user_id,
        events=events,
        from_date=start,
        to_date=end,
    )

    return "학사일정을 화면에 표시했습니다.\n" + format_events(events)
