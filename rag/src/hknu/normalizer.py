from __future__ import annotations

import hashlib
import mimetypes
import re
from datetime import datetime
from urllib.parse import unquote, urlparse


def clean_text(value: str | None) -> str:
    if not value:
        return ""
    value = value.replace("\x00", " ")
    value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", " ", value)
    value = re.sub(r"[ \t\r\f\v]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    match = re.search(r"(20\d{2})[.\-/년 ]+(\d{1,2})[.\-/월 ]+(\d{1,2})", value)
    if not match:
        return None
    year, month, day = map(int, match.groups())
    return datetime(year, month, day)


def article_id_from_url(board_id: str, url: str) -> str:
    parsed = urlparse(url)
    match = re.search(r"/bbs/([^/]+)/([^/]+)/([^/]+)/artclView\.do", parsed.path)
    if match:
        site, board_no, article_no = match.groups()
        return f"{site}-{board_no}-{article_no}"
    digest = hashlib.sha1(url.encode()).hexdigest()[:16]
    return f"{board_id}-{digest}"


def attachment_id(article_id: str, filename: str, url: str | None = None) -> str:
    key = f"{article_id}:{filename}:{url or ''}"
    return "att_" + hashlib.sha1(key.encode()).hexdigest()


def filename_from_url_or_text(url: str, text: str | None) -> str:
    text = clean_text(text)
    if text and text.lower() not in {"첨부", "다운로드", "download"}:
        return text
    path_name = unquote(urlparse(url).path.rsplit("/", 1)[-1])
    return path_name or "attachment"


def file_ext(filename: str) -> str | None:
    if "." not in filename:
        return None
    return filename.rsplit(".", 1)[-1].lower()


def content_type_for(filename: str) -> str | None:
    return mimetypes.guess_type(filename)[0]
