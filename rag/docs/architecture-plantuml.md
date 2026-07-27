# HKNU Notice RAG 아키텍처 문서

이 문서는 현재 프로젝트를 PlantUML 기준으로 정리한 아키텍처 문서입니다. 실제 코드 기준의 주요 흐름, DB 모델, API, 미리보기 artifact, admin 작업 상태를 함께 설명합니다.

## 다이어그램 목록

| 구분 | PlantUML 원본 | 렌더링 | 설명 |
| --- | --- | --- | --- |
| 시스템 컨텍스트 | [`01-system-context.puml`](diagrams/01-system-context.puml) | [`svg`](diagrams/01-system-context.svg) | 관리자, 프론트/백엔드, HKNU 사이트, DB, 임베딩 서버, 파일 저장소의 관계 |
| 컴포넌트 구조 | [`02-container-components.puml`](diagrams/02-container-components.puml) | [`svg`](diagrams/02-container-components.svg) | `src/api`, `crawler_orchestrator`, parser, repository, search 계층 |
| 데이터 모델 | [`03-data-model.puml`](diagrams/03-data-model.puml) | [`svg`](diagrams/03-data-model.svg) | `notices`, `notice_attachments`, `document_elements`, `notice_chunks`, `attachment_artifacts` |
| 수집/변환/임베딩 | [`04-crawl-extract-embed-sequence.puml`](diagrams/04-crawl-extract-embed-sequence.puml) | [`svg`](diagrams/04-crawl-extract-embed-sequence.svg) | `/admin/crawl`, `/admin/extract`, `/admin/embed` 실행 흐름 |
| 검색 | [`05-search-sequence.puml`](diagrams/05-search-sequence.puml) | [`svg`](diagrams/05-search-sequence.svg) | query embedding, vector search, keyword search, merge |
| 공지 번들/미리보기 | [`06-preview-bundle-flow.puml`](diagrams/06-preview-bundle-flow.puml) | [`svg`](diagrams/06-preview-bundle-flow.svg) | `/notices/{article_id}/bundle`, `/view`, `/files`, `/artifacts` |
| 파서/미리보기 매핑 | [`07-parser-artifact-map.puml`](diagrams/07-parser-artifact-map.puml) | [`svg`](diagrams/07-parser-artifact-map.svg) | 파일 포맷별 parser와 preview artifact 생성 |
| Admin 작업 상태 | [`08-admin-state.puml`](diagrams/08-admin-state.puml) | [`svg`](diagrams/08-admin-state.svg) | admin job state와 stop 흐름 |

## 렌더링 방법

PlantUML 원본은 `docs/diagrams/*.puml`에 있고, 현재 SVG 렌더링 산출물도 같은 디렉터리에 생성되어 있습니다. 각 `.puml`은 Graphviz가 없는 환경에서도 렌더링하기 위해 `!pragma layout smetana`를 사용합니다.

로컬에 PlantUML이 설치되어 있으면 아래 명령으로 SVG를 다시 생성할 수 있습니다.

```bash
plantuml -tsvg docs/diagrams/*.puml
```

Docker가 가능한 환경이라면 다음과 같이 렌더링할 수 있습니다.

```bash
docker run --rm -v "$PWD:/work" -w /work plantuml/plantuml -tsvg docs/diagrams/*.puml
```

생성물은 각 `.puml` 옆에 `.svg`로 저장됩니다.

## 시스템 개요

이 프로젝트는 한경국립대학교 공지와 첨부파일을 수집해 RAG 검색에 사용할 수 있도록 저장, 파싱, chunking, embedding, hybrid search를 수행하는 FastAPI 서버입니다.

주요 외부 의존성:

- HKNU 공지 사이트: 공지 목록, 상세 페이지, 첨부파일 원본 제공
- PostgreSQL + pgvector: 공지, 첨부파일, 파싱 요소, chunk, embedding 저장
- llama.cpp embedding server: OpenAI compatible `/embeddings` API 제공
- Local/Docker volume: 첨부파일 원본과 HTML/text preview artifact 저장

## 런타임 구성

FastAPI 앱은 `src/main.py`에서 생성됩니다.

- 시작 시 `settings.attachment_dir`, `settings.artifact_dir` 생성
- `init_db()`로 pgvector/pg_trgm extension과 테이블/인덱스 생성
- API router 등록:
  - `src/api/search.py`
  - `src/api/notices.py`
  - `src/api/files.py`
  - `src/api/admin.py`

## API 계층

### Search API

- `POST /search`
- 입력: `{ "query": "...", "k": 5 }`
- 내부 흐름:
  - query embedding 생성
  - pgvector 기반 vector search
  - tsvector/trigram 기반 keyword/title/filename search
  - score merge, freshness boost, 첨부파일 boost
  - `hits`와 RAG용 `context` 반환

### Notice API

- `GET /notices?limit=&offset=`
- `GET /notice/{article_id}`
- `GET /v1/notice/{article_id}`
- `GET /notices/{article_id}/attachments`
- `GET /notices/{article_id}/bundle`

`bundle`은 프론트가 `공지 / 첨부파일 1 / 첨부파일 2 ...` 탭 UI를 구성할 수 있도록 `notice`, `attachments`, `tabs`를 한 번에 반환합니다.

### File/View API

- `GET /files/{article_id}/{filename}`: 원본 파일 inline 응답
- `GET /view/{article_id}/{filename}`: 브라우저 미리보기 라우터
- `GET /artifacts/{attachment_id}`: 기본 HTML preview
- `GET /artifacts/{attachment_id}/{artifact_type}`: HTML/text artifact

PDF는 브라우저 PDF viewer로 열고, 이미지 원본은 `<img>` wrapper로 보여줍니다. 변환 가능한 문서는 `preview.html` artifact를 반환합니다.

### Admin API/UI

- `GET /admin/ui`
- `GET /admin/stats`
- `GET /admin/job`
- `GET /admin/progress`
- `POST /admin/crawl`
- `POST /admin/extract/{file_type}?force=false`
- `POST /admin/embed/{file_type}`
- `POST /admin/embed-notices`
- `POST /admin/reembed-all`
- `POST /admin/artifacts/{file_type}`
- `POST /admin/stop`

Admin UI는 현재 작업명, 처리량, 임베딩 진행률, source별 pending/done/failed, 다음 처리 대상, 공지 목록, 검색, 공지/첨부 탭 preview를 표시합니다.

## 수집 파이프라인

`run_crawl()`의 책임:

1. `BOARDS` 기준으로 HKNU 게시판 순회
2. 목록 페이지와 상세 페이지 파싱
3. `notices` upsert
4. 공지 본문 chunk 생성
5. 첨부파일 metadata upsert
6. 첨부파일 다운로드 후 `data/attachments`에 저장
7. 다운로드 상태와 파일 해시 저장

## 문서 변환 파이프라인

`run_extract_type(file_type, force)`의 책임:

1. file type group에 맞는 pending attachment 조회
2. `get_parser(file_ext)`로 parser 선택
3. `ParsedElement[]` 생성
4. `document_elements` 교체
5. `notice_chunks` 생성/교체
6. `preview.html`, `content.txt` artifact 생성
7. 상태 업데이트

지원 parser:

- PDF: OpenDataLoader, fallback pypdf
- HWP: `hwp5txt`, `hwp5html`, 이미지 base64 inline
- HWPX: zip 내부 XML 텍스트
- XLS/XLSX: sheet별 table rows
- DOC/DOCX: paragraph/table
- PPT/PPTX: slide/table
- ZIP: 내부 readable 파일 recursive parse
- Text/CSV/HTML/XML/JSON: text parser
- Image: OCR 없이 unsupported

## Artifact 정책

artifact는 `src/artifacts/generator.py`에서 생성됩니다.

- `preview.html`: 사람이 확인할 HTML 미리보기
- `content.txt`: 추출 텍스트

HTML preview는 파일 저장을 우선합니다.

- 저장 위치: `data/artifacts/{attachment_id}/preview.html`
- DB: `attachment_artifacts.storage_path`에 경로 저장
- 큰 HTML은 DB `content`에 저장하지 않을 수 있음

HWP는 `hwp5html` 산출물의 `bindata/*` 이미지를 HTML 내부 `data:image/...;base64`로 inline 처리합니다. 따라서 미리보기 HTML 파일 하나만으로 표와 이미지가 함께 표시됩니다.

## 임베딩 정책

임베딩 대상은 `notice_chunks`입니다.

- `embedding_status='pending'`: 처리 대상
- `embedding_status='failed'`: admin embed 실행 시 pending으로 reset 후 재시도
- `embedding_status='done'`: 다시 임베딩하지 않음

llama.cpp embedding server의 physical batch size 512 token 제한 때문에 보수적인 guard를 둡니다.

- chunk 생성: 첨부 일반 텍스트 약 320자, 표 약 280자
- 임베딩 직전 최종 trim guard: 360자

## 검색 정책

Hybrid search는 세 결과군을 병합합니다.

- vector search: pgvector cosine similarity
- keyword search: PostgreSQL full-text/trigram
- title/filename search: 제목과 첨부파일명 보정

추가 boost:

- 최신 공지 freshness boost
- 첨부파일 hit boost
- rank 기반 보정

## 배포 구성

현재 `docker-compose.yml`은 RAG 서버만 실행합니다. PostgreSQL/pgvector와 embedding server는 외부에서 별도 실행하는 전제입니다.

주요 환경변수:

- `DATABASE_URL`
- `EMBEDDING_URL`
- `EMBEDDING_MODEL`
- `EMBEDDING_DIMENSION`
- `RAG_DATA_DIR`
- `RAG_HOST`
- `RAG_PORT`
- `CRAWL_PAGE_SIZE`

## 운영 체크포인트

- `/admin/ui`에서 source별 pending/failed 확인
- failed embedding은 `남은 임베딩 전체 처리` 또는 `선택 타입 남은 임베딩`으로 재시도
- PDF/HWP/Office/ZIP 변환 상태는 첨부파일 변환 상태 표에서 확인
- `/notices/{article_id}/bundle`은 프론트 상세 화면 구현의 기준 API
- `/view/...`는 admin과 프론트 양쪽에서 iframe 미리보기용으로 사용 가능
