# HKNU Chatbot Platform

한경국립대학교 챗봇 API와 공지 RAG 서버를 하나의 Docker Compose
프로젝트로 관리하는 모노레포입니다.

## 구성

| 경로/서비스 | 역할 | 호스트 포트 |
| --- | --- | --- |
| `api/`, `api` | FastAPI 챗봇 API와 빌드된 프론트엔드 | `8000` |
| `rag/`, `rag` | 공지 수집·검색·임베딩 API | `8100` |
| `api-db` | 사용자·세션·지도·학사일정 PostgreSQL | 외부 미공개 |
| `rag-db` | 공지 검색용 pgvector PostgreSQL | 외부 미공개 |

API는 Compose 내부 주소 `http://rag:8100`으로 RAG에 연결합니다. 채팅과
임베딩 모델은 저장소에 포함하지 않으며, 기본적으로 호스트의 llama.cpp
OpenAI 호환 서버 `8080`, `8081`을 사용합니다.

## 바로 실행

필수 조건은 Docker Engine 또는 WSL 통합이 활성화된 Docker Desktop과,
호스트에서 실행 중인 llama.cpp 서버 두 개입니다.

```bash
cp .env.example .env
# .env에서 USE_OPENROUTER와 모델 주소만 확인
docker compose up -d --build
docker compose ps
./scripts/smoke-test.sh
```

로컬 llama.cpp를 쓰는 기본 설정은 다음 세 항목만 확인하면 됩니다.

```dotenv
USE_OPENROUTER=false
LLM_URL=http://host.docker.internal:8080/v1
EMBEDDING_URL=http://host.docker.internal:8081/v1
```

OpenRouter를 쓰려면 `USE_OPENROUTER=true`로 바꾸고 `LLM_MODEL`에 OpenRouter
모델 ID, `OPENROUTER_API_KEY`에 키를 입력합니다. 이때 `LLM_URL`은 무시되며,
embedding은 계속 `EMBEDDING_URL`의 로컬 서버를 사용합니다.

접속 주소:

- 챗봇/프론트엔드: <http://localhost:8000>
- API 문서: <http://localhost:8000/docs>
- RAG 관리 화면: <http://localhost:8100/admin>
- RAG API 문서: <http://localhost:8100/docs>

Windows에서 llama.cpp를 실행하고 Docker Desktop의 WSL 통합을 사용할 경우
기본 `host.docker.internal` 주소를 그대로 쓸 수 있습니다. Linux Docker에서도
Compose가 host gateway 항목을 추가합니다.

## 최초 데이터

새 볼륨의 첫 실행 시 다음 공개 데이터가 자동으로 적재됩니다.

- 학사일정 215건
- 공지 72건
- 임베딩 완료 공지 청크 1,945건

지도 데이터는 API 시작 시 `api/app/data/map`의 표준 시드에서 자동 복구됩니다.
DB 시드에는 사용자·세션·비밀번호가 포함되지 않습니다. 공지 첨부 원본 107MB는
Git 크기를 불필요하게 키우지 않도록 제외했으며 공지 본문, 추출 텍스트와
임베딩은 포함되어 검색과 답변 생성은 즉시 가능합니다. 최신 첨부 원본은 RAG
관리 화면의 `공지 수집` 작업으로 다시 받을 수 있습니다.

초기 SQL은 PostgreSQL 볼륨이 비어 있을 때만 실행됩니다. 시드를 다시 검증하려면
데이터가 삭제된다는 점을 확인한 뒤 개발 환경에서만 다음 명령을 사용합니다.

```bash
docker compose down -v
docker compose up -d --build
```

## 운영 전 확인

- `.env`의 DB 비밀번호와 `SECRET_KEY`를 교체합니다.
- API/RAG 포트 공개 범위와 방화벽을 설정합니다.
- RAG 관리자 API는 현재 별도 인증이 없으므로 공용 인터넷에 직접 노출하지
  않습니다.
- 운영 도메인에 맞춰 API CORS 허용 목록을 제한합니다.
- `EMBEDDING_DIMENSION`은 포함된 시드와 같은 `768`을 유지합니다. 다른 차원의
  모델로 바꾸려면 빈 RAG 볼륨에서 스키마를 다시 만들고 전체 재임베딩합니다.

## 관리 명령

```bash
./scripts/test.sh
docker compose logs -f api rag
docker compose restart api rag
docker compose exec api-db psql -U postgres -d hknu_ai_chatbot
docker compose exec rag-db psql -U hknu -d hknu_notice
docker compose down
```

개별 컴포넌트의 구현 설명은 `api/README.md`, `rag/README.md`를 참고하고,
이번 안정화 작업 기록은
`docs/BACKEND_STABILITY_REFACTOR_NOTES.md`에 정리되어 있습니다.

## 전시회 실행 가이드

전시 당일 새 컴퓨터에서 이 프로젝트를 처음 실행할 때 따라야 하는 순서입니다.

### 사전 설치

- Docker Desktop
- cloudflared (`winget install Cloudflare.cloudflared`)

### 실행 순서

1. 저장소를 클론한 뒤, 미리 준비된 `.env` 파일로 교체합니다 (`OPENROUTER_API_KEY` 포함 — 이 파일은 Git에 올리지 않으므로 담당자에게 직접 전달받아 복사해서 사용합니다).
2. `docker compose up -d --build`
3. `docker compose ps`로 `api`, `api-db`, `rag`, `rag-db` 4개 컨테이너가 모두 healthy 상태인지 확인합니다.
4. 외부에서 접속 가능하도록 터널을 엽니다.
   ```bash
   cloudflared tunnel --url http://localhost:8000
   ```
5. 출력된 `https://xxxxx.trycloudflare.com` 주소를 프론트엔드 담당자에게 전달하여, 배포된 프론트엔드(Vercel)의 `/api` 프록시 설정(`vercel.json`)을 이 주소로 갱신하도록 합니다.

### 동작 확인

- `https://<터널 주소>/api/notices?limit=1` 요청이 정상적으로 JSON을 반환하는지 확인합니다.
- 배포된 프론트엔드에서 로그인, 챗봇 대화(스트리밍), 학사일정, 캠퍼스맵, 공지사항 기능이 모두 정상 동작하는지 확인합니다.

## 알려진 이슈

### `/api/chat/stream`이 간헐적으로 400 "There was an error parsing the body"를 반환함

`api/app/domains/chat/router.py`의 `StreamingResponse`에 `Connection: keep-alive` 헤더를 수동으로 지정하면, 같은 커넥션을 재사용하는 후속 요청을 uvicorn의 HTTP 파서가 잘못 처리해 정상적인 요청도 간헐적으로 파싱에 실패합니다. 로컬에서 동일 요청을 연속으로 보내는 테스트로 재현했으며, 해당 헤더를 제거한 뒤에는 연속 호출이 모두 정상 동작했습니다.

```diff
 return StreamingResponse(
     stream_chat(user, request),
-    media_type="text/event-stream"
+    media_type="text/event-stream",
+    headers={
+        "Cache-Control": "no-cache",
+        "X-Accel-Buffering": "no",
+    },
 )
```

`Connection` 헤더는 추가하지 않는 것이 핵심입니다 (uvicorn이 자체적으로 관리하는 헤더라 수동 지정 시 충돌합니다).
