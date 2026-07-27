from pydantic_ai import RunContext

from app.ai.schemas import AgentDeps
from app.common.ui_events import show_notice
from app.domains.notice.service import run_notice_rag

MAX_NOTICE_TOOL_CONTEXT_CHARS = 6000


def _limit_context_for_model(context: str) -> str:
    """Keep RAG evidence useful without exceeding the chat model context window."""
    if len(context) <= MAX_NOTICE_TOOL_CONTEXT_CHARS:
        return context

    return (
        context[:MAX_NOTICE_TOOL_CONTEXT_CHARS]
        + "\n\n[검색 컨텍스트가 길어 앞부분만 전달되었습니다. 화면의 관련 공지에서 원문을 확인하세요.]"
    )


async def search_hknu_notice(
    ctx: RunContext[AgentDeps],
    query: str,
    k: int = 5,
) -> str:
    """
    한경국립대학교 공지사항과 첨부파일을 검색합니다.

    호출 대상:
    - 장학금, 등록금, 국가장학금, 근로장학
    - 모집, 신청, 접수, 비교과, 취업 프로그램
    - 휴학, 복학, 졸업, 수강, 대학원 입학
    - 학교 홈페이지 공지사항에 올라온 최신 안내

    query는 사용자의 질문에서 핵심 키워드를 보존한 한국어 검색어입니다.
    k는 검색 후보 개수이며 1에서 10 사이를 권장합니다.
    """
    result = await run_notice_rag(query, k=k)

    if result.selected_ids:
        await show_notice(
            session_id=ctx.deps.user_id,
            ids=result.selected_ids,
            uncertain=result.uncertain,
        )

    return _limit_context_for_model(result.context)
