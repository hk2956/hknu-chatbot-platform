from __future__ import annotations

from pathlib import Path

from src.models import ParsedElement
from src.parsers.base import UnsupportedFileType


class ImageParser:
    name = "image_skipped"

    def __init__(self, ext: str) -> None:
        self.source_type = ext.lower().lstrip(".")

    async def parse(self, path: Path) -> list[ParsedElement]:
        raise UnsupportedFileType("image OCR is intentionally skipped for now")
