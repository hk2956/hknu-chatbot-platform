# 실행 가이드

이 문서는 새 환경에서 `hknu-api-server-new`를 실행하기 위한 최소 절차를 정리합니다.

## 로컬 실행

필수 도구:

- Python 3.12
- uv
- PostgreSQL
- Ollama 또는 OpenRouter API key
- 선택: NOTICE RAG 서버 (`RAG_URL`, 기본 `http://localhost:8100`)

```bash
cp .env.example .env
uv sync
uv run uvicorn app.main:app --reload
```

PostgreSQL은 `.env`의 `DATABASE_URL`과 일치해야 합니다. 앱 시작 시 필요한 테이블은 자동 생성됩니다.

## Docker Compose 실행

API 서버와 PostgreSQL을 함께 띄웁니다. Ollama와 NOTICE RAG 서버는 기본적으로 호스트 머신의 포트를 사용합니다.

### 1. 환경 파일 준비

```bash
cp .env.example .env
```

최소한 운영/공유 환경에서는 `SECRET_KEY`를 반드시 바꾸세요.

```env
SECRET_KEY=<충분히 긴 랜덤 문자열>
```

로컬 Ollama를 사용할 경우 기본값을 그대로 둘 수 있습니다.

```env
MODEL_PROVIDER=ollama
MODEL_NAME=gemma4:26b
```

OpenRouter를 사용할 경우 다음 값을 설정합니다.

```env
MODEL_PROVIDER=openrouter
MODEL_NAME=<openrouter-model-id>
OPENROUTER_API_KEY=sk-or-v1-...
```

### 2. 컨테이너 시작

```bash
docker compose up --build
```

기본 접속 주소:

```text
http://localhost:8000
```

백그라운드 실행:

```bash
docker compose up --build -d
```

로그 확인:

```bash
docker compose logs -f api
```

중지:

```bash
docker compose down
```

DB 볼륨까지 삭제:

```bash
docker compose down -v
```

### 3. Docker 전용 연결 설정

Docker 내부에서 호스트 Ollama/NOTICE 서버에 접근할 때는 기본값으로 다음 주소를 사용합니다.

```env
DOCKER_PROXY_SERVER_URL=http://host.docker.internal:11434/v1
DOCKER_RAG_URL=http://host.docker.internal:8100
```

Linux에서는 `docker-compose.yml`의 `extra_hosts` 설정이 `host.docker.internal`을 호스트 gateway로 매핑합니다.

로컬 실행용 `.env`에 `DATABASE_URL=...localhost...`가 있어도 Compose의 API 컨테이너는 기본적으로 `db` 서비스에 붙습니다. Compose에서 DB 주소를 직접 바꾸려면 `API_DATABASE_URL`을 사용하세요.

```env
API_DATABASE_URL=postgresql://postgres:password@db:5432/hknu_ai_chatbot
```

### 4. Docker 실행 확인

```bash
curl http://localhost:8000/health
curl http://localhost:8000/docs
docker compose ps
```

공지 RAG 서버가 켜져 있으면 다음도 확인할 수 있습니다.

```bash
curl http://localhost:8000/api/notices?limit=1
```

### 5. Docker 이미지 직접 실행

PostgreSQL을 별도로 준비한 경우 Compose 없이 API 이미지만 실행할 수 있습니다.

```bash
docker build -t hknu-api-server-new .
docker run --rm -p 8000:8000 \
  --env-file .env \
  -e DATABASE_URL=postgresql://postgres:password@host.docker.internal:5432/hknu_ai_chatbot \
  --add-host host.docker.internal:host-gateway \
  hknu-api-server-new
```

## OpenRouter 실행

`.env`에서 모델 설정만 바꾸면 됩니다.

```env
MODEL_PROVIDER=openrouter
MODEL_NAME=<openrouter-model-id>
OPENROUTER_API_KEY=sk-or-v1-...
```

`OPEN_ROUTER_API_KEY` 이름도 호환됩니다.

## 초기 확인

```bash
curl http://localhost:8000/health
curl http://localhost:8000/docs
```

관리자 계정은 별도 seed가 없습니다. 회원가입 시 `role`을 `admin`으로 지정하거나 DB에서 `users.role`을 수정하세요.

## 주의할 외부 의존성

- 학사일정 동기화는 학교 웹사이트에 HTTP 요청을 보냅니다.
- 공지 검색은 `RAG_URL`의 NOTICE RAG 서버가 켜져 있어야 완전 동작합니다.
- `MODEL_PROVIDER=ollama`일 때는 Ollama OpenAI-compatible API가 필요합니다.
- `MODEL_PROVIDER=openrouter`일 때는 외부 네트워크와 API key가 필요합니다.
