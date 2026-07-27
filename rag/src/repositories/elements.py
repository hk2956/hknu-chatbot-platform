from __future__ import annotations

import hashlib
import json

from src.database import execute, fetch
from src.models import ParsedElement


def element_id(article_id: str, attachment_id: str | None, order: int, text: str) -> str:
    digest = hashlib.sha1(f"{article_id}:{attachment_id}:{order}:{text[:80]}".encode()).hexdigest()
    return f"el_{digest}"


async def replace_elements(
    article_id: str,
    attachment_id: str | None,
    elements: list[ParsedElement],
) -> None:
    if attachment_id:
        await execute("DELETE FROM document_elements WHERE attachment_id=$1", attachment_id)
    else:
        await execute(
            "DELETE FROM document_elements WHERE article_id=$1 AND attachment_id IS NULL",
            article_id,
        )
    for idx, el in enumerate(elements):
        await execute(
            """
            INSERT INTO document_elements (
                element_id, article_id, attachment_id, source_type, element_type,
                page_number, sheet_name, bbox, section_title, text, raw, sort_order
            )
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8::jsonb,$9,$10,$11::jsonb,$12)
            """,
            element_id(article_id, attachment_id, idx, el.text),
            article_id,
            attachment_id,
            el.source_type,
            el.element_type,
            el.page_number,
            el.sheet_name,
            json.dumps(el.bbox) if el.bbox is not None else None,
            el.section_title,
            el.text,
            json.dumps(el.raw),
            el.sort_order or idx,
        )


async def list_elements(article_id: str, attachment_id: str | None = None):
    if attachment_id:
        return await fetch(
            """
            SELECT * FROM document_elements
            WHERE article_id=$1 AND attachment_id=$2
            ORDER BY sort_order
            """,
            article_id,
            attachment_id,
        )
    return await fetch(
        "SELECT * FROM document_elements WHERE article_id=$1 ORDER BY sort_order",
        article_id,
    )
