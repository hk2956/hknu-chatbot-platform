# 프론트 연동 문서

이 서버는 공지 상세 화면의 UI를 직접 완성해서 전달하기보다, 프론트가 화면을 구성할 수 있는 공지/첨부/미리보기 URL 데이터를 제공합니다. 운영 프론트에서는 아래 API를 기준으로 `공지`, `첨부파일 1`, `첨부파일 2` 형태의 탭 UI를 구성하면 됩니다.

## 공지 목록

```http
GET /notices?limit=20&offset=0
```

응답은 최신순 공지 목록입니다.

```json
{
  "notices": [
    {
      "article_id": "kor-69-95622",
      "board_id": "kor-69",
      "board_label": "한경공지",
      "title": "공지 제목",
      "published_at": "2026-06-10T00:00:00",
      "article_url": "https://www.hknu.ac.kr/..."
    }
  ],
  "limit": 20,
  "offset": 0
}
```

## 공지 상세 번들

```http
GET /notices/{article_id}/bundle
```

공지 원문 링크, 추출 본문 텍스트, 첨부파일 목록, 탭 구성을 한 번에 반환합니다. 프론트는 `tabs` 배열 순서대로 탭을 만들면 됩니다.

```json
{
  "notice": {
    "article_id": "kor-69-95622",
    "title": "공지 제목",
    "content": "공지 본문 텍스트",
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
      "parse_status": "parsed",
      "download_status": "done",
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
      "content_text": "공지 본문 텍스트",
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

## 탭 렌더링 권장 방식

- `type=notice`: `article_url` 또는 `primary_url`을 1차 액션으로 제공해 학교 원문 페이지를 열 수 있게 합니다. `content_text`는 검색/RAG 확인용 보조 텍스트로 escape 처리 후 표시합니다.
- `type=attachment`: 우선 `view_url`을 iframe 또는 새 창으로 엽니다.
- `view_url`은 PDF/이미지 원본 미리보기 또는 변환 HTML artifact를 자동으로 반환합니다.
- `artifact_url`은 변환 HTML을 직접 보고 싶을 때 사용합니다.
- `file_url`은 원본 파일 접근용입니다. 다운로드를 강제하지 않고 브라우저 동작에 맡깁니다.

공지 원문은 학교 K2Web/JSP 페이지가 최종 기준입니다. 서버가 공지 본문 HTML 레이아웃을 재구성하려고 하기보다, 공지 탭에서는 원문 링크를 명확히 제공하고 첨부파일 탭에서 변환 미리보기를 제공하는 방식을 권장합니다.

권장 탭 순서:

```text
공지 | 첨부파일 1 | 첨부파일 2 | ...
```

## 첨부파일만 필요한 경우

```http
GET /notices/{article_id}/attachments
```

번들 API의 `attachments`와 같은 구조를 반환합니다.

## 미리보기 지원 정책

- `pdf`: 브라우저 PDF viewer iframe
- `jpg/png/gif/bmp/webp`: 이미지 원본 preview
- `hwp`: `hwp5html` 기반 HTML artifact
- `xls/xlsx`: 시트별 HTML 표 artifact
- `docx`: 문단/표 HTML artifact
- `pptx`: 슬라이드별 HTML artifact
- `zip`: 내부에서 읽을 수 있는 파일들을 항목별 HTML artifact로 묶음
- 미지원 파일은 `/view/...`에서 미리보기 불가 안내 화면을 반환합니다.
