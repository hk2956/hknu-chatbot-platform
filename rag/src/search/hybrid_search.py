from __future__ import annotations

import logging
from collections import defaultdict
from datetime import UTC, datetime

from src.embeddings.service import embed_text
from src.repositories.chunks import html_context_for_articles
from src.search.keyword_search import keyword_search, title_filename_search
from src.search.vector_search import vector_search

logger = logging.getLogger(__name__)
MAX_CONTEXT_CHARS_PER_HIT = 1800

def _date_text(value) -> str:
    if not value:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    return str(value)[:10]


def _freshness_boost(value) -> float:
    if not isinstance(value, datetime):
        return 0.0
    now = datetime.now(UTC).replace(tzinfo=None)
    days = max((now - value).days, 0)
    if days <= 30:
        return 0.08
    if days <= 180:
        return 0.04
    return 0.0


def _merge(result_sets: list[tuple[str, list]], k: int) -> list[dict]:
    by_article: dict[str, dict] = {}
    files: dict[str, set[str]] = defaultdict(set)
    for source_name, rows in result_sets:
        weight = {"vector": 0.55, "keyword": 0.35, "title": 0.45}.get(source_name, 0.2)
        for rank, row in enumerate(rows, start=1):
            aid = row["article_id"]
            base_score = float(row["score"] or 0.0)
            score = weight * base_score + 1.0 / (60 + rank) + _freshness_boost(row["published_at"])
            if row["filename"]:
                files[aid].add(row["filename"])
                score += 0.03
            if aid not in by_article or score > by_article[aid]["score"]:
                by_article[aid] = {
                    "article_id": aid,
                    "title": row["title"],
                    "score": score,
                    "date": _date_text(row["published_at"]),
                    "source": row["source_type"],
                    "matched_file": row["filename"],
                    "chunk_id": row["chunk_id"],
                    "page_number": row["page_number"],
                    "bbox": row["bbox"],
                    "has_text": bool(row["content"]),
                    "url": row["article_url"],
                    "_content": row["content"],
                    "_contents": [],
                }
            content = str(row["content"] or "").strip()
            if content and content not in by_article[aid]["_contents"]:
                by_article[aid]["_contents"].append(content)
    hits = sorted(by_article.values(), key=lambda item: item["score"], reverse=True)[:k]
    for hit in hits:
        hit["files"] = sorted(files.get(hit["article_id"], set()))
        hit["score"] = round(float(hit["score"]), 4)
    return hits


def _build_context(hits: list[dict]) -> str:
    lines: list[str] = []
    for idx, hit in enumerate(hits, start=1):
        header = f"[{idx}] {hit.get('title')} ({hit.get('date')})"
        if hit.get("matched_file"):
            header += f" / 첨부: {hit['matched_file']}"
        lines.append(header)
        content_parts: list[str] = []
        for value in [hit.get("_content"), *(hit.get("_contents") or [])]:
            content = str(value or "").replace("\n", " ").strip()
            if content and content not in content_parts:
                content_parts.append(content)
        lines.append(" ".join(content_parts)[:MAX_CONTEXT_CHARS_PER_HIT])
    return "\n\n".join(lines)


async def _add_html_context(hits: list[dict]) -> None:
    rows = await html_context_for_articles(
        [hit["article_id"] for hit in hits],
    )
    by_article = {hit["article_id"]: hit for hit in hits}
    for row in rows:
        hit = by_article.get(row["article_id"])
        if hit is None:
            continue
        content = str(row["content"] or "").strip()
        if content and content not in hit["_contents"]:
            hit["_contents"].append(content)


async def search(query: str, k: int = 5) -> dict:
    limit = max(k * 3, 10)
    vector_rows = []
    try:
        query_embedding = await embed_text(query)
        vector_rows = await vector_search(query_embedding, limit)
    except Exception:
        logger.warning(
            "vector search unavailable; using keyword fallback",
            exc_info=True,
        )
        vector_rows = []
    keyword_rows = await keyword_search(query, limit)
    title_rows = await title_filename_search(query, limit)
    hits = _merge(
        [("vector", vector_rows), ("keyword", keyword_rows), ("title", title_rows)],
        k,
    )
    await _add_html_context(hits)
    context = _build_context(hits)
    for hit in hits:
        hit.pop("_content", None)
        hit.pop("_contents", None)
    return {"hits": hits, "context": context}
