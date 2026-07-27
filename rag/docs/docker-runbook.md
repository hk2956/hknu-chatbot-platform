# Docker 실행 설명서

이 문서는 RAG 서버와 PostgreSQL/pgvector DB를 `docker compose`로 함께 실행하는 절차입니다. embedding 서버는 별도로 실행되어 있다고 가정합니다.

## 구성

`docker-compose.yml`은 두 서비스를 실행합니다.

- `db`: `pgvector/pgvector:pg16` 이미지 기반 PostgreSQL
- `rag`: FastAPI 기반 HKNU Notice RAG 서버

데이터는 Docker volume에 저장됩니다.

- `pg-data`: PostgreSQL 데이터
- `rag-data`: 다운로드한 첨부파일과 변환 미리보기 파일

## 사전 조건

- Docker Engine 또는 Docker Desktop
- 별도 embedding 서버
- RAG 서버에서 접근 가능한 embedding endpoint

embedding 서버는 OpenAI 호환 `/v1/embeddings` API를 제공해야 합니다.

## 최초 설정

```bash
cp .env.docker.example .env
```

`.env`에서 최소한 아래 값을 확인합니다.

```env
RAG_PORT=8100

POSTGRES_PORT=5433
POSTGRES_DB=hknu_notice
POSTGRES_USER=hknu
POSTGRES_PASSWORD=hknu1234

EMBEDDING_URL=http://host.docker.internal:8081/v1
EMBEDDING_MODEL=gemma-embedding-model
EMBEDDING_DIMENSION=768
```

embedding 서버가 같은 호스트에서 실행 중이면 Linux Docker에서는 보통 `host.docker.internal`을 사용할 수 있습니다. 다른 장비에서 실행 중이면 해당 장비의 IP로 바꿉니다.

```env
EMBEDDING_URL=http://192.168.0.18:8081/v1
```

## 실행

```bash
docker compose up -d --build
```

상태 확인:

```bash
docker compose ps
curl http://localhost:8100/health
```

정상 응답:

```json
{"ok":true}
```

관리자 페이지:

```text
http://localhost:8100/admin/ui
```

## 초기 데이터 적재

공지와 첨부파일을 수집합니다.

```bash
curl -X POST http://localhost:8100/admin/crawl
```

작업 상태 확인:

```bash
curl http://localhost:8100/admin/job
curl 'http://localhost:8100/admin/jobs?limit=10'
```

공지 본문 임베딩:

```bash
curl -X POST http://localhost:8100/admin/embed-notices
```

첨부파일 변환 예시:

```bash
curl -X POST 'http://localhost:8100/admin/extract/pdf?force=false'
curl -X POST 'http://localhost:8100/admin/extract/hwp?force=false'
curl -X POST 'http://localhost:8100/admin/extract/office?force=false'
curl -X POST 'http://localhost:8100/admin/extract/zip?force=false'
```

첨부파일 임베딩 예시:

```bash
curl -X POST http://localhost:8100/admin/embed/pdf
curl -X POST http://localhost:8100/admin/embed/hwp
curl -X POST http://localhost:8100/admin/embed/office
curl -X POST http://localhost:8100/admin/embed/zip
```

남은 pending/failed 임베딩 전체 처리:

```bash
curl -X POST http://localhost:8100/admin/reembed-all
```

## 미리보기 재생성

파싱된 첨부파일의 HTML 미리보기만 다시 만들 때 사용합니다.

```bash
curl -X POST http://localhost:8100/admin/artifacts/pdf
curl -X POST http://localhost:8100/admin/artifacts/hwp
curl -X POST http://localhost:8100/admin/artifacts/office
curl -X POST http://localhost:8100/admin/artifacts/zip
```

## 검색 테스트

```bash
curl -X POST http://localhost:8100/search \
  -H 'Content-Type: application/json' \
  -d '{"query":"국가장학금 신청 기간","k":5}'
```

## 로그 확인

전체 로그:

```bash
docker compose logs -f
```

RAG 서버 로그:

```bash
docker compose logs -f rag
```

DB 로그:

```bash
docker compose logs -f db
```

## 재시작과 종료

재시작:

```bash
docker compose restart
```

종료:

```bash
docker compose down
```

`docker compose down`은 컨테이너와 네트워크만 제거합니다. `pg-data`, `rag-data` volume은 유지됩니다.

## 데이터 초기화

모든 DB 데이터와 첨부파일/미리보기 파일을 삭제하려면 volume까지 제거합니다.

```bash
docker compose down -v
```

이 작업은 `pg-data`, `rag-data`를 삭제합니다. 운영 데이터가 있으면 실행하지 마세요.

## DB 접속

호스트에서 DB에 접근:

```bash
psql 'postgresql://hknu:hknu1234@localhost:5433/hknu_notice'
```

컨테이너 안에서 DB에 접근:

```bash
docker compose exec db psql -U hknu -d hknu_notice
```

pgvector extension 확인:

```sql
SELECT extname FROM pg_extension WHERE extname = 'vector';
```

앱 시작 시 `CREATE EXTENSION IF NOT EXISTS vector`를 실행하므로 정상 기동 후에는 `vector`가 있어야 합니다.

## embedding 서버 확인

embedding 서버가 호스트에서 실행 중이면 RAG 컨테이너 안에서 접근 가능한지 확인합니다.

```bash
docker compose exec rag curl -sS http://host.docker.internal:8081/v1/models
```

embedding 서버가 다른 IP에서 실행 중이면 `.env`의 `EMBEDDING_URL`을 해당 IP로 바꾼 뒤 재시작합니다.

```bash
docker compose up -d
```

## 운영 메모

- 동시에 실행되는 job은 하나입니다.
- job 상태는 `/admin/job`, 최근 이력은 `/admin/jobs`에서 확인합니다.
- shutdown 시 실행 중인 job에는 stop 요청을 보내고 graceful shutdown을 시도합니다.
- 공지 원문은 학교 원본 `article_url`을 기준으로 보여주고, 첨부파일은 이 서버의 `/view/...` 미리보기를 우선 사용합니다.
- 이미지 OCR은 현재 의도적으로 하지 않으며, 이미지는 원본 미리보기만 제공합니다.
