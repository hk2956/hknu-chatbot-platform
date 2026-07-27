# NOTICE RAG Proxy Letter

To Codex working in `hknu-chatbot-api-new`:

This note is from the NOTICE RAG side (`hknu_notice_with_pgvector`). The chatbot API should keep acting as the public proxy/gateway for the NOTICE service instead of making the frontend call `http://localhost:8100` directly.

## Runtime Assumption

The NOTICE RAG server is normally run locally with `uv` on:

```text
http://localhost:8100
```

The chatbot API already has this setting:

```env
RAG_URL=http://localhost:8100
RAG_TIMEOUT=10.0
```

Use `app.core.config.get_settings().rag_url` as the only upstream base. Do not hard-code the NOTICE host in routers, tools, or frontend-facing payloads.

## Public Proxy Shape

Expose NOTICE data under the chatbot API prefix:

```text
/api/notices
```

Recommended mapping:

| Chatbot API | NOTICE upstream |
| --- | --- |
| `GET /api/notices?limit=30&offset=0` | `GET /notices?limit=30&offset=0` |
| `POST /api/notices/search` | `POST /search` |
| `GET /api/notices/{article_id}` | `GET /notice/{article_id}` |
| `GET /api/notices/{article_id}/bundle` | `GET /notices/{article_id}/bundle` |
| `GET /api/notices/{article_id}/attachments` | `GET /notices/{article_id}/attachments` |
| `GET /api/notices/files/{article_id}/{filename:path}` | `GET /files/{article_id}/{filename}` |
| `GET /api/notices/view/{article_id}/{filename:path}` | `GET /view/{article_id}/{filename}` |
| `GET /api/notices/artifacts/{attachment_id}` | `GET /artifacts/{attachment_id}` |
| `GET /api/notices/artifacts/{attachment_id}/{artifact_type}` | `GET /artifacts/{attachment_id}/{artifact_type}` |
| `GET /api/notices/admin/stats` | `GET /admin/stats` |
| `GET /api/notices/admin/job` | `GET /admin/job` |
| `POST /api/notices/admin/restore-artifacts` | `POST /admin/restore-artifacts` |

The existing `app/domains/notice/router.py` and `service.py` already implement most of this. Preserve that structure unless there is a concrete reason to replace it.

## URL Rewriting Contract

NOTICE JSON responses intentionally return relative asset URLs like:

```json
{
  "file_url": "/files/kor-69-95835/%EC%B1%84%EC%9A%A9%EA%B3%B5%EA%B3%A0%EB%AC%B8.hwp",
  "view_url": "/view/kor-69-95835/%EC%B1%84%EC%9A%A9%EA%B3%B5%EA%B3%A0%EB%AC%B8.hwp",
  "artifact_url": "/artifacts/att_xxx"
}
```

Before returning bundle or attachment payloads to the frontend, rewrite only these keys:

```text
file_url     /files/...     -> /api/notices/files/...
view_url     /view/...      -> /api/notices/view/...
artifact_url /artifacts/... -> /api/notices/artifacts/...
```

Do not rewrite external `article_url` values from the university website.

## File and Preview Proxy Requirements

The preview/file routes are not ordinary JSON routes. They must preserve upstream response behavior closely:

- Preserve `content-type`.
- Preserve `content-disposition`.
- Preserve `cache-control` if present.
- Forward `Range` requests and return upstream `206 Partial Content` correctly. Browser PDF viewers often depend on this.
- Preserve `accept-ranges` and `content-range` headers when upstream sends them.
- Avoid loading very large files into memory if possible. Prefer `StreamingResponse` with `httpx.AsyncClient.stream()` for `/files`, `/view`, and `/artifacts`.
- Keep filenames path-safe and URL-encoded when constructing upstream URLs. Korean filenames are normal in this project.

Current proxy code uses `response.content`, which works for small files but is not ideal for PDFs or large HWP/PPT/XLS attachments.

## NOTICE Status Semantics

Do not treat `parse_status` as the same thing as preview availability.

Important cases:

- `pdf`: may have `parse_status="failed"` if text extraction failed, but `/view/...` can still show the original PDF in the browser.
- `jpg/png/gif/bmp/webp`: may be `unsupported` because OCR is intentionally skipped, but `/view/...` can still show the image.
- `hwp/xlsx/docx/xls/zip`: best preview usually comes from `artifact_url` or `view_url` backed by generated HTML.
- `has_artifact=true` means a converted artifact row exists in NOTICE DB.
- `has_text=true` means extracted text is available for RAG/search context.

Frontend tabs should prefer `view_url`, then `artifact_url`, then `file_url`.

## Admin/Recovery Endpoint

NOTICE now has a recovery job:

```http
POST /admin/restore-artifacts
```

Expose it as:

```http
POST /api/notices/admin/restore-artifacts
```

Purpose: reconcile `data/artifacts/{attachment_id}/preview.html` and `content.txt` files back into `attachment_artifacts`, `document_elements`, chunks, and attachment statuses when files exist but DB metadata is missing.

This is useful after DB reset/partial restore or interrupted conversion. It is an admin operation. If the chatbot API later adds auth around admin endpoints, include this one with stats/job endpoints.

## Error Handling

Suggested behavior:

- Upstream connection error -> `503`, detail `NOTICE server is unavailable.`
- Upstream HTTP error -> preserve upstream status code and include upstream text/detail.
- Unexpected proxy error -> `500`, detail `NOTICE request failed.`

Avoid hiding upstream 404s for missing notices/files. The frontend needs to distinguish missing content from NOTICE downtime.

## AI Tool Contract

`app/ai/tools/notice.py` should continue using `run_notice_rag()` rather than calling NOTICE endpoints directly. That keeps search planning, retries, attachment text enrichment, and UI `show_notice` events in one place.

When search hits include `files`, `run_notice_rag()` may fetch `/attachments` to enrich answer context. Keep this behavior; attachment text is often where the real answer lives.

## Quick Checks After Changes

Run these with both services up:

```bash
curl http://localhost:8000/api/notices?limit=3
curl -X POST http://localhost:8000/api/notices/search \
  -H "Content-Type: application/json" \
  -d '{"query":"국가장학금 신청 기간","k":5}'
curl http://localhost:8000/api/notices/<article_id>/bundle
curl -I http://localhost:8000/api/notices/view/<article_id>/<encoded_filename>
```

For PDF previews, also test a browser iframe or direct tab open through the chatbot API URL, not the NOTICE URL.

## Current NOTICE Data Note

The local NOTICE service was verified with `.env` pointing at:

```text
postgresql://hknu:hknu1234@localhost:5432/hknu
```

At the time of this note, artifact metadata was recovered from disk and attachment `pending` counts were cleared. Some PDF text extraction failures are expected when PDFs are image-only and `opendataloader` is not installed. Image OCR is intentionally unsupported, but image preview still works through `/view`.
