from __future__ import annotations

import re
from pathlib import Path


_unsafe = re.compile(r"[^0-9A-Za-z가-힣._ -]+")


def safe_filename(filename: str) -> str:
    cleaned = _unsafe.sub("_", filename).strip().strip(".")
    return cleaned or "attachment"


def attachment_path(root: Path, article_id: str, filename: str) -> Path:
    return root / safe_filename(article_id) / safe_filename(filename)
