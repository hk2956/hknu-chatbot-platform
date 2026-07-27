from __future__ import annotations

import subprocess
from pathlib import Path

from docx import Document

from src.models import ParsedElement
from src.parsers.base import ParserError, UnsupportedFileType


class DocxParser:
    name = "python_docx"

    def __init__(self, ext: str = "docx") -> None:
        self.source_type = ext.lower().lstrip(".")

    async def parse(self, path: Path) -> list[ParsedElement]:
        if self.source_type == "doc":
            return self._parse_doc(path)
        return self._parse_docx(path)

    def _parse_docx(self, path: Path) -> list[ParsedElement]:
        doc = Document(str(path))
        elements: list[ParsedElement] = []
        section_title: str | None = None
        order = 0
        for paragraph in doc.paragraphs:
            text = paragraph.text.strip()
            if not text:
                continue
            style = paragraph.style.name if paragraph.style else ""
            element_type = "heading" if style.lower().startswith("heading") else "paragraph"
            if element_type == "heading":
                section_title = text
            elements.append(
                ParsedElement(
                    source_type="docx",
                    element_type=element_type,
                    section_title=section_title,
                    text=text,
                    raw={"style": style},
                    sort_order=order,
                )
            )
            order += 1
        for table_idx, table in enumerate(doc.tables):
            rows = []
            for row in table.rows:
                cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                if any(cells):
                    rows.append(" | ".join(cells))
            if rows:
                raw_rows = [line.split(" | ") for line in rows]
                elements.append(
                    ParsedElement(
                        source_type="docx",
                        element_type="table",
                        section_title=section_title,
                        text="\n".join(rows),
                        raw={"table_index": table_idx, "rows": raw_rows},
                        sort_order=order,
                    )
                )
                order += 1
        return elements

    def _parse_doc(self, path: Path) -> list[ParsedElement]:
        for command in (["antiword", str(path)], ["catdoc", str(path)]):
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
                        source_type="doc",
                        element_type="text",
                        text=text,
                        raw={"parser": command[0]},
                        sort_order=0,
                    )
                ]
        raise UnsupportedFileType("antiword/catdoc is not installed for binary DOC parsing")
