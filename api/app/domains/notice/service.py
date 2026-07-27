import asyncio
from dataclasses import dataclass
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field
from pydantic_ai import Agent, UsageLimits

from app.ai.agent import _get_model
from app.core.config import get_settings


MAX_RETRY = 3
AUTO_ACCEPT_SCORE = 0.4
ATTACHMENT_SNIPPET_LIMIT = 300
FINAL_ATTACHMENT_LIMIT = 1000
MAX_NOTICE_EVENT_IDS = 5


@dataclass
class NoticeSearchAttempt:
    query: str
    strategy: str
    top_score: float
    reason: str


@dataclass
class NoticeSearchResult:
    context: str
    selected_ids: list[str]
    uncertain: bool
    hits: list[dict[str, Any]]


class SearchPlan(BaseModel):
    strategy: Literal["vector", "keyword", "hybrid"] = "hybrid"
    query: str
    k: int = Field(5, ge=1, le=10)


class EvalResult(BaseModel):
    decision: Literal["accept", "rewrite", "give_up"]
    selected_ids: list[str] = Field(default_factory=list)
    reason: str = ""
    confidence: Literal["high", "low"] = "low"


_plan_agent: Agent | None = None
_eval_agent: Agent | None = None
_notice_client: httpx.AsyncClient | None = None


def _notice_url(path: str) -> str:
    settings = get_settings()
    return f"{settings.rag_url.rstrip('/')}/{path.lstrip('/')}"


def _get_notice_client() -> httpx.AsyncClient:
    global _notice_client
    if _notice_client is None:
        settings = get_settings()
        _notice_client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.rag_timeout),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
    return _notice_client


async def close_notice_client() -> None:
    global _notice_client
    if _notice_client is not None:
        await _notice_client.aclose()
        _notice_client = None


async def _request_json(method: str, path: str, **kwargs) -> dict[str, Any]:
    response = await _get_notice_client().request(
        method,
        _notice_url(path),
        **kwargs,
    )
    response.raise_for_status()
    return response.json()


async def search_notices(query: str, k: int = 5) -> dict[str, Any]:
    k = max(1, min(k, 20))
    return await _request_json("POST", "/search", json={"query": query, "k": k})


async def list_notices(limit: int = 30, offset: int = 0) -> dict[str, Any]:
    limit = max(1, min(limit, 100))
    offset = max(0, offset)
    return await _request_json(
        "GET",
        "/notices",
        params={"limit": limit, "offset": offset},
    )


async def get_notice(article_id: str) -> dict[str, Any]:
    return await _request_json("GET", f"/notice/{article_id}")


async def get_notice_bundle(article_id: str) -> dict[str, Any]:
    return await _request_json("GET", f"/notices/{article_id}/bundle")


async def get_notice_attachments(article_id: str) -> list[dict[str, Any]]:
    try:
        payload = await _request_json("GET", f"/notices/{article_id}/attachments")
    except Exception as exc:
        print(f"[NOTICE] attachments fetch failed ({article_id}): {exc}")
        return []

    return payload.get("attachments", [])


async def get_notice_admin_stats() -> dict[str, Any]:
    return await _request_json("GET", "/admin/stats")


async def get_notice_admin_job() -> dict[str, Any]:
    return await _request_json("GET", "/admin/job")


async def restore_notice_artifacts() -> dict[str, Any]:
    return await _request_json("POST", "/admin/restore-artifacts")


def _plan_agent_instance() -> Agent:
    global _plan_agent

    if _plan_agent is None:
        _plan_agent = Agent(
            _get_model(),
            output_type=SearchPlan,
            system_prompt=(
                "너는 한경국립대학교 공지사항 검색 전략을 결정하는 전문가다.\n"
                "사용자 질문과 이전 시도 이력을 보고 검색에 적합한 query와 k를 정한다.\n"
                "strategy는 vector, keyword, hybrid 중 하나로 고르되 현재 검색 API에는 "
                "직접 전달되지 않으므로 query 품질을 가장 중요하게 본다.\n"
                "특정 제도명, 일정, 공지 제목은 핵심 키워드를 보존하고, 포괄 질문은 "
                "관련 동의어를 포함한 짧은 검색어로 정리한다.\n"
                "이전 시도에서 부족했던 점이 있으면 같은 query를 반복하지 않는다."
            ),
            retries=3,
        )

    return _plan_agent


def _eval_agent_instance() -> Agent:
    global _eval_agent

    if _eval_agent is None:
        _eval_agent = Agent(
            _get_model(),
            output_type=EvalResult,
            system_prompt=(
                "너는 한경국립대학교 공지사항 검색 결과를 평가하는 전문가다.\n"
                "사용자 질문과 검색 결과, 첨부파일 일부 내용을 보고 다음 중 하나로 판단한다.\n"
                "accept: 관련 공지가 있다. selected_ids에 article_id를 담는다.\n"
                "rewrite: 결과가 불충분하다. reason에 다음 검색 힌트를 짧게 쓴다.\n"
                "give_up: 관련 공지를 찾기 어렵다. 그래도 후보가 있으면 selected_ids에 담는다.\n"
                "첨부파일 내용이 질문에 답하면 score가 낮아도 accept할 수 있다.\n"
                "제목만 비슷하고 본문/첨부가 무관하면 rewrite 또는 give_up으로 판단한다."
            ),
            retries=3,
        )

    return _eval_agent


def _needs_attachments(hits: list[dict[str, Any]]) -> list[str]:
    return [
        hit["article_id"]
        for hit in hits
        if hit.get("article_id") and hit.get("files")
    ]


def _hit_ids(hits: list[dict[str, Any]], limit: int = MAX_NOTICE_EVENT_IDS) -> list[str]:
    ids: list[str] = []

    for hit in hits:
        article_id = hit.get("article_id")

        if not article_id or article_id in ids:
            continue

        ids.append(article_id)

        if len(ids) >= limit:
            break

    return ids


def _merge_notice_ids(
    selected_ids: list[str],
    hits: list[dict[str, Any]],
    limit: int = MAX_NOTICE_EVENT_IDS,
) -> list[str]:
    ids: list[str] = []

    for article_id in [*selected_ids, *_hit_ids(hits, limit=limit)]:
        if not article_id or article_id in ids:
            continue

        ids.append(article_id)

        if len(ids) >= limit:
            break

    return ids


def _accept_clear_results(hits: list[dict[str, Any]]) -> EvalResult | None:
    """Skip the auxiliary LLM when retrieval already has a clear candidate."""
    if not hits:
        return None

    top_score = float(hits[0].get("score") or 0.0)
    if top_score < AUTO_ACCEPT_SCORE:
        return None

    return EvalResult(
        decision="accept",
        selected_ids=_hit_ids(hits),
        confidence="low",
        reason=f"상위 검색 점수 {top_score:.3f}로 자동 채택",
    )


def _hits_summary(
    hits: list[dict[str, Any]],
    attachment_texts: dict[str, list[dict[str, str]]],
) -> str:
    if not hits:
        return "검색 결과 없음"

    lines: list[str] = []

    for hit in hits:
        article_id = hit.get("article_id", "?")
        title = str(hit.get("title") or "(제목 없음)")[:80]
        score = round(float(hit.get("score") or 0.0), 3)
        date = str(hit.get("date") or "")[:10]
        source = hit.get("source") or "notice"
        matched_file = hit.get("matched_file") or ""
        url = hit.get("url") or ""

        meta = f"score={score}, date={date}, source={source}"
        if matched_file:
            meta += f", matched={matched_file}"
        if url:
            meta += f", url={url}"

        lines.append(f"- [{article_id}] {title} ({meta})")

        for attachment in attachment_texts.get(article_id, []):
            text = attachment.get("text")
            if not text:
                continue
            snippet = text[:ATTACHMENT_SNIPPET_LIMIT].replace("\n", " ")
            filename = attachment.get("filename", "첨부파일")
            lines.append(f"  [첨부: {filename}] {snippet}...")

    return "\n".join(lines)


async def _fetch_attachment_texts(
    hits: list[dict[str, Any]],
) -> dict[str, list[dict[str, str]]]:
    article_ids = _needs_attachments(hits)

    if not article_ids:
        return {}

    results = await asyncio.gather(
        *[get_notice_attachments(article_id) for article_id in article_ids],
        return_exceptions=True,
    )

    attachment_texts: dict[str, list[dict[str, str]]] = {}

    for article_id, attachments in zip(article_ids, results):
        if isinstance(attachments, Exception):
            continue

        texts = [
            {
                "filename": str(attachment.get("filename") or "첨부파일"),
                "text": str(attachment.get("text") or ""),
            }
            for attachment in attachments
            if attachment.get("has_text") and attachment.get("text")
        ]

        if texts:
            attachment_texts[article_id] = texts

    return attachment_texts


def _attempts_text(attempts: list[NoticeSearchAttempt]) -> str:
    if not attempts:
        return ""

    lines = [
        f"- query='{attempt.query}', strategy={attempt.strategy}, "
        f"top_score={attempt.top_score:.3f}, reason={attempt.reason}"
        for attempt in attempts
    ]

    return "이전 시도:\n" + "\n".join(lines)


async def _plan_search(
    original_query: str,
    current_query: str,
    attempts: list[NoticeSearchAttempt],
) -> SearchPlan:
    prompt = (
        f"원본 질문: {original_query}\n"
        f"현재 검색어: {current_query}\n"
        f"{_attempts_text(attempts)}\n\n"
        "다음 검색 계획을 정하라."
    )

    try:
        result = await asyncio.wait_for(
            _plan_agent_instance().run(
                prompt,
                usage_limits=UsageLimits(request_limit=3, tool_calls_limit=0),
            ),
            timeout=min(get_settings().rag_timeout, get_settings().notice_rag_llm_timeout),
        )
        return result.output
    except Exception as exc:
        print(f"[NOTICE] plan failed, fallback used: {type(exc).__name__}: {exc}")
        return SearchPlan(query=current_query or original_query, strategy="hybrid", k=5)


async def _evaluate_results(
    original_query: str,
    plan: SearchPlan,
    retry: int,
    hits: list[dict[str, Any]],
    attachment_texts: dict[str, list[dict[str, str]]],
) -> EvalResult:
    top_score = float(hits[0].get("score") or 0.0) if hits else 0.0
    prompt = (
        f"원본 질문: {original_query}\n"
        f"검색 쿼리: {plan.query} (전략: {plan.strategy})\n"
        f"재시도 횟수: {retry}/{MAX_RETRY}\n\n"
        f"검색 결과:\n{_hits_summary(hits, attachment_texts)}\n\n"
        "위 결과를 평가하라."
    )

    try:
        result = await asyncio.wait_for(
            _eval_agent_instance().run(
                prompt,
                usage_limits=UsageLimits(request_limit=3, tool_calls_limit=0),
            ),
            timeout=min(get_settings().rag_timeout, get_settings().notice_rag_llm_timeout),
        )
        return result.output
    except Exception as exc:
        print(f"[NOTICE] evaluate failed, fallback used: {type(exc).__name__}: {exc}")
        if top_score >= 0.4 and hits:
            return EvalResult(
                decision="accept",
                selected_ids=_hit_ids(hits),
                confidence="low",
            )
        if retry < MAX_RETRY:
            return EvalResult(
                decision="rewrite",
                reason="검색 결과 평가 실패. 핵심 키워드 중심으로 다시 검색",
                confidence="low",
            )
        return EvalResult(
            decision="give_up",
            selected_ids=_hit_ids(hits),
            reason="최대 재시도 초과",
            confidence="low",
        )


def _build_final_context(
    context: str,
    selected_ids: list[str],
    attachment_texts: dict[str, list[dict[str, str]]],
) -> str:
    parts = [context.strip()] if context.strip() else []

    for article_id in selected_ids:
        for attachment in attachment_texts.get(article_id, []):
            text = attachment.get("text")
            if not text:
                continue
            filename = attachment.get("filename", "첨부파일")
            parts.append(f"[첨부: {filename}]\n{text[:FINAL_ATTACHMENT_LIMIT]}")

    return "\n\n".join(parts).strip()


async def run_notice_rag(query: str, *, k: int = 5) -> NoticeSearchResult:
    original_query = query.strip()
    current_query = original_query
    attempts: list[NoticeSearchAttempt] = []
    best_hits: list[dict[str, Any]] = []
    best_score = 0.0
    best_context = ""
    best_attachment_texts: dict[str, list[dict[str, str]]] = {}

    for retry in range(MAX_RETRY + 1):
        plan = await _plan_search(original_query, current_query, attempts)
        plan.k = max(1, min(plan.k or k, 10))

        try:
            payload = await search_notices(plan.query, plan.k)
            hits = payload.get("hits", [])
            context = payload.get("context", "")
        except Exception as exc:
            print(f"[NOTICE] search failed: {exc}")
            hits = []
            context = ""

        attachment_texts = await _fetch_attachment_texts(hits)
        top_score = float(hits[0].get("score") or 0.0) if hits else 0.0

        if top_score > best_score:
            best_score = top_score
            best_hits = hits
            best_context = context
            best_attachment_texts = attachment_texts

        eval_result = _accept_clear_results(hits)
        if eval_result is None:
            eval_result = await _evaluate_results(
                original_query=original_query,
                plan=plan,
                retry=retry,
                hits=hits,
                attachment_texts=attachment_texts,
            )

        attempts.append(
            NoticeSearchAttempt(
                query=plan.query,
                strategy=plan.strategy,
                top_score=top_score,
                reason=eval_result.reason,
            )
        )

        if eval_result.decision == "accept":
            selected_ids = _merge_notice_ids(eval_result.selected_ids, hits)
            final_context = _build_final_context(
                context,
                selected_ids,
                attachment_texts,
            )
            return NoticeSearchResult(
                context=final_context or "관련 공지 내용을 찾았습니다.",
                selected_ids=selected_ids,
                uncertain=eval_result.confidence == "low",
                hits=hits,
            )

        if eval_result.decision == "rewrite" and retry < MAX_RETRY:
            hint = eval_result.reason.strip()
            current_query = f"{original_query} {hint}".strip()
            continue

        break

    selected_ids = _merge_notice_ids([], best_hits)
    final_context = _build_final_context(
        best_context,
        selected_ids,
        best_attachment_texts,
    )

    return NoticeSearchResult(
        context=final_context or "관련 공지를 찾지 못했습니다.",
        selected_ids=selected_ids,
        uncertain=True,
        hits=best_hits,
    )
