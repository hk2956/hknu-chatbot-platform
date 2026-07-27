# UI Event Stream

프론트엔드는 `GET /api/events/stream`으로 사용자별 UI 이벤트를 수신합니다.

요청 헤더:

```text
Authorization: Bearer <access_token>
```

SSE 프레임 형식:

```text
id: <event_id>
event: <event_name>
data: <json_payload>

```

하트비트는 comment frame으로 전송됩니다.

```text
: ping

```

## Events

### `calendar.events`

학사일정 목록을 화면에 표시합니다.

특정 월을 열 때:

```json
{
  "year": 2026,
  "month": 6,
  "events": [
    {
      "calendar_type": "undergraduate",
      "from_date": "2026-03-02",
      "to_date": "2026-03-02",
      "comment": "개강"
    }
  ]
}
```

특정 기간을 표시할 때:

```json
{
  "from_date": "2026-03-01",
  "to_date": "2026-03-31",
  "events": []
}
```

필드:

| Field | Type | Description |
| --- | --- | --- |
| `year` | integer | 달력을 열 연도. 월 단위 표시 시 사용 |
| `month` | integer | 달력을 열 월. 1부터 12까지. 월 단위 표시 시 사용 |
| `from_date` | string | ISO date. 기간 표시 시 사용 |
| `to_date` | string | ISO date. 기간 표시 시 사용 |
| `events` | array | 표시할 학사일정 목록 |
| `events[].calendar_type` | string | `undergraduate` 또는 `graduate` |
| `events[].from_date` | string | ISO date |
| `events[].to_date` | string | ISO date |
| `events[].comment` | string | 일정 내용 |

### `calendar.year`

연도 단위 학사일정 목록을 화면에 표시합니다.

```json
{
  "year": 2026,
  "events": []
}
```

### `map.open`

지도 화면을 엽니다. `building_id`가 있으면 해당 건물을 함께 강조합니다.

```json
{
  "building_id": 18
}
```

### `map.route`

두 건물 사이 경로를 화면에 표시합니다.

```json
{
  "from_id": 18,
  "to_id": 20
}
```

### `map.background`

키오스크/투어 화면의 배경 건물을 변경합니다.

```json
{
  "building_id": 20
}
```

### `tour.step`

캠퍼스 투어가 다음 단계로 이동했음을 알립니다.

```json
{
  "step": 2,
  "name": "중앙도서관",
  "building_id": 20,
  "remaining_count": 3
}
```

### `tour.end`

캠퍼스 투어가 종료됐음을 알립니다.

```json
{
  "home_building_id": 18,
  "home_building_name": "학생회관",
  "return_home": true
}
```

### `tour.route_failed`

투어 단계 이동 중 건물 간 경로를 찾지 못했음을 알립니다.

```json
{
  "step": 2,
  "name": "중앙도서관",
  "from_id": 18,
  "to_id": 20
}
```

### `notice.show`

공지 검색 도구가 관련 공지를 찾으면 발행합니다. `uncertain`이 `true`이면 검색 결과가 낮은 신뢰도의 후보임을 의미합니다.

```json
{
  "ids": ["kor-72-95643", "kor-69-95622"],
  "uncertain": false
}
```

### `ui.alert`

사용자에게 알림 메시지를 표시합니다.

```json
{
  "message": "일시적인 오류가 발생했습니다."
}
```
