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
