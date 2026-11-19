from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup, Tag

from src.config import settings
from src.hknu.boards import Board
from src.hknu.normalizer import (
    article_id_from_url,
    attachment_id,
    clean_text,
    content_type_for,
    file_ext,
    filename_from_url_or_text,
    parse_date,
)
from src.models import Attachment, Notice


@dataclass
class CrawledNotice:
    notice: Notice
    attachments: list[Attachment] = field(default_factory=list)


class HKNUCrawler:
    _FETCH_ATTEMPTS = 3

    def __init__(self, board: Board) -> None:
        self.board = board

    async def crawl(self, days: int | None = None, max_pages: int | None = None) -> list[CrawledNotice]:
        max_pages = max_pages or settings.crawl_pages
        cutoff = datetime.now() - timedelta(days=days or settings.crawl_days)
        notices: list[CrawledNotice] = []
        seen_urls: set[str] = set()
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=settings.crawl_timeout,
            headers={"User-Agent": settings.crawl_user_agent},
        ) as client:
            for page in range(max_pages):
                list_html = await self._fetch_list(client, page)
                # Pinned notices repeat on every page; judge each page only by
                # rows not seen yet. No new rows means we ran past the last page.
                summaries = [
                    item for item in self._parse_list(list_html)
                    if item.article_url not in seen_urls
                ]
                if not summaries:
                    break
                seen_urls.update(item.article_url for item in summaries)
                # Pinned notices can be years old while the same page still has
                # recent regular notices. Only stop after an entire dated page
                # is older than the requested range.
                dated_summaries = [item for item in summaries if item.published_at]
                page_is_before_cutoff = bool(dated_summaries) and all(
                    item.published_at < cutoff for item in dated_summaries
                )
                recent_summaries = [
                    summary
                    for summary in summaries
                    if not summary.published_at or summary.published_at >= cutoff
                ]
                details = await asyncio.gather(
                    *(self._fetch_detail(client, summary) for summary in recent_summaries)
                )
                notices.extend(detail for detail in details if detail is not None)
                if page_is_before_cutoff:
                    break
        return notices

    async def _fetch_detail(
        self, client: httpx.AsyncClient, summary: Notice
    ) -> CrawledNotice | None:
        try:
            detail_html = await self._fetch(client, summary.article_url)
        except httpx.HTTPError:
            # The public site intermittently closes large chunked responses.
            # A single unavailable detail page must not discard a whole board.
            return None
        return self._parse_detail(summary, detail_html)

    async def _fetch_list(self, client: httpx.AsyncClient, page: int) -> str:
        params = {
            # The HKNU board ignores article.offset; only the 1-based "page" param paginates.
            "page": page + 1,
        }
        return await self._get_text(client, self.board.url, params=params)

    async def _fetch(self, client: httpx.AsyncClient, url: str) -> str:
        return await self._get_text(client, url)

    async def _get_text(
        self,
        client: httpx.AsyncClient,
        url: str,
        *,
        params: dict[str, int] | None = None,
    ) -> str:
        last_error: httpx.HTTPError | None = None
        for attempt in range(self._FETCH_ATTEMPTS):
            try:
                response = await client.get(url, params=params)
                response.raise_for_status()
                return response.text
            except httpx.HTTPError as exc:
                last_error = exc
                if attempt + 1 < self._FETCH_ATTEMPTS:
                    await asyncio.sleep(attempt + 1)
        assert last_error is not None
        raise last_error

    def _parse_list(self, html: str) -> list[Notice]:
        soup = BeautifulSoup(html, "html.parser")
        rows: list[Notice] = []
        seen: set[str] = set()
        for link in soup.select("a[href*='artclView.do']"):
            href = link.get("href")
            if not href:
                continue
            article_url = urljoin(self.board.url, href)
            if article_url in seen:
                continue
            seen.add(article_url)
            title = clean_text(link.get_text(" ", strip=True))
            container = link.find_parent("tr") or link.find_parent("li") or link.parent
            texts = self._container_texts(container)
            published_at = self._first_date(texts)
            author = self._guess_author(texts, title)
            rows.append(
                Notice(
                    article_id=article_id_from_url(self.board.board_id, article_url),
                    board_id=self.board.board_id,
                    board_label=self.board.label,
                    title=title,
                    article_url=article_url,
                    source_url=self.board.url,
                    author=author,
                    department=author,
                    published_at=published_at,
                )
            )
        return rows

    def _parse_detail(self, summary: Notice, html: str) -> CrawledNotice:
        soup = BeautifulSoup(html, "html.parser")
        title = self._detail_title(soup) or summary.title
        content = self._detail_content(soup)
        author, published_at = self._detail_meta(soup, summary.author, summary.published_at)
        notice = Notice(
            article_id=summary.article_id,
            board_id=summary.board_id,
            board_label=summary.board_label,
            title=title,
            content=content,
            department=author,
            author=author,
            published_at=published_at,
            article_url=summary.article_url,
            source_url=summary.source_url,
        )
        attachments = self._attachments(soup, notice.article_id)
        return CrawledNotice(notice=notice, attachments=attachments)

    def _container_texts(self, container) -> list[str]:
        if not container:
            return []
        if isinstance(container, Tag):
            cells = container.find_all(["td", "th"])
            if cells:
                return [clean_text(cell.get_text(" ", strip=True)) for cell in cells]
            return [clean_text(container.get_text(" ", strip=True))]
        return []

    def _first_date(self, texts: list[str]) -> datetime | None:
        for text in texts:
            parsed = parse_date(text)
            if parsed:
                return parsed
        return None

    def _guess_author(self, texts: list[str], title: str) -> str | None:
        for text in texts:
            if not text or text == title or parse_date(text):
                continue
            if text.isdigit() or text in {"첨부", "새글"}:
                continue
            return text
        return None

    def _detail_title(self, soup: BeautifulSoup) -> str | None:
        selectors = [
            ".viewTitle",
            ".view-title",
            ".board-view-title",
            ".artcl_viewTitle",
            "h4",
            "h3",
        ]
        for selector in selectors:
            node = soup.select_one(selector)
            text = clean_text(node.get_text(" ", strip=True) if node else "")
            if text and "공지사항" not in text:
                return text
        return None

    def _detail_content(self, soup: BeautifulSoup) -> str:
        for node in soup(["script", "style", "nav", "header", "footer"]):
            node.decompose()
        selectors = [
            ".viewContent",
            ".view-content",
            ".board-view-content",
            ".artclView",
            ".bbs_view_content",
            ".fr-view",
            "#jwxe_main_content",
            "article",
        ]
        for selector in selectors:
            node = soup.select_one(selector)
            text = clean_text(node.get_text("\n", strip=True) if node else "")
            if len(text) > 30:
                return text
        return clean_text(soup.get_text("\n", strip=True))

    def _detail_meta(
        self,
        soup: BeautifulSoup,
        fallback_author: str | None,
        fallback_date: datetime | None,
    ) -> tuple[str | None, datetime | None]:
        text = clean_text(soup.get_text(" ", strip=True))
        published_at = parse_date(text) or fallback_date
        author = fallback_author
        for label in ("작성자", "부서", "담당부서"):
            idx = text.find(label)
            if idx >= 0:
                snippet = text[idx + len(label) : idx + len(label) + 40]
                candidate = clean_text(snippet.split("작성일")[0].split("등록일")[0])
                if candidate:
                    author = candidate
                    break
        return author, published_at

    def _attachments(self, soup: BeautifulSoup, article_id: str) -> list[Attachment]:
        attachments: list[Attachment] = []
        seen: set[str] = set()
        for link in soup.select("a[href*='download.do'], a[href*='Download.do']"):
            href = link.get("href")
            if not href:
                continue
            original_url = urljoin(self.board.url, href)
            if original_url in seen:
                continue
            seen.add(original_url)
            filename = filename_from_url_or_text(original_url, link.get_text(" ", strip=True))
            ext = file_ext(filename)
            attachments.append(
                Attachment(
                    attachment_id=attachment_id(article_id, filename, original_url),
                    article_id=article_id,
                    filename=filename,
                    original_url=original_url,
                    file_ext=ext,
                    content_type=content_type_for(filename),
                )
            )
        return attachments
