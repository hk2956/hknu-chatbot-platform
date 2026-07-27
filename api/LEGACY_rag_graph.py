"""
rag_graph.py — LLM 주도 RAG 검색 그래프

흐름:
  PlanSearch → Execute → FetchAttachments → EvaluateAndSelect
                ↑                                    |
                └──────────── Rewrite ───────────────┘ (retry < MAX_RETRY)
                                                     |
                                               Publish → End
"""

from __future__ import annotations

import asyncio
import os
import httpx
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent, UsageLimits
from pydantic_graph import BaseNode, End, Graph, GraphRunContext

from agent import non_think_model

from dotenv import load_dotenv

load_dotenv()

RAG_URL     = os.getenv("RAG_URL", "http://localhost:8100")
MAX_RETRY   = int(os.getenv("RAG_MAX_RETRY", "3"))
RAG_TIMEOUT = float(os.getenv("RAG_TIMEOUT", "10.0"))


# ── 이벤트 발송 주입 ─────────────────────────────────────────────

_push_event_fn = None

def set_push_event_fn(fn):
    global _push_event_fn
    _push_event_fn = fn

async def _push(session_id: str, event: str):
    if _push_event_fn:
        await _push_event_fn(session_id, event)


# ── 상태 ─────────────────────────────────────────────────────────

@dataclass
class Attempt:
    query: str
    strategy: str
    top_score: float
    reason: str


@dataclass
class RagState:
    original_query: str
    session_id: str
    query: str                      = ""
    strategy: str                   = "hybrid"
    k: int                          = 5
    hits: list[dict]                = field(default_factory=list)
    # 각 hit의 첨부파일 텍스트: {article_id: [{filename, text}]}
    attachment_texts: dict          = field(default_factory=dict)
    best_hits: list[dict]           = field(default_factory=list)
    best_score: float               = 0.0
    context: str                    = ""
    attempts: list[Attempt]         = field(default_factory=list)
    retry: int                      = 0
    selected_ids: list[str]         = field(default_factory=list)
    uncertain: bool                 = False

    def __post_init__(self):
        if not self.query:
            self.query = self.original_query


# ── structured output 스키마 ─────────────────────────────────────

class SearchPlan(BaseModel):
    strategy: Literal["vector", "keyword", "hybrid"]
    query: str
    k: int = Field(5, ge=3, le=10)


class EvalResult(BaseModel):
    decision: Literal["accept", "rewrite", "give_up"]
    selected_ids: list[str] = Field(default_factory=list)
    reason: str = ""
    confidence: Literal["high", "low"] = "low"


# ── LLM 에이전트 ─────────────────────────────────────────────────

# def _get_model():
#     from agent import llama_cpp_model
#     return llama_cpp_model

_plan_agent: Agent | None = None
_eval_agent: Agent | None = None

def _plan_agent_instance() -> Agent:
    global _plan_agent
    if _plan_agent is None:
        _plan_agent = Agent(
            non_think_model,
            output_type=SearchPlan,
            system_prompt=(
                "/no_think\n"
                "너는 한경국립대학교 공지사항 검색 전략을 결정하는 전문가야.\n\n"
                "사용자 쿼리와 이전 시도 이력을 보고 최적의 검색 전략을 선택해.\n\n"
                "전략 선택 기준:\n"
                "- vector: 의미 기반 검색. 개념, 설명, 맥락이 중요한 질문에 사용.\n"
                "  예) '장학금 받을 수 있는 방법', '졸업 요건 알려줘'\n"
                "- keyword: 정확한 용어 기반 검색. 특정 제도명, 날짜, 공식 명칭에 사용.\n"
                "  예) '2026년 2학기 국가장학금', '성적우수장학금 신청'\n"
                "- hybrid: 둘 다. 어느 쪽인지 애매하거나 이전 단일 전략이 실패했을 때.\n\n"
                "이전 시도에서 실패한 전략은 반복하지 말 것.\n"
                "k는 구체적인 질문이면 3, 포괄적이면 7~10으로 설정.\n"
                "query는 검색에 최적화된 형태로 정제해도 좋음."
            ),
            retries=5
        )
    return _plan_agent


def _eval_agent_instance() -> Agent:
    global _eval_agent
    if _eval_agent is None:
        _eval_agent = Agent(
            non_think_model,
            output_type=EvalResult,
            system_prompt=(
                "/no_think\n"
                "너는 한경국립대학교 공지사항 검색 결과를 평가하는 전문가야.\n\n"
                "사용자 원본 질문과 검색된 공지 목록(첨부파일 내용 포함)을 보고 판단해:\n\n"
                "- accept: 관련 공지가 있음. selected_ids에 관련 article_id를 담아.\n"
                "  복수 선택 가능. 명백히 관련 없는 건 제외.\n"
                "  confidence: 확실히 맞으면 'high', 애매하면 'low'\n"
                "- rewrite: 결과가 불충분함. reason에 다음 검색 힌트를 구체적으로 작성.\n"
                "- give_up: 최선을 다했지만 관련 공지 없음.\n"
                "  이때도 그나마 가장 관련 있어 보이는 id가 있으면 selected_ids에 담아.\n\n"
                "주의:\n"
                "- 첨부파일 내용이 제공된 경우 반드시 참고해서 판단할 것.\n"
                "- score가 높아도 본문+첨부 내용이 무관하면 rewrite.\n"
                "- score가 낮아도 첨부파일 내용이 질문에 답하면 accept."
            ),
            retries=5
        )
    return _eval_agent


# ── HTTP 헬퍼 ────────────────────────────────────────────────────

async def _call_rag(query: str, k: int) -> dict:
    async with httpx.AsyncClient(timeout=RAG_TIMEOUT) as client:
        resp = await client.post(
            f"{RAG_URL}/search",
            json={"query": query, "k": k},
        )
        resp.raise_for_status()
        return resp.json()


async def _call_attachments(article_id: str) -> list[dict]:
    try:
        async with httpx.AsyncClient(timeout=RAG_TIMEOUT) as client:
            resp = await client.get(f"{RAG_URL}/notices/{article_id}/attachments")
            if resp.status_code == 200:
                return resp.json().get("attachments", [])
    except Exception as e:
        print(f"[RAG] attachments 조회 실패 ({article_id}): {e}")
    return []


def _hits_summary(hits: list[dict], attachment_texts: dict) -> str:
    """LLM에 넘길 hits 요약 — 첨부파일 텍스트 포함."""
    if not hits:
        return "검색 결과 없음"
    lines = []
    for h in hits:
        aid          = h.get("article_id", "?")
        title        = h.get("title", "(제목 없음)")[:60]
        score        = round(h.get("score", 0.0), 3)
        date         = h.get("date", "")[:10]
        source       = h.get("source", "notice")
        has_text     = h.get("has_text", True)
        matched_file = h.get("matched_file", "")

        meta = f"score={score}, date={date}, source={source}, has_text={has_text}"
        if matched_file:
            meta += f", matched={matched_file}"
        lines.append(f"- [{aid}] {title} ({meta})")

        # 첨부파일 텍스트가 있으면 요약 추가
        atts = attachment_texts.get(aid, [])
        for att in atts:
            if att.get("text"):
                snippet = att["text"][:300].replace("\n", " ")
                lines.append(f"  [첨부: {att['filename']}] {snippet}...")

    return "\n".join(lines)


def _needs_attachments(hits: list[dict]) -> list[str]:
    """첨부파일 조회가 필요한 article_id 목록.
    files가 있는 hit은 모두 조회 — 본문이 있어도 첨부에 핵심 내용이 있을 수 있음.
    """
    return [
        h["article_id"] for h in hits
        if h.get("article_id") and h.get("files")
    ]


# ── 그래프 노드 ──────────────────────────────────────────────────

@dataclass
class PlanSearch(BaseNode[RagState]):
    """LLM이 검색 전략과 쿼리를 결정."""

    async def run(self, ctx: GraphRunContext[RagState]) -> Execute:
        state = ctx.state

        attempts_text = ""
        if state.attempts:
            lines = [
                f"- 쿼리: '{a.query}' | 전략: {a.strategy} "
                f"| top_score: {a.top_score:.3f} | 이유: {a.reason}"
                for a in state.attempts
            ]
            attempts_text = "이전 시도 이력:\n" + "\n".join(lines)

        prompt = (
            f"원본 질문: {state.original_query}\n"
            f"현재 쿼리: {state.query}\n"
            f"{attempts_text}\n\n"
            "위 정보를 바탕으로 검색 전략을 결정해."
        )

        try:
            result = await _plan_agent_instance().run(
                prompt,
                usage_limits=UsageLimits(request_limit=5, tool_calls_limit=0),
            )
            plan = result.output
            state.query    = plan.query
            state.strategy = plan.strategy
            state.k        = plan.k
        except Exception as e:
            print(f"[RAG] PlanSearch LLM 실패, 기본값 사용: {e}")
            if not state.attempts:
                state.strategy = "hybrid"
            else:
                used = {a.strategy for a in state.attempts}
                for s in ["hybrid", "vector", "keyword"]:
                    if s not in used:
                        state.strategy = s
                        break

        print(f"[RAG] PlanSearch → strategy={state.strategy}, k={state.k}, query='{state.query}'")
        return Execute()


@dataclass
class Execute(BaseNode[RagState]):
    """전략에 따라 RAG 서버를 호출. LLM 없음."""

    async def run(self, ctx: GraphRunContext[RagState]) -> FetchAttachments:
        state = ctx.state
        hits = []
        context = ""

        try:
            if state.strategy == "hybrid":
                vec_task = _call_rag(state.query, state.k)
                kw_task  = _call_rag(" ".join(state.query.split()), state.k)
                vec_res, kw_res = await asyncio.gather(vec_task, kw_task, return_exceptions=True)

                seen = {}
                for res in [vec_res, kw_res]:
                    if isinstance(res, Exception):
                        continue
                    for h in res.get("hits", []):
                        aid = h.get("article_id")
                        if aid and (aid not in seen or h.get("score", 0) > seen[aid].get("score", 0)):
                            seen[aid] = h
                hits    = sorted(seen.values(), key=lambda h: h.get("score", 0), reverse=True)[:state.k]
                context = vec_res.get("context", "") if not isinstance(vec_res, Exception) else ""
            else:
                res     = await _call_rag(state.query, state.k)
                hits    = res.get("hits", [])
                context = res.get("context", "")

        except Exception as e:
            print(f"[RAG] Execute 검색 실패: {e}")

        state.hits    = hits
        state.context = context

        top = hits[0].get("score", 0.0) if hits else 0.0
        if top > state.best_score:
            state.best_score = top
            state.best_hits  = hits
            state.context    = context

        print(f"[RAG] Execute → {len(hits)}개 hits, top_score={top:.3f}")
        return FetchAttachments()


@dataclass
class FetchAttachments(BaseNode[RagState]):
    """
    source==attachment 이거나 has_text==false인 hits의 첨부파일을 미리 조회.
    EvaluateAndSelect가 실제 내용을 보고 판단할 수 있도록 한다. LLM 없음.
    """

    async def run(self, ctx: GraphRunContext[RagState]) -> EvaluateAndSelect:
        state = ctx.state
        need  = _needs_attachments(state.hits)

        if not need:
            print("[RAG] FetchAttachments → 조회 불필요")
            return EvaluateAndSelect()

        print(f"[RAG] FetchAttachments → {len(need)}건 조회: {need}")

        results = await asyncio.gather(
            *[_call_attachments(aid) for aid in need],
            return_exceptions=True,
        )

        for aid, attachments in zip(need, results):
            if isinstance(attachments, Exception) or not attachments:
                continue
            texts = [
                {"filename": a["filename"], "text": a["text"]}
                for a in attachments
                if a.get("has_text") and a.get("text")
            ]
            if texts:
                state.attachment_texts[aid] = texts

        print(f"[RAG] FetchAttachments → {len(state.attachment_texts)}건 텍스트 확보")
        return EvaluateAndSelect()


@dataclass
class EvaluateAndSelect(BaseNode[RagState]):
    """LLM이 본문 + 첨부파일 내용을 모두 보고 평가."""

    async def run(self, ctx: GraphRunContext[RagState]) -> Publish | Rewrite:
        state = ctx.state
        top_score = state.hits[0].get("score", 0.0) if state.hits else 0.0

        prompt = (
            f"원본 질문: {state.original_query}\n"
            f"검색 쿼리: {state.query} (전략: {state.strategy})\n"
            f"재시도 횟수: {state.retry}/{MAX_RETRY}\n\n"
            f"검색 결과 (첨부파일 내용 포함):\n"
            f"{_hits_summary(state.hits, state.attachment_texts)}\n\n"
            "위 결과를 평가하고 결정해."
        )

        try:
            result = await _eval_agent_instance().run(
                prompt,
                usage_limits=UsageLimits(request_limit=5, tool_calls_limit=0),
            )
            eval_result = result.output
        except Exception as e:
            print(f"[RAG] EvaluateAndSelect LLM 실패: {e}")
            if top_score >= 0.4:
                eval_result = EvalResult(
                    decision="accept",
                    selected_ids=[state.hits[0]["article_id"]] if state.hits else [],
                    reason="",
                    confidence="low",
                )
            elif state.retry < MAX_RETRY:
                eval_result = EvalResult(
                    decision="rewrite",
                    selected_ids=[],
                    reason="LLM 평가 실패 — 쿼리 재작성 시도",
                    confidence="low",
                )
            else:
                eval_result = EvalResult(
                    decision="give_up",
                    selected_ids=[h["article_id"] for h in state.best_hits[:2]],
                    reason="최대 재시도 초과",
                    confidence="low",
                )

        state.attempts.append(Attempt(
            query=state.query,
            strategy=state.strategy,
            top_score=top_score,
            reason=eval_result.reason,
        ))

        print(f"[RAG] Evaluate → decision={eval_result.decision}, ids={eval_result.selected_ids}")

        if eval_result.decision == "accept":
            state.selected_ids = eval_result.selected_ids
            state.uncertain    = eval_result.confidence == "low"
            return Publish()

        if eval_result.decision == "rewrite" and state.retry < MAX_RETRY:
            return Rewrite(hint=eval_result.reason)

        # give_up 또는 retry 소진
        state.selected_ids = [h["article_id"] for h in state.best_hits if h.get("article_id")][:3]
        state.uncertain    = True
        return Publish()


@dataclass
class Rewrite(BaseNode[RagState]):
    hint: str = ""

    async def run(self, ctx: GraphRunContext[RagState]) -> PlanSearch:
        state = ctx.state
        state.retry += 1
        state.attachment_texts = {}   # 재검색 시 첨부파일 캐시 초기화
        state.query = f"{state.original_query} [{self.hint}]" if self.hint else state.original_query
        print(f"[RAG] Rewrite → retry={state.retry}, hint='{self.hint}'")
        return PlanSearch()


@dataclass
class Publish(BaseNode[RagState]):
    """선택된 공지를 push_event로 전송하고 context 반환."""

    async def run(self, ctx: GraphRunContext[RagState]) -> End[str]:
        state = ctx.state

        if state.selected_ids:
            ids_str = ",".join(state.selected_ids)
            suffix  = "?" if state.uncertain else ""
            event   = f"[NOTICE:{ids_str}{suffix}]"
            await _push(state.session_id, event)
            print(f"[RAG] Publish → {event}")
        else:
            print("[RAG] Publish → 전송할 공지 없음")

        # context + 선택된 공지의 첨부파일 텍스트 합산
        att_parts = []
        for aid in state.selected_ids:
            for att in state.attachment_texts.get(aid, []):
                if att.get("text"):
                    att_parts.append(f"[첨부: {att['filename']}]\n{att['text'][:1000]}")

        final_context = state.context
        if att_parts:
            final_context = f"{final_context}\n\n" + "\n\n".join(att_parts)

        return End(final_context.strip() or "관련 공지를 찾지 못했습니다.")


# ── 그래프 정의 ──────────────────────────────────────────────────

rag_graph = Graph(nodes=[PlanSearch, Execute, FetchAttachments, EvaluateAndSelect, Rewrite, Publish])


# ── 진입점 ───────────────────────────────────────────────────────

async def run_rag(query: str, session_id: str) -> str:
    state = RagState(original_query=query, session_id=session_id)
    try:
        result = await rag_graph.run(PlanSearch(), state=state)
        return result.output
    except Exception as e:
        print(f"[RAG] rag_graph 실행 실패: {e}")
        return "공지 검색 중 오류가 발생했습니다."
    
# print(rag_graph.mermaid_code(start_node=PlanSearch))