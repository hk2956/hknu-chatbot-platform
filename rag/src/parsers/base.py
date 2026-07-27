from __future__ import annotations

from pathlib import Path
from typing import Protocol

from src.models import ParsedElement


class ParserError(Exception):
    pass


class UnsupportedFileType(ParserError):
    pass


class DocumentParser(Protocol):
    name: str
    source_type: str

    async def parse(self, path: Path) -> list[ParsedElement]:
        ...


def get_parser(file_ext: str) -> DocumentParser:
    ext = file_ext.lower().lstrip(".")
    if ext == "pdf":
        from src.parsers.pdf_opendataloader import PdfOpenDataLoaderParser

        return PdfOpenDataLoaderParser()
    if ext in {"docx", "doc"}:
        from src.parsers.docx_parser import DocxParser

        return DocxParser(ext)
    if ext in {"pptx", "ppt"}:
        from src.parsers.pptx_parser import PptxParser

        return PptxParser(ext)
    if ext in {"xlsx", "xls", "xlxs"}:
        from src.parsers.xlsx_parser import XlsxParser

        return XlsxParser(ext)
    if ext in {"hwp", "hwpx"}:
        from src.parsers.hwp_parser import HwpParser

        return HwpParser(ext)
    if ext in {"zip"}:
        from src.parsers.zip_parser import ZipParser

        return ZipParser()
    if ext in {"txt", "csv", "tsv", "md", "markdown", "html", "htm", "xml", "json"}:
        from src.parsers.text_parser import TextParser

        return TextParser(ext)
    if ext in {"jpg", "jpeg", "png", "gif", "bmp", "webp", "tif", "tiff"}:
        from src.parsers.image_ocr import ImageParser

        return ImageParser(ext)
    raise UnsupportedFileType(f"unsupported file type: {file_ext}")
