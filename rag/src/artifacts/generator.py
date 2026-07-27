from __future__ import annotations

import html
import json
from dataclasses import dataclass
from pathlib import Path

from bs4 import BeautifulSoup

from src.config import settings
from src.models import ParsedElement
from src.repositories import artifacts as artifact_repo
from src.storage.path import safe_filename


@dataclass
class Artifact:
    artifact_type: str
    content: str
    filename: str
    metadata: dict


def build_artifacts(
    *,
    attachment_id: str,
    title: str,
    filename: str,
    file_ext: str | None,
    elements: list[ParsedElement],
) -> list[Artifact]:
    text = "\n\n".join(el.text for el in elements if el.text.strip())
    html_content = _native_html_artifact(title=title, filename=filename, file_ext=file_ext, elements=elements)
    html_source = "native_html" if html_content else "parsed_elements"
    if not html_content:
        html_content = _html_document(title=title, filename=filename, file_ext=file_ext, elements=elements)
    return [
        Artifact(
            artifact_type="html",
            content=html_content,
            filename="preview.html",
            metadata={"source": html_source, "element_count": len(elements)},
        ),
        Artifact(
            artifact_type="text",
            content=text,
            filename="content.txt",
            metadata={"source": "parsed_elements", "element_count": len(elements)},
        ),
    ]


def _native_html_artifact(
    *,
    title: str,
    filename: str,
    file_ext: str | None,
    elements: list[ParsedElement],
) -> str | None:
    if (file_ext or "").lower() != "hwp":
        return None
    for element in elements:
        preview_html = _raw(element).get("preview_html")
        if preview_html:
            return _wrap_native_html(title=title, filename=filename, body_html=preview_html)
    return None


def _wrap_native_html(*, title: str, filename: str, body_html: str) -> str:
    native_styles, native_body = _native_html_parts(body_html)
    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(filename)}</title>
  <style>
    body {{
      margin: 0;
      background: #f5f7f8;
      color: #182026;
      font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }}
    main {{
      max-width: 1100px;
      margin: 0 auto;
      padding: 24px;
    }}
    header {{
      border-bottom: 1px solid #d9e0e4;
      margin-bottom: 18px;
      padding-bottom: 14px;
    }}
    h1 {{ font-size: 20px; margin: 0 0 6px; letter-spacing: 0; }}
    .meta {{ color: #5f6c73; font-size: 13px; }}
    .native {{
      background: #fff;
      border: 1px solid #d9e0e4;
      border-radius: 8px;
      padding: 16px;
      overflow-x: auto;
    }}
    table {{ border-collapse: collapse; }}
    td, th {{ border: 1px solid #d9e0e4; padding: 4px 6px; }}
  </style>
  {native_styles}
</head>
<body>
  <main>
    <header>
      <h1>{html.escape(filename)}</h1>
      <div class="meta">{html.escape(title)}</div>
    </header>
    <div class="native">{native_body}</div>
  </main>
</body>
</html>"""


def _native_html_parts(source: str) -> tuple[str, str]:
    soup = BeautifulSoup(source, "html.parser")
    styles = "\n".join(str(tag) for tag in soup.find_all("style"))
    body = soup.body.decode_contents() if soup.body else source
    return styles, body


async def save_artifacts(attachment_id: str, artifacts: list[Artifact]) -> None:
    root = settings.artifact_dir / safe_filename(attachment_id)
    root.mkdir(parents=True, exist_ok=True)
    for artifact in artifacts:
        path = root / artifact.filename
        path.write_text(artifact.content, encoding="utf-8")
        await artifact_repo.upsert_artifact(
            attachment_id,
            artifact.artifact_type,
            storage_path=str(path),
            content=None if artifact.artifact_type == "html" else artifact.content,
            metadata=artifact.metadata,
        )


def _html_document(
    *,
    title: str,
    filename: str,
    file_ext: str | None,
    elements: list[ParsedElement],
) -> str:
    ext = (file_ext or "").lower()
    if ext in {"xls", "xlsx", "xlxs"}:
        body = _spreadsheet_body(elements)
    elif ext in {"doc", "docx"}:
        body = _word_body(elements)
    elif ext in {"ppt", "pptx"}:
        body = _presentation_body(elements)
    elif ext == "zip":
        body = _zip_body(elements)
    else:
        body = "\n".join(_element_html(el) for el in elements if el.text.strip())
    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(filename)}</title>
  <style>
    body {{
      margin: 0;
      background: #f5f7f8;
      color: #182026;
      font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      line-height: 1.55;
    }}
    main {{
      max-width: 1120px;
      margin: 0 auto;
      padding: 24px;
    }}
    header {{
      border-bottom: 1px solid #d9e0e4;
      margin-bottom: 18px;
      padding-bottom: 14px;
    }}
    h1 {{
      font-size: 20px;
      margin: 0 0 6px;
      letter-spacing: 0;
    }}
    .meta {{
      color: #5f6c73;
      font-size: 13px;
    }}
    section {{
      background: #fff;
      border: 1px solid #d9e0e4;
      border-radius: 8px;
      padding: 14px 16px;
      margin: 12px 0;
      overflow-x: auto;
    }}
    .sheet, .zip-entry {{
      padding: 0;
    }}
    .sheet h2, .zip-entry h2 {{
      padding: 14px 16px 0;
    }}
    .sheet-meta, .entry-meta {{
      color: #5f6c73;
      font-size: 12px;
      padding: 0 16px 10px;
    }}
    .file-list {{
      margin: 0;
      padding: 0;
      list-style: none;
    }}
    .file-list li {{
      display: flex;
      justify-content: space-between;
      gap: 12px;
      border-top: 1px solid #d9e0e4;
      padding: 10px 16px;
    }}
    .file-list .name {{
      word-break: break-all;
      font-weight: 650;
    }}
    .file-list .count {{
      color: #5f6c73;
      white-space: nowrap;
    }}
    .slide {{
      min-height: 180px;
    }}
    .paragraph {{
      margin: 0 0 10px;
      white-space: pre-wrap;
    }}
    .heading {{
      font-weight: 800;
      font-size: 16px;
      margin: 10px 0;
    }}
    h2 {{
      font-size: 14px;
      margin: 0 0 10px;
      color: #0b6f77;
      letter-spacing: 0;
    }}
    pre {{
      margin: 0;
      white-space: pre-wrap;
      word-break: break-word;
      font-family: inherit;
    }}
    table {{
      border-collapse: collapse;
      width: 100%;
      font-size: 13px;
      background: #fff;
    }}
    td, th {{
      border: 1px solid #d9e0e4;
      padding: 6px 8px;
      vertical-align: top;
    }}
    tr:nth-child(even) td {{ background: #fbfcfd; }}
  </style>
</head>
<body>
  <main>
    <header>
      <h1>{html.escape(filename)}</h1>
      <div class="meta">{html.escape(title)} · {html.escape(file_ext or "unknown")}</div>
    </header>
    {body or '<section><pre>표시할 텍스트가 없습니다.</pre></section>'}
  </main>
</body>
</html>"""


def _spreadsheet_body(elements: list[ParsedElement]) -> str:
    sheets: dict[str, list[ParsedElement]] = {}
    for element in elements:
        if not element.text.strip():
            continue
        sheets.setdefault(element.sheet_name or "Sheet", []).append(element)
    parts = []
    for sheet, sheet_elements in sheets.items():
        tables = "\n".join(_table_html_from_element(element) for element in sheet_elements)
        parts.append(
            f'<section class="sheet"><h2>{html.escape(sheet)}</h2>'
            f'<div class="sheet-meta">{len(sheet_elements)} block(s)</div>{tables}</section>'
        )
    return "\n".join(parts)


def _word_body(elements: list[ParsedElement]) -> str:
    parts = []
    for element in elements:
        if not element.text.strip():
            continue
        if element.element_type == "table":
            heading = element.section_title or "표"
            parts.append(f"<section><h2>{html.escape(heading)}</h2>{_table_html_from_element(element)}</section>")
        elif element.element_type == "heading":
            parts.append(f'<section><div class="heading">{html.escape(element.text)}</div></section>')
        else:
            parts.append(f'<section><p class="paragraph">{html.escape(element.text)}</p></section>')
    return "\n".join(parts)


def _presentation_body(elements: list[ParsedElement]) -> str:
    parts = []
    for element in elements:
        if not element.text.strip():
            continue
        blocks = _raw(element).get("blocks")
        if blocks:
            content = "\n".join(_slide_block_html(block) for block in blocks)
        else:
            content = f"<pre>{html.escape(element.text)}</pre>"
        parts.append(f'<section class="slide"><h2>Slide {element.page_number or element.sort_order}</h2>{content}</section>')
    return "\n".join(parts)


def _zip_body(elements: list[ParsedElement]) -> str:
    entries: dict[str, list[ParsedElement]] = {}
    for element in elements:
        if not element.text.strip():
            continue
        entry = _raw(element).get("zip_entry")
        entries.setdefault(entry or element.section_title or "entry", []).append(element)
    items = []
    for entry, entry_elements in sorted(entries.items()):
        items.append(
            '<li>'
            f'<span class="name">{html.escape(entry)}</span>'
            f'<span class="count">{len(entry_elements)} element(s)</span>'
            '</li>'
        )
    return (
        '<section class="zip-entry">'
        '<h2>압축파일 내부 목록</h2>'
        f'<div class="entry-meta">{len(entries)} readable file(s)</div>'
        f'<ul class="file-list">{"".join(items)}</ul>'
        '</section>'
    )


def _slide_block_html(block: dict) -> str:
    if block.get("type") == "table":
        return _table_html_from_rows(block.get("rows") or [])
    return f'<p class="paragraph">{html.escape(block.get("text") or "")}</p>'


def _element_html(element: ParsedElement) -> str:
    heading = element.section_title or element.sheet_name
    if element.page_number:
        heading = f"{heading or 'page'} {element.page_number}"
    if element.element_type == "table" or _looks_like_table(element.text):
        content = _table_html_from_element(element)
    else:
        content = f"<pre>{html.escape(element.text)}</pre>"
    heading_html = f"<h2>{html.escape(heading)}</h2>" if heading else ""
    return f"<section>{heading_html}{content}</section>"


def _table_html_from_element(element: ParsedElement) -> str:
    rows = _raw(element).get("rows")
    if rows:
        return _table_html_from_rows(rows)
    return _table_html(element.text)


def _table_html_from_rows(rows: list) -> str:
    html_rows = []
    for row in rows:
        if not isinstance(row, list):
            continue
        cells = [html.escape(str(cell or "").strip()) for cell in row]
        if not any(cells):
            continue
        html_rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
    if not html_rows:
        return ""
    return "<table>" + "".join(html_rows) + "</table>"


def _raw(element: ParsedElement) -> dict:
    if isinstance(element.raw, dict):
        return element.raw
    if isinstance(element.raw, str):
        try:
            data = json.loads(element.raw)
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}
    return {}


def _looks_like_table(text: str) -> bool:
    lines = [line for line in text.splitlines() if line.strip()]
    return bool(lines) and sum("|" in line for line in lines) >= max(1, len(lines) // 2)


def _table_html(text: str) -> str:
    rows = []
    for line in text.splitlines():
        if not line.strip():
            continue
        cells = [html.escape(cell.strip()) for cell in line.split("|")]
        rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
    if not rows:
        return f"<pre>{html.escape(text)}</pre>"
    return "<table>" + "".join(rows) + "</table>"
