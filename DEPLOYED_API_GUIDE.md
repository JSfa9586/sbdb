# SBDB 배포된 API 가이드

> **현재 상태**: ✅ 전체 Edge Functions 배포 완료 및 운영 중

---

## 🌐 API 엔드포인트

### Base URL
```
https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1
```

### 인증
```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVvdWhvY25remVwenNxZHp2dW5uIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI5MjgwNzQsImV4cCI6MjA3ODUwNDA3NH0.scc_50PfeKB6_JERab_beYwBQGKC-U0cf5XAxNzFaAo
```

### 사용 가능한 API

| API | 엔드포인트 | 설명 |
|-----|----------|------|
| **Search** | `POST /search` | 문서 검색 (하이브리드) |
| **Save** | `POST /save` | 문서 저장 |
| **Update** | `POST /update` | 문서 수정 |
| **Delete** | `POST /delete` | 문서 삭제 |
| **List** | `POST /list` | 문서 목록 |
| **OCR** | `POST /ocr` | 이미지 텍스트 추출 |

---

## 🔍 Search API

### 엔드포인트
```
POST https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
```

### 요청 형식

```json
{
  "query": "검색어",
  "limit": 10,
  "match_threshold": 0.3
}
```

### 파라미터

| 파라미터 | 타입 | 필수 | 기본값 | 설명 |
|---------|------|------|--------|------|
| `query` | string | ✅ | - | 검색할 키워드 (빈 문자열 불가) |
| `limit` | number | ❌ | 10 | 최대 결과 개수 |
| `match_threshold` | number | ❌ | 0.3 | 유사도 임계값 (0.0-1.0) |

### 응답 형식

```json
{
  "success": true,
  "query": "연봉 인상",
  "results": [
    {
      "id": "uuid",
      "title": "문서 제목",
      "content": "문서 내용",
      "content_type": "markdown",
      "summary": "문서 요약",
      "created_at": "2025-01-12T10:00:00Z",
      "updated_at": "2025-01-12T10:00:00Z",
      "similarity": 0.87,
      "tag_match": true,
      "keyword_match": true,
      "tags": ["태그1", "태그2"]
    }
  ],
  "count": 5,
  "stats": {
    "tag_matches": 3,
    "keyword_matches": 4,
    "total": 5
  }
}
```

### 응답 필드 설명

| 필드 | 타입 | 설명 |
|-----|------|------|
| `success` | boolean | 요청 성공 여부 |
| `query` | string | 검색한 쿼리 |
| `results` | array | 검색 결과 배열 |
| `count` | number | 결과 개수 |
| `stats.tag_matches` | number | 태그 매칭된 문서 수 |
| `stats.keyword_matches` | number | 키워드 매칭된 문서 수 |
| `stats.total` | number | 전체 결과 수 |

**결과 필드**:
- `tag_match`: 검색어가 태그와 일치하는지
- `keyword_match`: 검색어가 제목/내용과 일치하는지
- `similarity`: 벡터 유사도 점수 (0.0-1.0)

### cURL 예시

```bash
curl -X POST "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVvdWhvY25remVwenNxZHp2dW5uIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI5MjgwNzQsImV4cCI6MjA3ODUwNDA3NH0.scc_50PfeKB6_JERab_beYwBQGKC-U0cf5XAxNzFaAo" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "연봉 인상",
    "limit": 10,
    "match_threshold": 0.3
  }'
```

### JavaScript 예시

```javascript
const response = await fetch(
  "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search",
  {
    method: "POST",
    headers: {
      "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVvdWhvY25remVwenNxZHp2dW5uIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI5MjgwNzQsImV4cCI6MjA3ODUwNDA3NH0.scc_50PfeKB6_JERab_beYwBQGKC-U0cf5XAxNzFaAo",
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      query: "연봉 인상",
      limit: 10,
      match_threshold: 0.3
    })
  }
);

const data = await response.json();
console.log(`찾은 문서: ${data.count}개`);
console.log(`태그 매칭: ${data.stats.tag_matches}개`);
```

### 에러 응답

```json
{
  "success": false,
  "error": "Query parameter is required"
}
```

**에러 코드**:
- `400`: 잘못된 요청 (query 누락)
- `500`: 서버 오류

---

## 💾 Save API

### 엔드포인트
```
POST https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/save
```

### 요청 형식

```json
{
  "content": "저장할 내용",
  "title": "문서 제목 (선택)",
  "tags": ["태그1", "태그2"],
  "content_type": "markdown",
  "skip_duplicate_check": false
}
```

### 파라미터

| 파라미터 | 타입 | 필수 | 기본값 | 설명 |
|---------|------|------|--------|------|
| `content` | string | ✅ | - | 저장할 문서 내용 (빈 문자열 불가) |
| `title` | string | ❌ | 자동추출 | 문서 제목 |
| `tags` | string[] | ❌ | 자동추출 | 태그 목록 |
| `content_type` | string | ❌ | 자동감지 | `text`, `markdown`, `json` |
| `skip_duplicate_check` | boolean | ❌ | false | 중복 확인 건너뛰기 |

### 자동 추출 기능

#### 제목 자동 추출 (우선순위)
1. `providedTitle` (사용자 제공)
2. Markdown 헤더 (`# 제목`)
3. YAML frontmatter (`title: 제목`)
4. 첫 번째 비어있지 않은 줄 (최대 100자)
5. 첫 50자 사용

#### 태그 자동 추출
- **YAML frontmatter**: `tags: [tag1, tag2]` 또는 리스트 형식
- **해시태그**: `#태그` 형식
- **내용 기반**:
  - 코드 블록 있으면: `코드`
  - 날짜 패턴: `날짜기록`
  - 회의/미팅: `회의록`
  - todo/할일: `할일`
  - 메모/노트: `메모`

#### 콘텐츠 타입 자동 감지
1. JSON 파싱 시도 → `json`
2. Markdown 마커 감지 → `markdown`
3. 기본값 → `text`

### 응답 형식 (성공)

```json
{
  "success": true,
  "document_id": "abc-123-def-456",
  "title": "문서 제목",
  "tags": ["태그1", "태그2"],
  "content_type": "markdown",
  "duration_ms": 2340
}
```

### 응답 형식 (중복 감지)

```json
{
  "success": false,
  "is_duplicate": true,
  "duplicate_id": "existing-doc-id",
  "error": "A very similar document already exists",
  "duration_ms": 1850
}
```

**중복 기준**: 벡터 유사도 ≥ 0.95

### cURL 예시

```bash
curl -X POST "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/save" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVvdWhvY25remVwenNxZHp2dW5uIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI5MjgwNzQsImV4cCI6MjA3ODUwNDA3NH0.scc_50PfeKB6_JERab_beYwBQGKC-U0cf5XAxNzFaAo" \
  -H "Content-Type: application/json" \
  -d '{
    "content": "# React 성능 최적화\n\nuseMemo를 사용하세요...",
    "tags": ["react", "성능"]
  }'
```

### JavaScript 예시

```javascript
const response = await fetch(
  "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/save",
  {
    method: "POST",
    headers: {
      "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVvdWhvY25remVwenNxZHp2dW5uIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI5MjgwNzQsImV4cCI6MjA3ODUwNDA3NH0.scc_50PfeKB6_JERab_beYwBQGKC-U0cf5XAxNzFaAo",
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      content: "# React 성능 최적화\n\nuseMemo를 사용하세요...",
      tags: ["react", "성능"]
    })
  }
);

const data = await response.json();
if (data.success) {
  console.log(`저장 완료: ${data.document_id}`);
  console.log(`제목: ${data.title}`);
  console.log(`태그: ${data.tags.join(", ")}`);
}
```

### 에러 응답

```json
{
  "success": false,
  "error": "Content is required",
  "duration_ms": 50
}
```

**에러 코드**:
- `400`: 잘못된 요청 (content 누락)
- `409`: 중복 문서 감지
- `500`: 서버 오류

---

## 🔧 고급 기능

### 1. 재시도 로직 (Save Function)

Save Function은 자동으로 실패 시 재시도합니다:
- **최대 재시도**: 3회
- **백오프 전략**: 지수 백오프 (1초, 2초, 4초)
- **타임아웃**: OpenAI API 10초

### 2. 구조화된 로깅

모든 로그는 JSON 형식으로 출력됩니다:

```json
{
  "timestamp": "2025-01-13T10:00:00Z",
  "level": "info",
  "message": "Save request received",
  "requestId": "abc-123",
  "method": "POST"
}
```

**로그 레벨**:
- `info`: 일반 정보
- `warn`: 경고 (재시도, 중복 등)
- `error`: 오류

### 3. Database Functions

#### match_documents
Search API가 내부적으로 사용하는 함수:

```sql
match_documents(
  query_embedding VECTOR(1536),
  query_text TEXT,
  match_threshold FLOAT,
  match_count INT
)
```

**기능**:
- 벡터 유사도 검색
- 키워드 검색 (Full-Text Search)
- 태그 매칭
- 하이브리드 점수 계산

---

## 📊 성능 및 제한사항

### 응답 시간
| API | 평균 | 최대 |
|-----|------|------|
| Search | 2-3초 | 5초 |
| Save | 2-4초 | 15초 |

**영향 요인**:
- OpenAI API 응답 시간
- Database 쿼리 복잡도
- 문서 크기

### 제한사항
| 항목 | 제한 |
|-----|------|
| 문서 크기 | 제한 없음 (권장 1MB 이하) |
| 태그 개수 | 제한 없음 |
| 검색 결과 | 설정 가능 (`limit` 파라미터) |
| 동시 요청 | Supabase Edge Functions 제한 |

### Rate Limiting
- **Supabase 무료 플랜**: 500,000 호출/월
- **Pro 플랜**: 2,000,000 호출/월

---

## 🔒 보안

### 인증 방식
- **Anon Key 사용**: 현재 JWT 검증 비활성화
- **CORS**: 모든 origin 허용 (`*`)

### 권장 사항
프로덕션 환경에서는:
1. JWT 검증 활성화
2. CORS origin 제한
3. Rate Limiting 구현
4. 입력 검증 강화

---

## 🔄 Update API

### 엔드포인트
```
POST https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/update
```

### 요청 형식

```json
{
  "document_id": "abc-123-def",
  "title": "새 제목",
  "content": "수정된 내용",
  "tags": ["태그1", "태그2"],
  "regenerate_embedding": true
}
```

### 파라미터

| 파라미터 | 타입 | 필수 | 설명 |
|---------|------|------|------|
| `document_id` | string | ✅ | 수정할 문서 ID |
| `title` | string | ❌ | 새 제목 |
| `content` | string | ❌ | 새 내용 |
| `tags` | string[] | ❌ | 새 태그 목록 (기존 태그 대체) |
| `regenerate_embedding` | boolean | ❌ | 임베딩 재생성 (기본: content 변경 시 자동) |

**주의**: 최소 하나 이상의 필드가 제공되어야 합니다.

### 응답 형식

```json
{
  "success": true,
  "document_id": "abc-123-def",
  "title": "새 제목",
  "content_type": "markdown",
  "tags": ["태그1", "태그2"],
  "embedding_updated": true,
  "duration_ms": 2100
}
```

### cURL 예시

```bash
curl -X POST "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/update" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..." \
  -H "Content-Type: application/json" \
  -d '{
    "document_id": "abc-123-def",
    "title": "수정된 제목",
    "tags": ["업데이트", "완료"]
  }'
```

---

## 🗑️ Delete API

### 엔드포인트
```
POST https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/delete
```

### 요청 형식

```json
{
  "document_id": "abc-123-def",
  "confirm": true
}
```

### 파라미터

| 파라미터 | 타입 | 필수 | 설명 |
|---------|------|------|------|
| `document_id` | string | ✅ | 삭제할 문서 ID |
| `confirm` | boolean | ✅ | 삭제 확인 (안전장치) |

**주의**: `confirm: true` 없이는 삭제되지 않습니다. 삭제는 복구할 수 없습니다.

### 응답 형식

```json
{
  "success": true,
  "deleted_document": {
    "id": "abc-123-def",
    "title": "삭제된 문서",
    "content_type": "markdown",
    "tags": ["태그1"],
    "created_at": "2025-01-10T10:00:00Z",
    "updated_at": "2025-01-12T15:00:00Z"
  },
  "message": "Document deleted successfully. This action cannot be undone.",
  "duration_ms": 350
}
```

### cURL 예시

```bash
curl -X POST "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/delete" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..." \
  -H "Content-Type: application/json" \
  -d '{
    "document_id": "abc-123-def",
    "confirm": true
  }'
```

---

## 📋 List API

### 엔드포인트
```
POST https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/list
```

### 요청 형식

```json
{
  "limit": 20,
  "offset": 0,
  "tag": "회의록",
  "content_type": "markdown",
  "order_by": "created_at",
  "ascending": false
}
```

### 파라미터

| 파라미터 | 타입 | 필수 | 기본값 | 설명 |
|---------|------|------|--------|------|
| `limit` | number | ❌ | 20 | 결과 개수 (1-100) |
| `offset` | number | ❌ | 0 | 건너뛸 개수 (페이지네이션) |
| `tag` | string | ❌ | null | 태그 필터 |
| `content_type` | string | ❌ | null | 콘텐츠 타입 필터 |
| `order_by` | string | ❌ | created_at | 정렬 기준 (created_at, updated_at, title) |
| `ascending` | boolean | ❌ | false | 오름차순 정렬 |

### 응답 형식

```json
{
  "success": true,
  "documents": [
    {
      "id": "abc-123",
      "title": "문서 제목",
      "content_type": "markdown",
      "summary": "문서 요약",
      "created_at": "2025-01-12T10:00:00Z",
      "updated_at": "2025-01-12T10:00:00Z",
      "tags": ["태그1", "태그2"]
    }
  ],
  "pagination": {
    "limit": 20,
    "offset": 0,
    "count": 15,
    "total_count": 147,
    "has_more": true
  },
  "filters": {
    "tag": "회의록",
    "content_type": null
  },
  "sorting": {
    "order_by": "created_at",
    "ascending": false
  },
  "duration_ms": 420
}
```

### cURL 예시

```bash
curl -X POST "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/list" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..." \
  -H "Content-Type: application/json" \
  -d '{
    "limit": 10,
    "tag": "회의록",
    "order_by": "created_at",
    "ascending": false
  }'
```

---

## 📷 OCR API

### 엔드포인트
```
POST https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/ocr
```

### 요청 형식

```json
{
  "images": ["base64_image_1", "base64_image_2"],
  "title": "OCR 문서",
  "tags": ["OCR", "스캔"],
  "auto_save": true
}
```

### 파라미터

| 파라미터 | 타입 | 필수 | 기본값 | 설명 |
|---------|------|------|--------|------|
| `images` | string \| string[] | ✅ | - | Base64 인코딩된 이미지 (단일 또는 배열) |
| `title` | string | ❌ | 자동생성 | 문서 제목 |
| `tags` | string[] | ❌ | ["OCR", "Google Vision"] | 태그 목록 |
| `auto_save` | boolean | ❌ | false | sbdb에 자동 저장 여부 |

**주의**:
- 이미지는 PNG, JPG 형식의 Base64 문자열
- PDF는 이미지로 변환 후 전송 필요
- Google Vision API Key가 Supabase Secrets에 등록되어 있어야 함

### 응답 형식

```json
{
  "success": true,
  "extracted_text": "--- 페이지 1 ---\n추출된 텍스트...",
  "pages": [
    {
      "page": 1,
      "text_length": 1234,
      "has_text": true
    },
    {
      "page": 2,
      "text_length": 987,
      "has_text": true
    }
  ],
  "stats": {
    "total_pages": 2,
    "total_characters": 2221,
    "successful_pages": 2
  },
  "saved_document": {
    "id": "xyz-789",
    "title": "OCR 문서",
    "tags": ["OCR", "스캔"]
  },
  "duration_ms": 4500
}
```

**saved_document**: `auto_save: true`이고 100자 이상일 때만 포함됩니다.

### cURL 예시

```bash
# 단일 이미지 OCR (Base64는 실제로는 매우 긴 문자열)
curl -X POST "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/ocr" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..." \
  -H "Content-Type: application/json" \
  -d '{
    "images": "iVBORw0KGgoAAAANSUhEUgAA...(Base64 이미지)",
    "title": "스캔 문서",
    "auto_save": true
  }'
```

### JavaScript 예시 (파일 → Base64)

```javascript
// 파일을 Base64로 변환
async function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => {
      const base64 = reader.result.split(',')[1]
      resolve(base64)
    }
    reader.onerror = reject
    reader.readAsDataURL(file)
  })
}

// OCR 실행
const imageFile = document.querySelector('input[type="file"]').files[0]
const base64Image = await fileToBase64(imageFile)

const response = await fetch(
  'https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/ocr',
  {
    method: 'POST',
    headers: {
      'Authorization': 'Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...',
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      images: base64Image,
      title: imageFile.name,
      auto_save: true
    })
  }
)

const result = await response.json()
console.log(`추출된 텍스트: ${result.extracted_text}`)
```

---

## 🐛 문제 해결

### 1. OpenAI API 오류

**증상**: `OpenAI API error` 또는 `OpenAI API timeout`

**해결방법**:
- API Key 확인: Supabase Secrets에 `OPENAI_API_KEY` 등록 확인
- 재시도: Save Function은 자동 재시도 (3회)
- 타임아웃: 10초 후 자동 실패

### 2. 중복 문서 오류

**증상**: `A very similar document already exists` (409)

**해결방법**:
1. 기존 문서 확인 후 결정
2. 강제 저장: `skip_duplicate_check: true` 옵션 사용

### 3. Database 연결 오류

**증상**: Supabase RPC error

**해결방법**:
- Supabase 대시보드에서 Database 상태 확인
- `match_documents` 함수 존재 확인
- Service Role Key 확인

### 4. Google Vision API 오류 (OCR)

**증상**: `Google Vision API key not configured` 또는 `Vision API error`

**해결방법**:
- Supabase Secrets에 `GOOGLE_VISION_API_KEY` 등록 확인
- Google Cloud Console에서 Vision API 활성화 확인
- API Key 권한 확인 (Vision API 사용 권한)
- 무료 한도 확인 (월 1,000건)

---

## 📝 사용 예시

### 웹 AI에서 사용

**Claude.ai / ChatGPT 프롬프트**:

```
SBDB API를 사용해서 문서 검색/저장을 도와줘.

API 정보:
- Base URL: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1
- Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVvdWhvY25remVwenNxZHp2dW5uIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI5MjgwNzQsImV4cCI6MjA3ODUwNDA3NH0.scc_50PfeKB6_JERab_beYwBQGKC-U0cf5XAxNzFaAo

엔드포인트:
1. POST /search - 검색 (query, limit, match_threshold)
2. POST /save - 저장 (content, title, tags)
3. POST /update - 수정 (document_id, title, content, tags)
4. POST /delete - 삭제 (document_id, confirm)
5. POST /list - 목록 (limit, offset, tag, content_type)
6. POST /ocr - OCR (images, title, auto_save)

명령어:
- sbdb [검색어]: 검색 실행
- sbdb-save [내용]: 문서 저장
- sbdb-update [ID] [변경사항]: 문서 수정
- sbdb-delete [ID]: 문서 삭제
- sbdb-list [필터]: 문서 목록 조회
- sbdb-ocr [이미지]: OCR 텍스트 추출
```

### 검색 예시
```
사용자: sbdb 연봉 인상

AI: [API 호출 후 결과 요약]
"연봉 인상" 검색 결과:
- 총 5건 발견
- 태그 매칭: 3건
- 키워드 매칭: 4건

1. 노사협의회 회의록 (2024 Q4) - 유사도 0.87
   내용: 연봉 인상률 3.2% 결정...
```

### 저장 예시
```
사용자: sbdb-save # React 최적화\n\nuseMemo 사용법

AI: [API 호출 후 결과]
✅ 문서 저장 완료!
- ID: abc-123-def
- 제목: React 최적화 (자동 추출)
- 태그: react, 코드 (자동 추출)
- 소요 시간: 2.3초
```

---

## 🎓 다음 단계

1. **웹 AI 통합**: CLAUDE_WEB_INSTRUCTIONS.md 사용
2. **테스트**: 검색/저장 기능 확인
3. **모니터링**: Supabase 대시보드에서 로그 확인
4. **최적화**: 성능 개선 및 보안 강화

---

**모든 준비 완료! 바로 사용 가능합니다.** 🚀
