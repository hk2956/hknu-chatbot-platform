from __future__ import annotations

import re
from pathlib import Path

from src.models import ParsedElement
from src.parsers.base import ParserError


class PdfOpenDataLoaderParser:
    name = "opendataloader_pdf"
    source_type = "pdf"

    async def parse(self, path: Path) -> list[ParsedElement]:
        opendataloader_error: Exception | None = None
        try:
            from opendataloader import OpenDataLoader  # type: ignore
        except Exception as exc:
            opendataloader_error = exc
        else:
            try:
                loader = OpenDataLoader(str(path))
                docs = loader.load()
                elements = self._elements_from_opendataloader(docs)
                if elements:
                    return elements
            except Exception as exc:
                opendataloader_error = exc

        try:
            return self._parse_with_pypdf(path)
        except Exception as exc:
            detail = f"pypdf fallback failed: {exc}"
            if opendataloader_error:
                detail = f"OpenDataLoader unavailable/failed: {opendataloader_error}; {detail}"
            raise ParserError(detail) from exc

    def _elements_from_opendataloader(self, docs) -> list[ParsedElement]:
        elements: list[ParsedElement] = []
        for idx, doc in enumerate(docs):
            text = getattr(doc, "text", None) or getattr(doc, "page_content", "")
            metadata = getattr(doc, "metadata", {}) or {}
            if not text or not text.strip():
                continue
            elements.append(
                ParsedElement(
                    source_type="pdf",
                    element_type=metadata.get("type") or metadata.get("element_type") or "text_block",
                    page_number=metadata.get("page") or metadata.get("page_number"),
                    bbox=metadata.get("bbox"),
                    section_title=metadata.get("section_title"),
                    text=text.strip(),
                    raw=metadata,
                    sort_order=idx,
                )
            )
        return elements

    def _parse_with_pypdf(self, path: Path) -> list[ParsedElement]:
        try:
            from pypdf import PdfReader
        except Exception as exc:
            raise ParserError("pypdf is not installed") from exc

        reader = PdfReader(str(path))
        elements: list[ParsedElement] = []
        for idx, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if not text or not self._meaningful_text(text):
                continue
            elements.append(
                ParsedElement(
                    source_type="pdf",
                    element_type="page_text",
                    page_number=idx,
                    text=text.strip(),
                    sort_order=idx,
                    raw={"parser": "pypdf"},
                )
            )
        if not elements:
            raise ParserError("PDF text extraction returned no text elements")
        return elements

    def _meaningful_text(self, text: str) -> bool:
        compact = re.sub(r"\s+", "", text)
        if len(compact) < 8:
            return False
        alnum = re.sub(r"[^0-9A-Za-z가-힣]", "", compact)
        if len(alnum) < 4:
            return False
        return not re.fullmatch(r"[0-9.·ㆍ\-_/]+", compact)
