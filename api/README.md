# HKNU API Server

한경국립대학교 AI 챗봇 서비스를 위한 FastAPI 기반 백엔드 서버입니다. 사용자 인증, 채팅 세션, AI 응답 스트리밍, 학사일정 조회, 캠퍼스 지도 API, SSE 이벤트 스트림을 제공합니다.

## 기술 스택

| 영역 | 기술 |
| --- | --- |
| Language | Python 3.12 |
| Package Manager | uv |
| Web Framework | FastAPI |
| ASGI Server | Uvicorn |
| Database | PostgreSQL |
| DB Driver | asyncpg |
| Auth | JWT, Argon2 |
| AI Agent | pydantic-ai |
| LLM Provider | Ollama OpenAI-compatible API, OpenRouter |

## 프로젝트 구조

```text
app/
  ai/                         # pydantic-ai agent, tools, SSE streaming
  common/                     # event bus, UI event helpers
  core/                       # config, security, lifespan
  data/map/                   # 지도 seed JSON
  db/                         # DB pool, init, repositories
  domains/
    academic_calendar/        # 학사일정 크롤링/조회 API
    auth/                     # 회원가입, 로그인, 사용자 인증
    chat/                     # 채팅 기록, echo, AI stream
    events/                   # 클라이언트 SSE 이벤트 스트림
    map/                      # 캠퍼스 지도/건물/경로 API
    notice/                   # NOTICE RAG 서버 프록시와 검색 서비스
  static/map/                 # 정적 지도 뷰어 리소스
  main.py                     # FastAPI app entrypoint
dist/                         # 프론트엔드 빌드 결과물, 있으면 서버에서 SPA로 서빙
scripts/                      # 개발/운영 보조 스크립트
temp/                         # 실험용 지도 데이터/뷰어
```

## 빠른 시작

### Docker Compose

API 서버와 PostgreSQL을 함께 실행합니다. 기본 설정은 호스트 머신의 Ollama(`11434`)와 NOTICE RAG 서버(`8100`)에 연결합니다.

```bash
cp .env.example .env
docker compose up --build
```

Compose는 컨테이너 내부 DB 접속을 위해 기본적으로 `db` 서비스 주소를 사용합니다. 로컬 실행용 `DATABASE_URL=...localhost...`와 충돌하지 않도록 Compose 전용 override는 `API_DATABASE_URL`, `DOCKER_PROXY_SERVER_URL`, `DOCKER_RAG_URL`을 사용합니다.

자주 쓰는 Docker 명령:

```bash
docker compose up --build -d
docker compose logs -f api
docker compose down
```

자세한 Docker 실행 절차는 [docs/deployment.md](docs/deployment.md)의 Docker Compose 실행 섹션을 참고하세요.

### 로컬 실행

```bash
cp .env.example .env
uv sync
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

기본 접속 주소:

```text
http://localhost:8000
```

같은 네트워크의 다른 기기에서는 서버가 실행 중인 PC의 IP로 접속합니다.

```text
http://<server-ip>:8000
```

헬스 체크:

```bash
curl http://localhost:8000/health
```

상세 실행 가이드는 [docs/deployment.md](docs/deployment.md)를 참고하세요.

## 실행 준비

### 1. 의존성 설치

```bash
uv sync
```

### 2. 환경변수 설정

```bash
cp .env.example .env
```

`.env` 주요 값:

```env
DATABASE_URL=postgresql://postgres:password@localhost:5432/hknu_ai_chatbot
SECRET_KEY=change-me
ACCESS_TOKEN_EXPIRE_HOURS=24

APP_ENV=local

CHAT_WINDOW_SIZE=5
TOOL_WINDOW_SIZE=5

MODEL_PROVIDER=ollama
MODEL_NAME=gemma4:26b
PROXY_SERVER_URL=http://localhost:11434/v1
MODEL_ENABLE_THINKING=false

RAG_URL=http://localhost:8100
RAG_TIMEOUT=10.0
NOTICE_RAG_LLM_TIMEOUT=2.0
```

`DATABASE_URL`은 PostgreSQL 접속 정보를 가리킵니다. 앱 시작 시 `users`, `sessions`, `academic_events`, `map_*` 테이블이 없으면 자동으로 생성됩니다.

`MODEL_PROVIDER`는 기본값이 `ollama`이며, 기존처럼 로컬 Ollama OpenAI-compatible API를 사용합니다. 이 경우 `PROXY_SERVER_URL`은 로컬 OpenAI 호환 API 주소이며 기본값은 `http://localhost:11434/v1`입니다.

OpenRouter를 사용하려면 다음처럼 설정합니다.

```env
MODEL_PROVIDER=openrouter
MODEL_NAME=<openrouter-model-id>
OPENROUTER_API_KEY=sk-or-v1-...
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_SITE_URL=http://localhost:8000
OPENROUTER_APP_NAME=HKNU AI Chatbot
```

`OPENROUTER_API_KEY`는 `OPEN_ROUTER_API_KEY` 이름으로도 인식합니다. `OPENROUTER_SITE_URL`과 `OPENROUTER_APP_NAME`은 OpenRouter 요청 헤더(`HTTP-Referer`, `X-Title`)에 사용됩니다. 로컬 개발에서는 생략해도 됩니다.

### 3. 서버 실행

```bash
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

또는 로컬 실행 스크립트를 사용합니다.

```bash
sh scripts/run-local.sh
```

기본 접속 주소:

```text
http://localhost:8000
```

헬스 체크:

```bash
curl http://localhost:8000/health
```

API 문서:

```text
http://localhost:8000/docs
```

## 주요 기능

### 인증

Prefix: `/api/auth`

| Method | Path | 설명 | 인증 |
| --- | --- | --- | --- |
| POST | `/register` | 사용자 등록 | 불필요 |
| POST | `/login` | 로그인 및 JWT 발급 | 불필요 |
| GET | `/me` | 현재 사용자 정보 | 필요 |

회원가입 예시:

```bash
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "student01",
    "password": "1234",
    "name": "홍길동",
    "department": "컴퓨터공학과",
    "role": "student"
  }'
```

로그인 예시:

```bash
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"user_id": "student01", "password": "1234"}'
```

인증이 필요한 API는 다음 헤더를 사용합니다.

```text
Authorization: Bearer <access_token>
```

### 채팅

Prefix: `/api/chat`

| Method | Path | 설명 | 인증 |
| --- | --- | --- | --- |
| GET | `/history` | 저장된 채팅 기록 조회 | 필요 |
| DELETE | `/session` | 채팅 세션 초기화 | 필요 |
| POST | `/echo` | echo 테스트 응답 저장 | 필요 |
| POST | `/stream` | AI 응답 SSE 스트리밍 | 필요 |

스트리밍 요청 예시:

```bash
curl -N -X POST http://localhost:8000/api/chat/stream \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"message": "오늘 학사일정 알려줘"}'
```

AI Agent는 사용자 이름, 학과, 역할, 현재 시각을 system prompt에 반영합니다. 현재 toolset에는 사칙연산, 날짜 계산, 학사일정 검색/기간 조회, 지도, 공지사항 검색이 포함되어 있습니다.

### 공지사항

Prefix: `/api/notices`

외부 NOTICE RAG 서버(`RAG_URL`)를 현재 API 서버 경로로 프록시합니다. AI 채팅은 `search_hknu_notice` 도구로 공지와 첨부파일을 검색하고, 관련 공지를 찾으면 `notice.show` UI 이벤트를 발행합니다.

| Method | Path | 설명 | 인증 |
| --- | --- | --- | --- |
| GET | `/` | 공지 목록 조회 | 불필요 |
| POST | `/search` | 공지 RAG 검색 | 불필요 |
| GET | `/{article_id}` | 공지 단건 조회 | 불필요 |
| GET | `/{article_id}/bundle` | 공지, 첨부파일, 탭 구성 조회 | 불필요 |
| GET | `/{article_id}/attachments` | 첨부파일 목록 조회 | 불필요 |
| GET | `/view/{article_id}/{filename}` | 첨부파일 미리보기 프록시 | 불필요 |
| GET | `/files/{article_id}/{filename}` | 원본 파일 프록시 | 불필요 |
| GET | `/artifacts/{attachment_id}` | 변환 artifact 프록시 | 불필요 |
| GET | `/admin/stats` | NOTICE 서버 통계 조회 | 불필요 |
| GET | `/admin/job` | NOTICE 서버 현재 작업 상태 조회 | 불필요 |
| POST | `/admin/restore-artifacts` | NOTICE artifact 메타데이터 복구 작업 실행 | 불필요 |

공지 번들의 `file_url`, `view_url`, `artifact_url`은 현재 API 서버의 `/api/notices/...` 경로로 재작성되어 반환됩니다.
파일/미리보기/artifact 프록시는 `Range`, `content-type`, `content-disposition`, `cache-control` 등 브라우저 미리보기에 필요한 upstream 헤더를 보존합니다.

### 학사일정

Prefix: `/api/academic-calendar`

| Method | Path | 설명 | 인증 |
| --- | --- | --- | --- |
| POST | `/sync` | 학교 학사일정 페이지를 크롤링해 DB에 동기화 | admin 필요 |
| GET | `/events` | 기간과 겹치는 일정 조회 | 필요 |
| GET | `/events/{year}` | 연도별 일정 조회 | 필요 |
| GET | `/search` | 키워드 일정 검색 | 필요 |

`calendar_type`은 `undergraduate`, `graduate` 중 하나를 사용할 수 있으며 생략하면 전체를 조회합니다.

기간 조회 예시:

```bash
curl "http://localhost:8000/api/academic-calendar/events?from_date=2026-03-01&to_date=2026-03-31&calendar_type=undergraduate" \
  -H "Authorization: Bearer <access_token>"
```

검색 예시:

```bash
curl "http://localhost:8000/api/academic-calendar/search?q=수강&limit=20" \
  -H "Authorization: Bearer <access_token>"
```

### 캠퍼스 지도

Prefix: `/api/map`

| Method | Path | 설명 | 인증 |
| --- | --- | --- | --- |
| POST | `/sync` | `app/data/map/*.json` 데이터를 DB에 반영 | admin 필요 |
| GET | `/data` | 건물, 별칭, 경로 노드, 간선 전체 조회 | 불필요 |
| GET | `/buildings` | 건물 목록 조회 | 불필요 |
| GET | `/buildings/search` | 건물명/별칭 검색 | 불필요 |
| GET | `/buildings/{building_id}` | 건물 상세 조회 | 불필요 |
| GET | `/route` | 두 건물 사이 경로 조회 | 불필요 |

경로 조회 예시:

```bash
curl "http://localhost:8000/api/map/route?from_id=1&to_id=10"
```

경로 계산은 지도 DB의 건물/웨이포인트/간선 데이터를 이용해 Dijkstra 알고리즘으로 수행합니다.

정적 지도 뷰어는 다음 경로에서 서빙됩니다.

```text
http://localhost:8000/map/simple.html
```

### 이벤트 스트림

Prefix: `/api/events`

| Method | Path | 설명 | 인증 |
| --- | --- | --- | --- |
| GET | `/stream` | 사용자별 UI 이벤트 SSE 스트림 | 필요 |
| POST | `/test` | 테스트 이벤트 발행 | 필요 |

스트림 예시:

```bash
curl -N http://localhost:8000/api/events/stream \
  -H "Authorization: Bearer <access_token>"
```

## 데이터베이스

앱 시작 시 `app/core/lifespan.py`에서 `init_db()`를 호출합니다. 생성되는 주요 테이블은 다음과 같습니다.

| 테이블 | 용도 |
| --- | --- |
| `users` | 사용자 계정과 권한 |
| `sessions` | 사용자별 AI 채팅 메시지 |
| `academic_events` | 학부/대학원 학사일정 |
| `map_buildings` | 캠퍼스 건물 |
| `map_building_aliases` | 건물 별칭 |
| `map_waypoints` | 지도 경로용 웨이포인트 |
| `map_edges` | 지도 경로 간선 |

관리자 계정은 별도 seed가 없으므로 회원가입 시 `role`을 `admin`으로 지정하거나 DB에서 역할을 수정해야 합니다.

## 프론트엔드 정적 파일 서빙

`dist/index.html`이 있으면 FastAPI가 SPA fallback으로 프론트엔드 빌드 결과를 서빙합니다.

동작 순서:

1. `/api/*` 라우터를 먼저 처리합니다.
2. `/admin` 정적 관리자 페이지를 서빙합니다.
3. `/map` 정적 리소스를 서빙합니다.
4. `/assets`가 있으면 `dist/assets`를 서빙합니다.
5. 그 외 경로는 `dist/index.html`로 fallback합니다.

단순 관리자 페이지는 다음 경로에서 사용할 수 있습니다.

```text
http://localhost:8000/admin/
```

## 개발 명령어

```bash
# 서버 실행
uv run uvicorn app.main:app --reload

# Makefile 사용
make dev

# Docker Compose
make compose-up

# 테스트 실행
uv run pytest

# 린트
uv run ruff check .

# 타입 체크
uv run mypy app
```

현재 저장소에는 표준 `tests/` 디렉터리가 없고, 학사일정 수동 테스트 파일이 `app/domains/academic_calendar/test.py`에 있습니다.

```bash
uv run python -m app.domains.academic_calendar.test
```

## 지도 데이터 관리

지도 seed 데이터는 `app/data/map`에 있습니다.

```text
app/data/map/buildings.json
app/data/map/waypoints.json
app/data/map/edges.json
app/data/map/campus_map.json
```

JSON을 수정한 뒤 DB에 반영하려면 admin 토큰으로 다음 API를 호출합니다.

```bash
curl -X POST http://localhost:8000/api/map/sync \
  -H "Authorization: Bearer <admin_access_token>"
```

DB의 지도 데이터를 JSON seed로 내보내는 보조 스크립트는 다음 파일에 있습니다.

```text
scripts/export_map_seed_from_db.py
```

## 설계 원칙

기본 흐름은 다음 계층 구조를 따릅니다.

```text
router -> service -> repository -> db
```

- Router는 HTTP 요청/응답과 인증 의존성을 담당합니다.
- Service는 비즈니스 흐름을 조합합니다.
- Repository는 SQL과 DB 접근만 담당합니다.
- Crawler는 외부 페이지 수집과 파싱만 담당합니다.
- AI Tool은 서비스 계층을 호출해 챗봇 기능으로 노출합니다.
