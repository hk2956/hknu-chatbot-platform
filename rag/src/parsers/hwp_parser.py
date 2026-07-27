from __future__ import annotations

import base64
import mimetypes
import subprocess
import tempfile
import zipfile
from html import unescape
from pathlib import Path
from xml.etree import ElementTree

from bs4 import BeautifulSoup

from src.models import ParsedElement
from src.parsers.base import ParserError, UnsupportedFileType


class HwpParser:
    name = "hwp_fallback"
    _max_inline_image_bytes = 15 * 1024 * 1024

    def __init__(self, ext: str) -> None:
        self.source_type = ext.lower().lstrip(".")

    async def parse(self, path: Path) -> list[ParsedElement]:
        if self.source_type == "hwpx":
            return self._parse_hwpx(path)
        return self._parse_hwp(path)

    def _parse_hwpx(self, path: Path) -> list[ParsedElement]:
        if not zipfile.is_zipfile(path):
            raise ParserError("HWPX is not a valid zip container")
        elements: list[ParsedElement] = []
        with zipfile.ZipFile(path) as archive:
            names = [
                name
                for name in archive.namelist()
                if name.lower().endswith(".xml") and ("contents/" in name.lower() or "section" in name.lower())
            ]
            for idx, name in enumerate(sorted(names)):
                data = archive.read(name)
                text = self._xml_text(data)
                if text:
                    elements.append(
                        ParsedElement(
                            source_type="hwpx",
                            element_type="section",
                            text=text,
                            raw={"entry": name, "parser": "hwpx_zip_xml"},
                            sort_order=idx,
                        )
                    )
        if not elements:
            raise ParserError("HWPX parser returned no text")
        return elements

    def _parse_hwp(self, path: Path) -> list[ParsedElement]:
        errors: list[str] = []
        text = self._hwp5txt(path, errors)
        parser = "hwp5txt"
        html_content = self._hwp5html_content(path, errors)
        if not text:
            text = self._html_text_from_string(html_content) if html_content else ""
            parser = "hwp5html"
        if not text:
            detail = "; ".join(errors) or "pyhwp returned no text"
            raise UnsupportedFileType(f"binary HWP parsing failed: {detail}")
        return [
            ParsedElement(
                source_type="hwp",
                element_type="text",
                text=text,
                raw={"parser": parser, "preview_html": html_content},
                sort_order=0,
            )
        ]

    def _hwp5txt(self, path: Path, errors: list[str]) -> str:
        try:
            completed = subprocess.run(
                ["hwp5txt", str(path)],
                check=True,
                capture_output=True,
                text=True,
                timeout=60,
            )
        except FileNotFoundError as exc:
            errors.append(f"hwp5txt not installed: {exc}")
            return ""
        except Exception as exc:
            errors.append(f"hwp5txt failed: {exc}")
            return ""

        text = completed.stdout.strip()
        if not text and completed.stderr:
            errors.append(f"hwp5txt stderr: {completed.stderr.strip()[:300]}")
        return text

    def _hwp5html_content(self, path: Path, errors: list[str]) -> str:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                completed = subprocess.run(
                    ["hwp5html", "--output", tmp, str(path)],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=90,
                )
                for name in ("index.xhtml", "index.html"):
                    html_path = Path(tmp) / name
                    if html_path.exists():
                        html_content = html_path.read_text(encoding="utf-8", errors="ignore")
                        return self._inline_html_images(html_content, Path(tmp))
                errors.append("hwp5html produced no index.xhtml/index.html")
                if completed.stderr:
                    errors.append(f"hwp5html stderr: {completed.stderr.strip()[:300]}")
        except FileNotFoundError as exc:
            errors.append(f"hwp5html not installed: {exc}")
        except Exception as exc:
            errors.append(f"hwp5html failed: {exc}")
        return ""

    def _inline_html_images(self, html_content: str, base_dir: Path) -> str:
        soup = BeautifulSoup(html_content, "html.parser")
        inlined_bytes = 0
        for img in soup.find_all("img"):
            src = img.get("src")
            if not src or src.startswith(("data:", "http://", "https://")):
                continue
            image_path = (base_dir / src).resolve()
            try:
                image_path.relative_to(base_dir.resolve())
            except ValueError:
                continue
            if not image_path.exists() or not image_path.is_file():
                continue
            size = image_path.stat().st_size
            if inlined_bytes + size > self._max_inline_image_bytes:
                continue
            mime = mimetypes.guess_type(image_path.name)[0] or "application/octet-stream"
            data = base64.b64encode(image_path.read_bytes()).decode("ascii")
            img["src"] = f"data:{mime};base64,{data}"
            inlined_bytes += size
        return str(soup)

    def _html_text_from_string(self, html_content: str) -> str:
        soup = BeautifulSoup(html_content, "html.parser")
        for tag in soup(["script", "style", "title"]):
            tag.extract()
        return " ".join(
            part.strip()
            for part in soup.get_text(" ", strip=True).split()
            if part.strip()
        )

    def _xml_text(self, data: bytes) -> str:
        try:
            root = ElementTree.fromstring(data)
        except ElementTree.ParseError:
            return ""
        parts = []
        for node in root.iter():
            if node.text and node.text.strip():
                parts.append(node.text.strip())
        return unescape("\n".join(parts)).strip()
