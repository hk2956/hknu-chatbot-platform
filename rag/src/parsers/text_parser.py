from __future__ import annotations

import csv
import json
from pathlib import Path

from bs4 import BeautifulSoup

from src.models import ParsedElement
from src.parsers.base import ParserError


class TextParser:
    name = "text_parser"

    def __init__(self, ext: str = "txt") -> None:
        self.source_type = ext.lower().lstrip(".")

    async def parse(self, path: Path) -> list[ParsedElement]:
        text = self._read_text(path)
        if self.source_type in {"html", "htm"}:
            text = BeautifulSoup(text, "html.parser").get_text("\n", strip=True)
        elif self.source_type == "json":
            text = self._json_text(text)
        elif self.source_type in {"csv", "tsv"}:
            text = self._table_text(path)
        if not text.strip():
            raise ParserError("text parser returned no text")
        return [
            ParsedElement(
                source_type=self.source_type,
                element_type="text",
                text=text.strip(),
                raw={"parser": self.name},
                sort_order=0,
            )
        ]

    def _read_text(self, path: Path) -> str:
        data = path.read_bytes()
        for encoding in ("utf-8-sig", "utf-8", "cp949", "euc-kr"):
            try:
                return data.decode(encoding)
            except UnicodeDecodeError:
                continue
        return data.decode("utf-8", errors="ignore")

    def _json_text(self, text: str) -> str:
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            return text
        return json.dumps(payload, ensure_ascii=False, indent=2)

    def _table_text(self, path: Path) -> str:
        delimiter = "\t" if self.source_type == "tsv" else ","
        text = self._read_text(path)
        rows = []
        for row in csv.reader(text.splitlines(), delimiter=delimiter):
            cells = [cell.strip() for cell in row if cell and cell.strip()]
            if cells:
                rows.append(" | ".join(cells))
        return "\n".join(rows)
