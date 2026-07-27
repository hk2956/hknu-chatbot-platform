from __future__ import annotations

import subprocess
from pathlib import Path

from pptx import Presentation

from src.models import ParsedElement
from src.parsers.base import ParserError, UnsupportedFileType


class PptxParser:
    name = "python_pptx"

    def __init__(self, ext: str = "pptx") -> None:
        self.source_type = ext.lower().lstrip(".")

    async def parse(self, path: Path) -> list[ParsedElement]:
        if self.source_type == "ppt":
            return self._parse_ppt(path)
        return self._parse_pptx(path)

    def _parse_pptx(self, path: Path) -> list[ParsedElement]:
        presentation = Presentation(str(path))
        elements: list[ParsedElement] = []
        for slide_idx, slide in enumerate(presentation.slides, start=1):
            parts: list[str] = []
            blocks: list[dict] = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text and shape.text.strip():
                    text = shape.text.strip()
                    parts.append(text)
                    blocks.append({"type": "text", "text": text})
                if getattr(shape, "has_table", False):
                    table_rows = []
                    for row in shape.table.rows:
                        cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                        if any(cells):
                            table_rows.append(cells)
                    if table_rows:
                        parts.append("\n".join(" | ".join(row) for row in table_rows))
                        blocks.append({"type": "table", "rows": table_rows})
            text = "\n\n".join(parts).strip()
            if text:
                elements.append(
                    ParsedElement(
                        source_type="pptx",
                        element_type="slide",
                        page_number=slide_idx,
                        section_title=f"slide {slide_idx}",
                        text=text,
                        raw={"parser": self.name, "slide": slide_idx, "blocks": blocks},
                        sort_order=slide_idx,
                    )
                )
        if not elements:
            raise ParserError("pptx parser returned no text")
        return elements

    def _parse_ppt(self, path: Path) -> list[ParsedElement]:
        for command in (["catppt", str(path)],):
            try:
                completed = subprocess.run(
                    command,
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
            except FileNotFoundError:
                continue
            except Exception as exc:
                raise ParserError(f"{command[0]} failed: {exc}") from exc
            text = completed.stdout.strip()
            if text:
                return [
                    ParsedElement(
                        source_type="ppt",
                        element_type="text",
                        text=text,
                        raw={"parser": command[0]},
                        sort_order=0,
                    )
                ]
        raise UnsupportedFileType("catppt is not installed for binary PPT parsing")
