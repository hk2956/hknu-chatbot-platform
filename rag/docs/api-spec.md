# HKNU Notice RAG API 명세

기본 주소는 로컬 기준 `http://localhost:8100`입니다. 모든 JSON API는 별도 인증 없이 호출합니다.

## Health

```http
GET /health
```

```json
{ "ok": true }
```

## 검색

```http
POST /search
Content-Type: application/json
```

요청:

```json
{
  "query": "국가장학금 신청 기간",
  "k": 5
}
```

- `query`: 검색어
- `k`: 반환 개수, `1-20`

응답:

```json
{
  "hits": [
    {
      "article_id": "kor-69-95622",
      "title": "공지 제목",
      "score": 0.8123,
      "date": "2026-06-10",
      "source": "pdf",
      "matched_file": "첨부파일.pdf",
      "chunk_id": "chunk_xxx",
      "page_number": 1,
      "bbox": null,
      "has_text": true,
      "url": "https://www.hknu.ac.kr/...",
      "files": ["첨부파일.pdf"]
    }
  ],
  "context": "[1] 공지 제목 (2026-06-10)\n\n검색에 사용한 본문 일부..."
}
```

## 공지

### 공지 단건

```http
GET /notice/{article_id}
GET /v1/notice/{article_id}
```

응답은 `notices` 테이블의 공지 row입니다.

```json
{
  "article_id": "kor-69-95622",
  "board_id": "kor-69",
  "board_label": "한경공지",
  "title": "공지 제목",
  "content": "추출 본문 텍스트",
  "published_at": "2026-06-10T00:00:00",
  "article_url": "https://www.hknu.ac.kr/..."
}
```

### 공지 목록

```http
GET /notices?limit=20&offset=0
```

- `limit`: `1-100`, 기본 30
- `offset`: 기본 0

```json
{
  "notices": [
    {
      "article_id": "kor-69-95622",
      "board_id": "kor-69",
      "board_label": "한경공지",
      "title": "공지 제목",
      "published_at": "2026-06-10T00:00:00",
      "article_url": "https://www.hknu.ac.kr/...",
      "html_chunk_status": "done",
      "embedding_status": "done"
    }
  ],
  "limit": 20,
  "offset": 0
}
```

### 공지 번들

```http
GET /notices/{article_id}/bundle
```

공지 원문 링크, 첨부파일 목록, 탭 구성을 한 번에 반환합니다. 공지 본문은 원문 페이지를 기준으로 보고, `content_text`는 검색/RAG 확인용 보조 텍스트로 취급합니다.

```json
{
  "notice": {
    "article_id": "kor-69-95622",
    "title": "공지 제목",
    "content": "추출 본문 텍스트",
    "board_label": "한경공지",
    "published_at": "2026-06-10T00:00:00",
    "article_url": "https://www.hknu.ac.kr/..."
  },
  "attachments": [
    {
      "attachment_id": "att_xxx",
      "filename": "첨부파일.hwp",
      "file_ext": "hwp",
      "has_text": true,
      "has_artifact": true,
      "text": "첨부파일에서 추출한 텍스트",
      "parse_status": "parsed",
      "download_status": "done",
      "error_message": null,
      "file_url": "/files/kor-69-95622/%EC%B2%A8%EB%B6%80%ED%8C%8C%EC%9D%BC.hwp",
      "view_url": "/view/kor-69-95622/%EC%B2%A8%EB%B6%80%ED%8C%8C%EC%9D%BC.hwp",
      "artifact_url": "/artifacts/att_xxx"
    }
  ],
  "tabs": [
    {
      "id": "notice",
      "type": "notice",
      "label": "공지",
      "title": "공지 제목",
      "article_url": "https://www.hknu.ac.kr/...",
      "primary_url": "https://www.hknu.ac.kr/...",
      "content_text": "추출 본문 텍스트",
      "view_url": null
    },
    {
      "id": "att_xxx",
      "type": "attachment",
      "label": "첨부파일 1",
      "title": "첨부파일.hwp",
      "file_ext": "hwp",
      "parse_status": "parsed",
      "download_status": "done",
      "view_url": "/view/kor-69-95622/%EC%B2%A8%EB%B6%80%ED%8C%8C%EC%9D%BC.hwp",
      "artifact_url": "/artifacts/att_xxx",
      "file_url": "/files/kor-69-95622/%EC%B2%A8%EB%B6%80%ED%8C%8C%EC%9D%BC.hwp",
      "has_artifact": true
    }
  ]
}
```

### 첨부파일 목록

```http
GET /notices/{article_id}/attachments
```

응답:

```json
{
  "attachments": [
    {
      "attachment_id": "att_xxx",
      "filename": "첨부파일.pdf",
      "file_ext": "pdf",
      "has_text": true,
      "has_artifact": true,
      "parse_status": "parsed",
      "download_status": "done",
      "file_url": "/files/{article_id}/{filename}",
      "view_url": "/view/{article_id}/{filename}",
      "artifact_url": "/artifacts/{attachment_id}"
    }
  ]
}
```

## 파일과 미리보기

### 원본 파일

```http
GET /files/{article_id}/{filename}
```

로컬에 저장된 첨부파일을 `inline` 방식으로 반환합니다. 파일이 없으면 `404`.

### 통합 미리보기

```http
GET /view/{article_id}/{filename}
```

파일 타입에 따라 브라우저 미리보기 또는 변환 HTML을 반환합니다.

- `pdf`: PDF iframe wrapper
- `jpg/jpeg/png/gif/bmp/webp`: 이미지 preview HTML
- 변환 artifact가 있는 문서: HTML artifact
- 미리보기 불가: 안내 HTML

다운로드를 강제하지 않습니다.

### 변환 artifact

```http
GET /artifacts/{attachment_id}
GET /artifacts/{attachment_id}/{artifact_type}
```

- 기본 `artifact_type`: `html`
- `html`이면 `HTMLResponse`
- 그 외 타입은 문자열 content 반환

## 관리자 작업 API

관리자 API는 인증 없이 제공됩니다. 운영에서는 네트워크 접근 제어나 별도 gateway 인증을 권장합니다.

### 작업 시작

```http
POST /admin/crawl
POST /admin/embed-notices
POST /admin/reembed-all
POST /admin/extract/{file_type}?force=false
POST /admin/embed/{file_type}
POST /admin/artifacts/{file_type}
```

`file_type` 예시:

```text
pdf, hwp, hwpx, xls, xlsx, excel, doc, docx, word, ppt, pptx, presentation, zip, text, image, office
```

응답:

```json
{
  "ok": true,
  "job_id": "job_xxx",
  "name": "artifacts_zip",
  "status": "running"
}
```

이미 실행 중인 작업이 있으면:

```json
{
  "ok": false,
  "message": "job already running",
  "job": {
    "running": true,
    "name": "embed_pdf",
    "total": 100,
    "done": 12,
    "message": "embedding pdf"
  }
}
```

### 현재 작업 상태

```http
GET /admin/job
GET /admin/progress
```

```json
{
  "running": true,
  "job_id": "job_xxx",
  "name": "embed_pdf",
  "target_type": "pdf",
  "status": "running",
  "total": 100,
  "done": 12,
  "message": "embedding pdf",
  "stop_requested": false,
  "error": null,
  "result": null,
  "elapsed_seconds": 14.2
}
```

작업이 없으면:

```json
{
  "running": false,
  "name": null,
  "total": 0,
  "done": 0,
  "message": "idle",
  "stop_requested": false,
  "error": null
}
```

### 최근 작업 이력

```http
GET /admin/jobs?limit=20
```

```json
{
  "jobs": [
    {
      "job_id": "job_xxx",
      "job_type": "artifacts_zip",
      "target_type": "zip",
      "status": "succeeded",
      "total": 11,
      "done": 11,
      "message": "done",
      "error_message": null,
      "stop_requested": false,
      "result": "{\"ok\": true, \"built\": 11, \"processed\": 11}",
      "started_at": "2026-05-20T01:08:36.640380",
      "finished_at": "2026-05-20T01:08:37.314754"
    }
  ]
}
```

### 작업 중지 요청

```http
POST /admin/stop
```

```json
{
  "ok": true,
  "job_id": "job_xxx",
  "message": "stop requested"
}
```

실행 중인 작업이 없으면:

```json
{
  "ok": true,
  "message": "no running job"
}
```

### 관리자 통계

```http
GET /admin/stats
```

공지 수, chunk embedding 상태, 첨부파일 파싱 상태, 다음 embedding 대상, 최근 공지를 반환합니다.

### 관리자 UI

```http
GET /admin/ui
```

브라우저에서 확인하는 단순 관리자 페이지입니다.

## 상태값

### 첨부파일 상태

- `download_status`: `pending`, `done`, `failed`
- `parse_status`: `pending`, `parsed`, `failed`, `unsupported`
- `chunk_status`: `pending`, `done`, `failed`
- `embedding_status`: `pending`, `done`, `failed`

### Job 상태

- `running`
- `succeeded`
- `failed`
- `stopped`

## 프론트 권장 처리

- 공지 탭은 `article_url` 또는 `primary_url`을 “원문 페이지 열기”로 제공합니다.
- 공지 `content_text`는 원문 레이아웃이 아니라 검색/RAG용 추출 텍스트입니다.
- 첨부파일 탭은 `view_url`을 우선 사용합니다. 이 서버의 차별점은 HWP/PDF/Office/ZIP 등 첨부파일 미리보기입니다.
- `artifact_url`은 변환 HTML을 직접 열 때 사용합니다.
- `file_url`은 원본 파일 접근용입니다. 다운로드 강제는 하지 않습니다.
