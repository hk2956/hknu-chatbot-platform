# app/domains/academic_calendar/crawler.py

import asyncio
import re
from dataclasses import dataclass
from datetime import date

import httpx
from bs4 import BeautifulSoup


SOURCES = {
    "undergraduate": {
        "page_url": "https://hknu.ac.kr/kor/646/subview.do",
        "site_id": "kor",
        "fnct_no": "5",
    },
    "graduate": {
        "page_url": "https://hknu.ac.kr/hkgra/1138/subview.do",
        "site_id": "hkgra",
        "fnct_no": "9",
    },
}

DATE_RANGE_RE = re.compile(
    r"(\d{2})\.(\d{2})\s*\([^)]+\)\s*~\s*(\d{2})[-.](\d{2})\s*\([^)]+\)"
)

DATE_SINGLE_RE = re.compile(
    r"(\d{2})\.(\d{2})\s*\([^)]+\)"
)


@dataclass
class AcademicEvent:
    calendar_type: str
    from_date: date
    to_date: date
    comment: str


def clean_text(text: str) -> str:
    return " ".join(text.split())


def get_year_schdul_url(calendar_type: str) -> str:
    source = SOURCES[calendar_type]
    return (
        f"https://hknu.ac.kr/schdulmanage/"
        f"{source['site_id']}/{source['fnct_no']}/yearSchdul"
    )


def parse_date_text(date_text: str, year: int) -> tuple[date, date]:
    date_text = clean_text(date_text)

    range_match = DATE_RANGE_RE.search(date_text)
    if range_match:
        start_month = int(range_match.group(1))
        start_day = int(range_match.group(2))
        end_month = int(range_match.group(3))
        end_day = int(range_match.group(4))

        start_year = year
        end_year = year + 1 if end_month < start_month else year

        return (
            date(start_year, start_month, start_day),
            date(end_year, end_month, end_day),
        )

    single_match = DATE_SINGLE_RE.search(date_text)
    if single_match:
        month = int(single_match.group(1))
        day = int(single_match.group(2))
        target = date(year, month, day)
        return target, target

    raise ValueError(f"날짜 파싱 실패: {date_text}")


def extract_year_from_html(html: str, fallback_year: int | None = None) -> int:
    soup = BeautifulSoup(html, "html.parser")

    year_input = soup.select_one("#year")
    if year_input is not None and year_input.get("value"):
        return int(year_input["value"])

    if fallback_year is not None:
        return fallback_year

    raise ValueError("학년도 year 값을 찾지 못했습니다.")


def parse_calendar_html(
    html: str,
    calendar_type: str,
    fallback_year: int | None = None,
) -> list[AcademicEvent]:
    soup = BeautifulSoup(html, "html.parser")

    # 전체 페이지면 #schdulWrap 내부에 있고,
    # AJAX 응답이면 fragment만 올 수 있으므로 soup 자체를 fallback으로 사용.
    wrap = soup.select_one("#schdulWrap") or soup

    year_input = wrap.select_one("#year")
    if year_input is not None and year_input.get("value"):
        year = int(year_input["value"])
    elif fallback_year is not None:
        year = fallback_year
    else:
        raise ValueError("학년도 year 값을 찾지 못했습니다.")

    events: list[AcademicEvent] = []

    for box in wrap.select(".list-box"):
        date_el = box.select_one(".list-date")
        comment_el = box.select_one(".list-content")

        if date_el is None or comment_el is None:
            continue

        date_text = clean_text(date_el.get_text(" ", strip=True))
        comment = clean_text(comment_el.get_text(" ", strip=True))

        if not date_text or not comment:
            continue

        try:
            from_date, to_date = parse_date_text(date_text, year)
        except ValueError as e:
            print(f"[ACADEMIC_CRAWLER_WARN] {calendar_type} {year} | {e}")
            continue

        events.append(
            AcademicEvent(
                calendar_type=calendar_type,
                from_date=from_date,
                to_date=to_date,
                comment=comment,
            )
        )

    return events


async def fetch_current_page_html(calendar_type: str) -> str:
    if calendar_type not in SOURCES:
        raise ValueError(f"지원하지 않는 calendar_type입니다: {calendar_type}")

    source = SOURCES[calendar_type]

    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
        response = await client.get(source["page_url"])
        response.raise_for_status()
        return response.text


async def fetch_calendar_year_html(calendar_type: str, year: int) -> str:
    if calendar_type not in SOURCES:
        raise ValueError(f"지원하지 않는 calendar_type입니다: {calendar_type}")

    source = SOURCES[calendar_type]
    url = get_year_schdul_url(calendar_type)

    headers = {
        "Referer": source["page_url"],
        "X-Requested-With": "XMLHttpRequest",
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0 Safari/537.36"
        ),
    }

    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
        response = await client.post(
            url,
            data={
                "kind": "",
                "year": str(year),
            },
            headers=headers,
        )
        response.raise_for_status()
        return response.text


async def get_base_year(calendar_type: str) -> int:
    html = await fetch_current_page_html(calendar_type)
    return extract_year_from_html(html)


async def crawl_calendar_year(calendar_type: str, year: int) -> list[AcademicEvent]:
    html = await fetch_calendar_year_html(calendar_type, year)

    return parse_calendar_html(
        html=html,
        calendar_type=calendar_type,
        fallback_year=year,
    )


async def crawl_calendar_years(
    calendar_type: str,
    years: list[int],
) -> list[AcademicEvent]:
    events: list[AcademicEvent] = []

    for year in years:
        year_events = await crawl_calendar_year(calendar_type, year)
        events.extend(year_events)

    return events


async def crawl_calendar(calendar_type: str) -> list[AcademicEvent]:
    """
    기존 호환용 함수.
    현재 페이지 기준 연도 1개만 수집한다.
    """
    base_year = await get_base_year(calendar_type)
    return await crawl_calendar_year(calendar_type, base_year)


async def crawl_all_calendars() -> list[AcademicEvent]:
    """
    학부/대학원 각각 현재 페이지 기준 연도 -1, 현재 연도, +1을 수집한다.
    """
    all_events: list[AcademicEvent] = []

    for calendar_type in SOURCES:
        base_year = await get_base_year(calendar_type)
        years = [base_year - 1, base_year, base_year + 1]

        events = await crawl_calendar_years(calendar_type, years)
        all_events.extend(events)

    return all_events


async def main():
    events = await crawl_all_calendars()

    print(f"총 {len(events)}건 수집")

    counts: dict[str, int] = {}
    for event in events:
        key = f"{event.calendar_type}:{event.from_date.year}"
        counts[key] = counts.get(key, 0) + 1

    for key, count in sorted(counts.items()):
        print(f"{key} = {count}건")

    print("-" * 60)

    for event in events[:20]:
        print(
            f"[{event.calendar_type}] "
            f"{event.from_date} ~ {event.to_date} | "
            f"{event.comment}"
        )


if __name__ == "__main__":
    asyncio.run(main())