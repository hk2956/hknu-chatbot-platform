from __future__ import annotations

import hashlib
from pathlib import Path

import httpx

from src.config import settings
from src.storage.path import attachment_path


class DownloadValidationError(ValueError):
    pass


def _validate_download(content: bytes, content_type: str, filename: str) -> None:
    if not content:
        raise DownloadValidationError(f"empty attachment response: {filename}")

    prefix = content[:256].lstrip().lower()
    if "text/html" in content_type.lower() or prefix.startswith(
        (b"<!doctype html", b"<html", b"<br")
    ):
        raise DownloadValidationError(
            f"attachment endpoint returned HTML instead of a file: {filename}"
        )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


async def download_attachment(article_id: str, filename: str, url: str) -> tuple[Path, int, str]:
    path = attachment_path(settings.attachment_dir, article_id, filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        async with httpx.AsyncClient(follow_redirects=True, timeout=60) as client:
            response = await client.get(url)
            response.raise_for_status()
            content = response.content
            _validate_download(
                content,
                response.headers.get("content-type", ""),
                filename,
            )
            temporary_path = path.with_name(f".{path.name}.part")
            temporary_path.write_bytes(content)
            temporary_path.replace(path)
    return path, path.stat().st_size, sha256_file(path)
