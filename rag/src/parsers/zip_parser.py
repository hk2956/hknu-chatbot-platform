from __future__ import annotations

import tempfile
import zipfile
from pathlib import Path

from src.models import ParsedElement
from src.parsers.base import ParserError, UnsupportedFileType, get_parser
from src.storage.path import safe_filename


class ZipParser:
    name = "zip_recursive"
    source_type = "zip"

    _max_entry_size = 30 * 1024 * 1024
    _skipped_exts = {
        "jpg",
        "jpeg",
        "png",
        "gif",
        "bmp",
        "webp",
        "tif",
        "tiff",
        "exe",
        "dll",
        "so",
        "bin",
    }

    async def parse(self, path: Path) -> list[ParsedElement]:
        if not zipfile.is_zipfile(path):
            raise ParserError("not a valid zip file")

        elements: list[ParsedElement] = []
        with zipfile.ZipFile(path) as archive, tempfile.TemporaryDirectory() as tmpdir:
            for order, info in enumerate(archive.infolist()):
                if info.is_dir() or info.file_size == 0:
                    continue
                if info.file_size > self._max_entry_size:
                    continue
                name = self._decoded_name(info.filename)
                ext = Path(name).suffix.lower().lstrip(".")
                if not ext or ext in self._skipped_exts:
                    continue
                target = Path(tmpdir) / safe_filename(Path(name).name)
                target.write_bytes(archive.read(info))
                try:
                    parser = get_parser(ext)
                    parsed = await parser.parse(target)
                except UnsupportedFileType:
                    continue
                except Exception:
                    continue
                for idx, element in enumerate(parsed):
                    element.source_type = element.source_type or ext
                    element.raw = {**element.raw, "zip_entry": name, "zip_parser": self.name}
                    element.sort_order = order * 1000 + idx
                    if not element.section_title:
                        element.section_title = name
                    elements.append(element)

        if not elements:
            raise ParserError("zip parser found no readable text entries")
        return elements

    def _decoded_name(self, name: str) -> str:
        try:
            return name.encode("cp437").decode("cp949")
        except UnicodeError:
            return name
