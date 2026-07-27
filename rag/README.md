# HKNU Notice RAG

PostgreSQL + pgvector 기반 한경국립대학교 공지 RAG 서버입니다.

## Local

```bash
cp .env.example .env
uv run python -m src.main
```

서버는 기본적으로 `http://localhost:8100`에서 실행됩니다.

## Docker

이 compose는 RAG 서버와 PostgreSQL/pgvector DB를 함께 실행합니다. embedding 서버는 모델/GPU 리소스가 별도라 외부 서버를 바라보도록 둡니다.

```bash
cp .env.docker.example .env
docker compose up -d --build
curl http://localhost:8100/health
```

기본 DB 접속은 compose 내부의 `db:5432`를 사용합니다.

```env
POSTGRES_DB=hknu_notice
POSTGRES_USER=hknu
POSTGRES_PASSWORD=hknu1234
POSTGRES_PORT=5433
```

embedding 서버가 Docker 호스트에서 실행 중이면 기본값처럼 `host.docker.internal`을 사용합니다.

```env
EMBEDDING_URL=http://host.docker.internal:8081/v1
```

호스트에서 DB에 직접 접속해야 하면 `localhost:${POSTGRES_PORT:-5433}`으로 접속합니다.

초기 수집/색인 예시:

```bash
curl -X POST http://localhost:8100/admin/crawl
curl -X POST http://localhost:8100/admin/embed-notices
curl -X POST 'http://localhost:8100/admin/extract/pdf?force=false'
curl -X POST http://localhost:8100/admin/embed/pdf
```

첨부파일 원본은 `rag-data` Docker volume의 `/app/data/attachments`에 저장됩니다. PostgreSQL 데이터는 `pg-data` Docker volume에 저장됩니다.

관리자 페이지: `http://localhost:8100/admin/ui`

프론트 연동 문서: [`docs/frontend-integration.md`](docs/frontend-integration.md)

API 명세: [`docs/api-spec.md`](docs/api-spec.md)

Docker 실행 설명서: [`docs/docker-runbook.md`](docs/docker-runbook.md)

아키텍처/PlantUML 문서: [`docs/architecture-plantuml.md`](docs/architecture-plantuml.md)

## 주요 API

- `POST /search`
- `GET /v1/notice/{article_id}`
- `GET /notice/{article_id}`
- `GET /notices?limit=20&offset=0`
- `GET /notices/{article_id}/bundle`
- `GET /notices/{article_id}/attachments`
- `GET /files/{article_id}/{filename}`
- `GET /view/{article_id}/{filename}`
- `POST /admin/crawl`
- `POST /admin/extract/{file_type}?force=false`
- `POST /admin/embed/{file_type}`
- `POST /admin/embed-notices`
- `GET /admin/job`
- `GET /admin/progress`
- `POST /admin/stop`
- `GET /admin/ui`

## 현재 구현 상태

- pgvector 스키마와 repository 계층 구현
- HKNU `subview.do`/`artclView.do` 기반 신규 크롤러 구현
- 첨부파일 `download.do` 링크 로컬 저장 구현
- parser 공통 인터페이스와 PDF/DOC/DOCX/PPT/PPTX/XLS/XLSX/HWP/HWPX/ZIP/text fallback 구현
- 이미지는 OCR 없이 `unsupported` 상태로 남김
- ParsedElement 기반 chunk 생성 구현
- llama.cpp OpenAI 호환 embedding API 연동 구현
- vector + keyword + title/filename hybrid search 구현
- 기존 메인 서버가 기대하는 `/search`, attachments, file/view API 계약 유지

`legacy_crawler.py`는 참고용으로만 두고, 실제 크롤링 경로는 `src/hknu/crawler.py`와 `src/crawler_orchestrator.py`가 담당합니다.
