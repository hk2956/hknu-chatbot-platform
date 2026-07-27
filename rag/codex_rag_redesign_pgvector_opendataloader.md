# Codex 작업 지시서: 공지 RAG 재설계 — pgvector + OpenDataLoader 기반

## 0. 작업 목표

현재 한경국립대학교 공지 RAG 서버는 다음 구조로 동작하고 있다.

- HKNU 게시판 크롤링
- SQLite `notices.db` 저장
- ChromaDB에 공지 본문 및 첨부파일 텍스트 embedding 저장
- 첨부파일 텍스트 추출은 관리자 패널에서 수동 실행
- 공지 본문 embedding과 파일 embedding이 분리되어 있음

이번 작업의 목표는 기존 구조를 운영 가능한 RAG 서버 구조로 재설계하는 것이다.

핵심 변경 사항은 다음과 같다.

```text
SQLite + ChromaDB 기반 구조
→ PostgreSQL + pgvector 기반 구조

통짜 텍스트 embedding
→ notice / attachment / parsed element / chunk / embedding 분리

단순 파일 텍스트 추출
→ 파일 타입별 parser 계층 도입

PDF 파싱
→ OpenDataLoader PDF 도입 검토 및 적용
```

메인 챗봇 서버의 `search_hknu_knowledge` 도구와 `/search` API 계약은 최대한 유지한다. 즉, 메인 FastAPI 챗봇 서버를 크게 변경하지 않고, RAG 서버 내부를 재설계하는 것이 목표다.

---

## 1. 현재 크롤러 구조 요약

기존 크롤러 오케스트레이터는 다음 역할을 한다.

```text
자동 흐름:
1. HKNU 게시판 크롤링
2. SQLite notices.db 저장
3. 미임베딩 공지 본문을 ChromaDB에 저장

수동 흐름:
A. 파일 텍스트 추출: run_extract_type(type, force)
B. 파일 임베딩: run_embed_type(embedder, type)
C. 공지 재임베딩: run_embed_notices(embedder)
```

기존 코드에서 살릴 부분:

```text
- crawler_loop()
- run_crawl()
- run_index_only()
- run_embed_notices()
- run_extract_type(file_type, force)
- run_embed_type(embedder, file_type)
- get_progress()
- get_job()
- request_stop()
- clear_stop()
- 파일 타입별 worker 수 설정
- 자동 크롤과 수동 파일 처리를 분리한 구조
```

기존 코드에서 바꿔야 할 부분:

```text
- SQLite 저장소 제거 또는 PostgreSQL로 마이그레이션
- ChromaDB store 제거
- 공지 본문 content[:800] 단일 embedding 제거
- 첨부파일 통짜 text embedding 제거
- 파일 텍스트 저장을 parsed elements + chunks 구조로 변경
- indexed boolean 수준의 상태 관리를 parse/embed 상태로 세분화
```

---

## 2. 최종 아키텍처

최종 구조는 다음과 같다.

```text
hknu-api-server
- 사용자 인증
- 채팅
- SSE
- 지도
- 공지 카드 표시
- search_hknu_knowledge 도구
- RAG 서버 /search 호출

hknu-rag-server
- 공지 크롤링
- 첨부파일 다운로드
- 원본 파일 저장
- 문서 파싱
- chunk 생성
- Gemma embedding 서버 호출
- PostgreSQL + pgvector 저장
- hybrid search 제공
- 공지/첨부파일 뷰어 API 제공
```

RAG 서버 내부 파이프라인:

```text
공지 크롤링
→ notices upsert
→ attachments upsert
→ 첨부파일 다운로드
→ 원본 파일 저장
→ 파일 타입별 파싱
→ parsed elements 저장
→ chunk 생성
→ Gemma embedding 생성
→ pgvector 저장
→ hybrid search
→ 검색 결과 반환
```

---

## 3. 저장소 정책

### 3.1 원본 첨부파일 저장 방식

HWP, PDF, DOCX, XLSX 같은 원본 파일을 PostgreSQL BYTEA에 직접 저장하지 않는다.

권장 방식:

```text
원본 파일:
- 로컬 디스크 ./data/attachments
- 추후 S3 / MinIO / Firebase Storage 등으로 이전 가능

DB:
- 파일 메타데이터
- storage_path
- file_hash
- parse_status
- embedding_status
- 추출 텍스트 chunk
- embedding vector
```

초기 개발에서는 로컬 디스크를 사용한다.

예시 디렉터리:

```text
data/
└─ attachments/
   └─ {article_id}/
      ├─ 안내문.pdf
      ├─ 신청서.hwp
      └─ 양식.xlsx
```

---

## 4. PostgreSQL / pgvector 스키마

### 4.1 extension

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
```

`pg_trgm`은 제목, 파일명, 본문 키워드 검색 보조용이다.

---

### 4.2 notices

```sql
CREATE TABLE IF NOT EXISTS notices (
    article_id TEXT PRIMARY KEY,
    board_id TEXT,
    board_label TEXT,
    title TEXT NOT NULL,
    content TEXT,
    department TEXT,
    author TEXT,
    published_at TIMESTAMP,
    article_url TEXT NOT NULL UNIQUE,
    source_url TEXT,
    crawl_status TEXT NOT NULL DEFAULT 'crawled',
    html_chunk_status TEXT NOT NULL DEFAULT 'pending',
    embedding_status TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
```

---

### 4.3 notice_attachments

```sql
CREATE TABLE IF NOT EXISTS notice_attachments (
    attachment_id TEXT PRIMARY KEY,
    article_id TEXT NOT NULL REFERENCES notices(article_id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    original_url TEXT,
    storage_path TEXT,
    content_type TEXT,
    file_ext TEXT,
    file_size BIGINT,
    file_hash TEXT,
    parser TEXT,
    download_status TEXT NOT NULL DEFAULT 'pending',
    parse_status TEXT NOT NULL DEFAULT 'pending',
    chunk_status TEXT NOT NULL DEFAULT 'pending',
    embedding_status TEXT NOT NULL DEFAULT 'pending',
    error_message TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(article_id, filename)
);
```

상태값 예시:

```text
download_status: pending | done | failed | skipped
parse_status: pending | parsed | failed | unsupported
chunk_status: pending | done | failed
embedding_status: pending | done | failed
```

---

### 4.4 document_elements

첨부파일 또는 HTML 본문에서 추출된 구조화 요소를 저장한다.

OpenDataLoader PDF 결과, HWP 파서 결과, DOCX 문단, XLSX sheet/table 등을 이 테이블로 정규화한다.

```sql
CREATE TABLE IF NOT EXISTS document_elements (
    element_id TEXT PRIMARY KEY,
    article_id TEXT NOT NULL REFERENCES notices(article_id) ON DELETE CASCADE,
    attachment_id TEXT REFERENCES notice_attachments(attachment_id) ON DELETE CASCADE,
    source_type TEXT NOT NULL,
    element_type TEXT,
    page_number INTEGER,
    sheet_name TEXT,
    bbox JSONB,
    section_title TEXT,
    text TEXT NOT NULL,
    raw JSONB DEFAULT '{}'::jsonb,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW()
);
```

`source_type` 예시:

```text
html | pdf | hwp | hwpx | docx | xlsx | image_ocr
```

`element_type` 예시:

```text
paragraph | table | heading | list | cell | text_block
```

---

### 4.5 notice_chunks

검색의 기본 단위다.

```sql
CREATE TABLE IF NOT EXISTS notice_chunks (
    chunk_id TEXT PRIMARY KEY,
    article_id TEXT NOT NULL REFERENCES notices(article_id) ON DELETE CASCADE,
    attachment_id TEXT REFERENCES notice_attachments(attachment_id) ON DELETE CASCADE,
    source_type TEXT NOT NULL,
    chunk_type TEXT NOT NULL DEFAULT 'text',
    title TEXT,
    filename TEXT,
    section_title TEXT,
    page_number INTEGER,
    bbox JSONB,
    content TEXT NOT NULL,
    content_tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED,
    metadata JSONB DEFAULT '{}'::jsonb,
    embedding vector(768),
    embedding_model TEXT,
    embedding_status TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
```

주의:

- `embedding vector(768)`의 차원은 실제 Gemma embedding 모델 출력 차원에 맞춰 수정해야 한다.
- 구현 시 반드시 embedding 결과 길이를 확인하고 DB 차원과 맞출 것.
- embedding 모델을 바꾸면 기존 chunk는 재임베딩해야 한다.

---

### 4.6 인덱스

```sql
CREATE INDEX IF NOT EXISTS notices_published_at_idx
ON notices(published_at DESC);

CREATE INDEX IF NOT EXISTS notices_title_trgm_idx
ON notices USING gin (title gin_trgm_ops);

CREATE INDEX IF NOT EXISTS notice_attachments_article_id_idx
ON notice_attachments(article_id);

CREATE INDEX IF NOT EXISTS notice_attachments_filename_trgm_idx
ON notice_attachments USING gin (filename gin_trgm_ops);

CREATE INDEX IF NOT EXISTS document_elements_article_id_idx
ON document_elements(article_id);

CREATE INDEX IF NOT EXISTS document_elements_attachment_id_idx
ON document_elements(attachment_id);

CREATE INDEX IF NOT EXISTS notice_chunks_article_id_idx
ON notice_chunks(article_id);

CREATE INDEX IF NOT EXISTS notice_chunks_attachment_id_idx
ON notice_chunks(attachment_id);

CREATE INDEX IF NOT EXISTS notice_chunks_content_tsv_idx
ON notice_chunks USING gin(content_tsv);

CREATE INDEX IF NOT EXISTS notice_chunks_embedding_hnsw_idx
ON notice_chunks
USING hnsw (embedding vector_cosine_ops);
```

---

## 5. 파일/모듈 구조 제안

RAG 서버 기준으로 다음 구조를 권장한다.

```text
src/
├─ config.py
├─ database.py
├─ crawler_orchestrator.py
├─ hknu/
│  ├─ boards.py
│  ├─ crawler.py
│  └─ normalizer.py
│
├─ repositories/
│  ├─ notices.py
│  ├─ attachments.py
│  ├─ elements.py
│  └─ chunks.py
│
├─ storage/
│  ├─ local_storage.py
│  └─ path.py
│
├─ parsers/
│  ├─ base.py
│  ├─ pdf_opendataloader.py
│  ├─ hwp_parser.py
│  ├─ docx_parser.py
│  ├─ xlsx_parser.py
│  └─ image_ocr.py
│
├─ chunking/
│  ├─ chunker.py
│  └─ models.py
│
├─ embeddings/
│  ├─ llama_cpp_client.py
│  └─ service.py
│
├─ search/
│  ├─ vector_search.py
│  ├─ keyword_search.py
│  ├─ hybrid_search.py
│  └─ rerank.py
│
├─ api/
│  ├─ search.py
│  ├─ notices.py
│  ├─ files.py
│  └─ admin.py
│
└─ scripts/
   ├─ migrate_chroma_to_pgvector.py
   ├─ reembed_all.py
   └─ parse_pending_files.py
```

---

## 6. Parser 계층

### 6.1 공통 ParsedElement 모델

```python
from dataclasses import dataclass, field
from typing import Any

@dataclass
class ParsedElement:
    source_type: str
    text: str
    element_type: str | None = None
    page_number: int | None = None
    sheet_name: str | None = None
    bbox: dict | list | None = None
    section_title: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)
    sort_order: int = 0
```

모든 parser는 `list[ParsedElement]`를 반환해야 한다.

---

### 6.2 PDF parser

OpenDataLoader PDF를 우선 사용한다.

목표:

```text
PDF 원본
→ OpenDataLoader
→ page, bbox, element_type, text 추출
→ ParsedElement 리스트 반환
```

주의:

- 스캔 PDF는 OCR이 필요할 수 있다.
- OpenDataLoader가 실패하면 fallback parser를 둘 수 있다.
- PDF 결과에는 가능하면 page_number, bbox를 보존한다.

파일:

```text
src/parsers/pdf_opendataloader.py
```

---

### 6.3 HWP/HWPX parser

초기 구현은 다음 중 가능한 방법을 사용한다.

```text
1. rhwp 기반 텍스트 추출 또는 변환
2. hwp5txt / pyhwp 계열 사용 가능 여부 검토
3. 실패 시 unsupported 처리
```

HWP는 문서별 호환성 문제가 있을 수 있으므로 반드시 fallback 정책을 둔다.

---

### 6.4 DOCX parser

`python-docx` 또는 `mammoth` 사용.

- 문단 추출
- 표 추출
- heading 추정 가능하면 section_title로 저장

---

### 6.5 XLSX parser

`openpyxl` 사용.

- sheet별 행/열 텍스트 추출
- 너무 큰 sheet는 row block 단위로 나눔
- sheet_name 저장

---

## 7. Chunking 정책

긴 문서 전체를 하나의 embedding으로 만들지 않는다.

권장 chunk 크기:

```text
공지 HTML 본문: 300~800자
PDF/HWP/DOCX: 500~1,200자
표: 가능하면 표 하나를 하나의 chunk로 유지
overlap: 100~200자
```

각 chunk에는 검색 맥락을 위해 다음 prefix를 포함한다.

```text
[공지 제목] {notice.title}
[첨부파일] {filename}
[섹션] {section_title}
[본문] {chunk_text}
```

제목 chunk는 별도로 생성한다.

예:

```text
chunk 1: title
chunk 2: html body paragraph group
chunk 3: pdf page 1 신청 기간
chunk 4: pdf page 2 제출 서류
chunk 5: xlsx sheet1 table block
```

---

## 8. Embedding 정책

기존 llama.cpp Gemma embedding 서버를 그대로 사용한다.

역할 분리:

```text
llama.cpp / Gemma embedding server
→ embedding vector 생성

PostgreSQL + pgvector
→ vector 저장 및 유사도 검색
```

OpenAI 호환 API를 사용하는 경우 예:

```http
POST /v1/embeddings
```

요청:

```json
{
  "model": "gemma-embedding-model",
  "input": "검색할 텍스트"
}
```

응답에서 `data[0].embedding`을 사용한다.

Python helper 예시:

```python
def to_pgvector(vec: list[float]) -> str:
    return "[" + ",".join(str(x) for x in vec) + "]"
```

insert 예시:

```python
await conn.execute(
    """
    INSERT INTO notice_chunks (
        chunk_id, article_id, attachment_id, source_type,
        content, embedding, embedding_model, embedding_status
    )
    VALUES ($1, $2, $3, $4, $5, $6::vector, $7, 'done')
    ON CONFLICT (chunk_id) DO UPDATE SET
        content = EXCLUDED.content,
        embedding = EXCLUDED.embedding,
        embedding_model = EXCLUDED.embedding_model,
        embedding_status = 'done',
        updated_at = NOW()
    """,
    chunk_id,
    article_id,
    attachment_id,
    source_type,
    content,
    to_pgvector(embedding),
    embedding_model,
)
```

검색 예시:

```sql
SELECT
    chunk_id,
    article_id,
    attachment_id,
    source_type,
    title,
    filename,
    section_title,
    page_number,
    bbox,
    content,
    embedding <=> $1::vector AS distance
FROM notice_chunks
WHERE embedding_status = 'done'
  AND embedding_model = $2
ORDER BY embedding <=> $1::vector
LIMIT $3;
```

---

## 9. Hybrid Search 정책

공지 RAG는 vector search만 사용하지 않는다.

반드시 다음을 조합한다.

```text
1. vector search
2. keyword search
3. title match boost
4. filename match boost
5. recent notice boost
6. source_type boost
7. RRF 또는 weighted merge
```

검색 API 내부 흐름:

```text
사용자 query
→ query embedding 생성
→ vector search top_k
→ keyword search top_k
→ title/filename search top_k
→ 결과 merge
→ article_id 기준 grouping
→ context 생성
→ hits 반환
```

반환 형식은 기존 메인 서버와 호환되도록 유지한다.

예:

```json
{
  "hits": [
    {
      "article_id": "...",
      "title": "...",
      "score": 0.87,
      "date": "2026-05-16",
      "source": "pdf",
      "matched_file": "신청안내.pdf",
      "chunk_id": "...",
      "page_number": 3,
      "bbox": [72, 180, 530, 260],
      "has_text": true,
      "files": ["신청안내.pdf"]
    }
  ],
  "context": "..."
}
```

기존 `rag_graph.py`는 `hits`, `context`, `article_id`, `files`, `has_text`, `matched_file` 등을 기대하므로 이 계약을 최대한 유지한다.

---

## 10. API 계약

기존 메인 서버와의 호환을 위해 아래 API를 유지한다.

```text
POST /search
GET /v1/notice/{article_id}
GET /notice/{article_id}
GET /notices/{article_id}/attachments
GET /files/{article_id}/{filename}
GET /view/{article_id}/{filename}
```

### 10.1 POST /search

요청:

```json
{
  "query": "국가장학금 신청 기간 알려줘",
  "k": 5
}
```

응답:

```json
{
  "hits": [...],
  "context": "검색 결과 context"
}
```

---

### 10.2 GET /notices/{article_id}/attachments

첨부파일 텍스트 또는 chunk 요약을 반환한다.

기존 `rag_graph.py`에서 첨부파일 내용을 가져와 평가할 수 있도록 호환성을 유지한다.

응답 예:

```json
{
  "attachments": [
    {
      "filename": "신청안내.pdf",
      "has_text": true,
      "text": "..."
    }
  ]
}
```

---

### 10.3 GET /files/{article_id}/{filename}

DB에서 attachment를 조회한 뒤 `storage_path`의 원본 파일을 StreamingResponse로 반환한다.

---

### 10.4 GET /view/{article_id}/{filename}

확장자에 따라 뷰어를 다르게 제공한다.

```text
.pdf       → pdf.js viewer
.hwp/.hwpx → rhwp viewer 또는 다운로드 fallback
.png/.jpg → image viewer
그 외     → download fallback
```

---

## 11. Orchestrator 재작성 방향

기존 오케스트레이터의 외부 함수명은 가능한 유지한다.

### 11.1 run_crawl()

변경 후 역할:

```text
1. HKNU 게시판 크롤링
2. notices upsert
3. attachments upsert
4. 새 첨부파일 다운로드
5. 공지 HTML chunk 생성
6. HTML/title chunk embedding
7. 상태 저장
```

---

### 11.2 run_extract_type(file_type, force=False)

변경 후 역할:

```text
1. file_type에 해당하는 attachment 조회
2. parse_status=pending 또는 force=True인 파일만 처리
3. parser 선택
4. ParsedElement 추출
5. document_elements 저장
6. chunks 생성
7. attachment parse_status/chunk_status 갱신
```

---

### 11.3 run_embed_type(embedder=None, file_type=None)

변경 후 역할:

```text
1. embedding_status=pending인 notice_chunks 조회
2. file_type이 있으면 source_type 또는 attachment file_ext 기준 필터
3. Gemma embedding 서버 호출
4. notice_chunks.embedding 저장
5. embedding_status=done 갱신
```

---

### 11.4 run_embed_notices(embedder=None)

변경 후 역할:

```text
1. title/html source_type chunk 중 embedding_status=pending 조회
2. embedding 생성
3. pgvector 저장
```

---

## 12. 마이그레이션 전략

한 번에 기존 ChromaDB를 제거하지 않는다.

권장 순서:

```text
1. PostgreSQL + pgvector 스키마 추가
2. 새 ingestion 경로를 pgvector에 저장하도록 구현
3. 기존 ChromaDB 경로는 임시 유지
4. 동일 질문 세트로 ChromaDB vs pgvector 검색 품질 비교
5. pgvector 결과가 충분하면 /search 내부를 pgvector 기반으로 전환
6. ChromaDB 제거
```

기존 ChromaDB embedding을 그대로 옮길 수도 있지만, 추천은 다음과 같다.

```text
원문 notice/content/file_text 기준으로 chunk를 다시 만들고
Gemma embedding 서버로 재임베딩한다.
```

이유:

```text
- chunk 정책 변경 가능
- metadata 정규화 가능
- embedding_model 명시 가능
- 오래된 잘못된 chunk 제거 가능
```

---

## 13. Admin 작업 API 권장

관리자 패널에서 다음 작업을 실행할 수 있게 한다.

```text
POST /admin/crawl
POST /admin/extract/{file_type}?force=false
POST /admin/embed/{file_type}
POST /admin/embed-notices
POST /admin/reembed-all
GET  /admin/job
GET  /admin/progress
POST /admin/stop
```

file_type:

```text
pdf | hwp | hwpx | docx | xlsx | image
```

---

## 14. 품질 검증 시나리오

다음 질의 세트를 만들어 ChromaDB 기존 결과와 pgvector 신규 결과를 비교한다.

```text
- 국가장학금 신청 기간 알려줘
- 제출 서류 뭐가 필요해?
- 기숙사 신청 언제까지야?
- 졸업인증 영어성적 제출 기간 알려줘
- 수강신청 정정기간 언제야?
- 교직 적성 및 인성검사 일정 알려줘
- 장학금 지급 대상 알려줘
- 등록금 납부 기간 알려줘
```

검증 기준:

```text
1. 관련 공지 article_id를 찾는가
2. 첨부파일 안의 작은 정보를 찾는가
3. 신청 기간/제출 서류/대상자 같은 세부 정보를 찾는가
4. 오래된 공지보다 최신 공지를 우선하는가
5. 공지 카드와 첨부파일 미리보기로 연결 가능한 metadata가 있는가
```

---

## 15. 구현 우선순위

### 1단계: DB와 repository

```text
- PostgreSQL 연결 정리
- pgvector extension 적용
- notices 테이블
- notice_attachments 테이블
- document_elements 테이블
- notice_chunks 테이블
- repository 함수 작성
```

### 2단계: 크롤링 저장소 전환

```text
- 기존 SQLite 저장 대신 PostgreSQL upsert
- article_id 생성 규칙 정리
- attachment_id 생성 규칙 정리
- 파일 메타데이터 저장
```

### 3단계: 원본 파일 저장

```text
- attachment downloader 작성
- storage_path 정책 작성
- file_hash 계산
- 중복 다운로드 방지
```

### 4단계: parser 계층

```text
- base parser interface
- PDF OpenDataLoader parser
- DOCX parser
- XLSX parser
- HWP/HWPX parser fallback
```

### 5단계: chunker

```text
- HTML 본문 chunk
- title chunk
- parsed elements chunk
- table chunk 유지
- overlap 적용
```

### 6단계: embedding

```text
- llama.cpp embedding client
- embedding 차원 검증
- batch embedding 가능하면 적용
- pgvector insert/update
```

### 7단계: search

```text
- vector search
- keyword search
- title/filename search
- hybrid merge
- context builder
- 기존 /search 응답 호환
```

### 8단계: viewer/download

```text
- /files/{article_id}/{filename}
- /view/{article_id}/{filename}
- PDF viewer
- HWP/HWPX viewer fallback
```

---

## 16. 주의사항

1. embedding 차원은 반드시 실제 Gemma embedding 출력과 맞춘다.
2. embedding_model 컬럼을 반드시 저장한다.
3. 서로 다른 embedding model의 벡터를 같은 검색에서 섞지 않는다.
4. 긴 문서는 반드시 chunk 단위로 embedding한다.
5. 제목, 파일명, 섹션 제목을 chunk content에 prefix로 포함한다.
6. 첨부파일 원본은 DB BYTEA에 넣지 말고 storage_path로 관리한다.
7. PDF page_number, bbox는 가능한 유지한다.
8. HWP/HWPX는 실패 가능성이 높으므로 다운로드 fallback을 둔다.
9. 기존 `/search` API 계약은 유지한다.
10. 메인 챗봇 서버는 최소 변경한다.
11. 파일 파싱 실패와 embedding 실패는 상태값으로 남기고 재시도 가능해야 한다.
12. 관리자 작업은 중복 실행되지 않도록 job lock을 유지한다.
13. 크롤링과 embedding은 장시간 작업이므로 progress 조회 API를 유지한다.

---

## 17. Codex에게 요청하는 최종 작업

아래 요구사항에 맞게 기존 RAG 서버를 pgvector 기반으로 재설계하라.

```text
1. 기존 크롤러 오케스트레이터의 public async 함수 구조는 최대한 유지한다.
   - run_crawl
   - run_index_only
   - run_embed_notices
   - run_extract_type
   - run_embed_type
   - crawler_loop
   - get_progress
   - get_job

2. SQLite 저장소를 PostgreSQL 저장소로 대체한다.

3. ChromaDB 저장 로직을 제거하고 pgvector 기반 notice_chunks 저장 로직을 구현한다.

4. notices, notice_attachments, document_elements, notice_chunks 테이블을 생성한다.

5. 원본 첨부파일은 DB에 직접 저장하지 말고 로컬 storage_path에 저장한다.

6. PDF는 OpenDataLoader PDF 기반 parser를 우선 구현한다.

7. HWP/HWPX, DOCX, XLSX는 parser 계층을 분리하고 실패 시 unsupported 또는 failed 상태로 남긴다.

8. 모든 parser는 ParsedElement 리스트를 반환하도록 통일한다.

9. ParsedElement를 기반으로 chunk를 생성한다.

10. chunk에는 공지 제목, 첨부파일명, 섹션 제목 등의 맥락 prefix를 포함한다.

11. 기존 llama.cpp Gemma embedding 서버를 사용해서 embedding을 생성한다.

12. embedding vector 차원을 확인하고 pgvector 컬럼 차원과 맞춘다.

13. embedding_model 컬럼을 저장하고, 검색 시 동일 모델의 embedding만 사용한다.

14. /search API는 기존 메인 서버와 호환되도록 hits와 context를 반환한다.

15. 검색은 vector search 단독이 아니라 keyword + vector hybrid search로 구현한다.

16. /notices/{article_id}/attachments API는 기존 rag_graph.py가 첨부파일 텍스트를 읽을 수 있게 유지한다.

17. /files/{article_id}/{filename}, /view/{article_id}/{filename} API를 storage_path 기반으로 구현한다.

18. 작업 상태 조회와 중지 요청 구조는 기존 오케스트레이터의 방식을 최대한 유지한다.

19. 기존 ChromaDB 경로는 완전히 삭제하기 전에 pgvector 검색 품질 비교가 가능하도록 feature flag 또는 별도 코드 경로를 둔다.

20. 최종적으로 ChromaDB 의존성을 제거할 수 있는 구조로 만든다.
```

---

## 18. 기대 결과

작업 완료 후 시스템은 다음을 만족해야 한다.

```text
- 공지 제목, 본문, 첨부파일 내용이 모두 chunk 단위로 embedding된다.
- 긴 PDF/HWP/DOCX/XLSX 안의 작은 정보도 검색 가능하다.
- 검색 결과는 article_id, attachment_id, filename, page_number, bbox를 포함할 수 있다.
- 공지 카드와 첨부파일 미리보기 연결이 가능하다.
- 기존 메인 챗봇 서버의 RAG 호출 구조를 크게 바꾸지 않는다.
- ChromaDB 없이 PostgreSQL + pgvector만으로 RAG 검색이 가능하다.
```
