from __future__ import annotations

import hashlib
import re

from bs4 import BeautifulSoup

from src.models import Chunk, ParsedElement


def _chunk_id(*parts: object) -> str:
    digest = hashlib.sha1(":".join(str(p) for p in parts).encode()).hexdigest()
    return f"chk_{digest}"


def _plain_text(html_or_text: str | None) -> str:
    if not html_or_text:
        return ""
    soup = BeautifulSoup(html_or_text, "html.parser")
    text = soup.get_text("\n")
    return re.sub(r"\n{3,}", "\n\n", text).strip()


MAX_EMBED_CHARS = 420


def _split_text(text: str, max_chars: int = 900, overlap: int = 120) -> list[str]:
    text = re.sub(r"[ \t]+", " ", text).strip()
    if len(text) <= max_chars:
        return [text] if text else []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + max_chars)
        boundary = max(text.rfind("\n", start, end), text.rfind(". ", start, end))
        if boundary > start + max_chars // 2:
            end = boundary + 1
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(0, end - overlap)
    return chunks


def _split_table(text: str, max_chars: int = 700) -> list[str]:
    rows = [row.strip() for row in text.splitlines() if row.strip()]
    if not rows:
        return []
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for row in rows:
        row_len = len(row) + 1
        if current and current_len + row_len > max_chars:
            chunks.append("\n".join(current))
            current = []
            current_len = 0
        if row_len > max_chars:
            chunks.extend(_split_text(row, max_chars=max_chars, overlap=0))
            continue
        current.append(row)
        current_len += row_len
    if current:
        chunks.append("\n".join(current))
    return chunks


def _with_prefix(
    text: str,
    *,
    title: str | None,
    filename: str | None = None,
    section_title: str | None = None,
) -> str:
    lines = []
    if title:
        lines.append(f"[공지 제목] {title}")
    if filename:
        lines.append(f"[첨부파일] {filename}")
    if section_title:
        lines.append(f"[섹션] {section_title}")
    lines.append(f"[본문] {text}")
    return "\n".join(lines)


def chunks_from_notice(article_id: str, title: str, content: str | None) -> list[Chunk]:
    chunks = [
        Chunk(
            chunk_id=_chunk_id(article_id, "title", title),
            article_id=article_id,
            source_type="html",
            chunk_type="title",
            title=title,
            content=_with_prefix(title, title=title),
        )
    ]
    for idx, piece in enumerate(_split_text(_plain_text(content), max_chars=560, overlap=80)):
        chunks.append(
            Chunk(
                chunk_id=_chunk_id(article_id, "html", idx, piece[:80]),
                article_id=article_id,
                source_type="html",
                title=title,
                content=_with_prefix(piece, title=title),
                metadata={"order": idx},
            )
        )
    return chunks


def chunks_from_elements(
    article_id: str,
    title: str,
    attachment_id: str,
    filename: str,
    elements: list[ParsedElement],
) -> list[Chunk]:
    chunks: list[Chunk] = []
    for idx, element in enumerate(elements):
        if element.element_type == "table":
            pieces = _split_table(element.text, max_chars=280)
        else:
            pieces = _split_text(element.text, max_chars=320, overlap=40)
        for piece_idx, piece in enumerate(pieces):
            chunks.append(
                Chunk(
                    chunk_id=_chunk_id(attachment_id, idx, piece_idx, piece[:80]),
                    article_id=article_id,
                    attachment_id=attachment_id,
                    source_type=element.source_type,
                    chunk_type=element.element_type or "text",
                    title=title,
                    filename=filename,
                    section_title=element.section_title,
                    page_number=element.page_number,
                    bbox=element.bbox,
                    content=_with_prefix(
                        piece,
                        title=title,
                        filename=filename,
                        section_title=element.section_title or element.sheet_name,
                    ),
                    metadata={"element_order": idx, "piece": piece_idx, "sheet_name": element.sheet_name},
                )
            )
    return chunks
