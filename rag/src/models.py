from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class Notice:
    article_id: str
    title: str
    article_url: str
    content: str | None = None
    board_id: str | None = None
    board_label: str | None = None
    department: str | None = None
    author: str | None = None
    published_at: datetime | None = None
    source_url: str | None = None


@dataclass
class Attachment:
    attachment_id: str
    article_id: str
    filename: str
    original_url: str | None = None
    storage_path: str | None = None
    content_type: str | None = None
    file_ext: str | None = None
    file_size: int | None = None
    file_hash: str | None = None
    parser: str | None = None


@dataclass
class ParsedElement:
    source_type: str
    text: str
    element_type: str | None = None
    page_number: int | None = None
    sheet_name: str | None = None
    bbox: dict | list | None = None
    section_title: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)
    sort_order: int = 0


@dataclass
class Chunk:
    chunk_id: str
    article_id: str
    source_type: str
    content: str
    attachment_id: str | None = None
    chunk_type: str = "text"
    title: str | None = None
    filename: str | None = None
    section_title: str | None = None
    page_number: int | None = None
    bbox: dict | list | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def to_pgvector(vec: list[float]) -> str:
    return "[" + ",".join(str(float(x)) for x in vec) + "]"
