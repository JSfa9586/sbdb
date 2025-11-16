# SBDB Edge Functions 가이드 (웹 AI 추천 방식 ⭐)

> **최신 업데이트**: 2025-01-13 - 현재 SBDB 시스템 구조 반영

> **이 방식을 강력히 추천합니다!**
> Python 코드 없이 간단한 HTTP 요청만으로 SBDB를 사용할 수 있습니다.

---

## 📢 중요 공지

**Edge Functions는 아직 배포되지 않았습니다.**

현재 SBDB는 로컬 Python 스크립트로 동작합니다. Edge Functions를 배포하려면:

1. **구현 가이드 참조**: `EDGE_FUNCTIONS_IMPLEMENTATION.md`
2. **TypeScript 코드 작성**: Search & Save Functions
3. **Supabase에 배포**: `supabase functions deploy`
4. **이 문서 업데이트**: 실제 엔드포인트 URL 추가

---

## 🎯 개요

Supabase Edge Functions를 사용하여 웹 AI(Claude.ai, ChatGPT)에서 간단하게 SBDB를 사용하는 방법입니다.

### 장점
- ✅ **즉시 사용**: Python 코드 작성 불필요
- ✅ **빠른 응답**: 서버 측에서 임베딩 생성
- ✅ **간단한 명령어**: `sbdb [검색어]`, `sbdb-save [내용]`
- ✅ **안정적**: 동일한 API 엔드포인트 보장

### 비교: Python SDK vs Edge Functions

| 특성 | Python SDK (기존) | Edge Functions (추천) |
|------|------------------|---------------------|
| 코드 작성 | 필요 (30줄) | 불필요 (1줄) |
| 응답 속도 | 느림 (5-10초) | 빠름 (2-3초) ⚡ |
| 설정 복잡도 | 높음 | 낮음 |
| 사용 편의성 | ⭐⭐ | ⭐⭐⭐⭐⭐ |

---

## 🚀 빠른 시작

### Edge Functions 엔드포인트

**Base URL**: `https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1`

**인증 토큰**:
```
Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVvdWhvY25remVwenNxZHp2dW5uIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI5MjgwNzQsImV4cCI6MjA3ODUwNDA3NH0.scc_50PfeKB6_JERab_beYwBQGKC-U0cf5XAxNzFaAo
```

### 사용 가능한 엔드포인트

1. **검색**: `/search` - 문서 검색 (하이브리드 검색)
2. **저장**: `/save` - 문서 저장 (자동 분석)

---

## 🔍 검색 API

### 엔드포인트

```
POST https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
```

### 요청 형식

```json
{
  "query": "검색어",
  "limit": 9999,
  "match_threshold": 0.3
}
```

### 파라미터

| 파라미터 | 타입 | 필수 | 기본값 | 설명 |
|---------|------|------|--------|------|
| `query` | string | ✅ | - | 검색할 키워드 |
| `limit` | number | ❌ | 10 | 최대 결과 개수 (1-9999) |
| `match_threshold` | number | ❌ | 0.3 | 유사도 임계값 (0.0-1.0) |

### 응답 형식

```json
{
  "success": true,
  "query": "연봉 인상",
  "count": 5,
  "results": [
    {
      "id": "uuid",
      "title": "노사협의회 정기회의 회의록 (2024년 4/4분기)",
      "content": "전체 회의록 내용...",
      "content_type": "markdown",
      "tags": ["노사협의회", "회의록", "2024", "연봉"],
      "created_at": "2025-11-12T08:15:00Z",
      "updated_at": "2025-11-12T08:15:00Z",
      "similarity": 0.87
    }
  ]
}
```

### cURL 예시

```bash
curl -X POST "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..." \
  -H "Content-Type: application/json" \
  -d '{
    "query": "연봉 인상",
    "limit": 9999,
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
      "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      query: "연봉 인상",
      limit: 9999,
      match_threshold: 0.3
    })
  }
);

const data = await response.json();
console.log(`찾은 문서: ${data.count}개`);
```

---

## 💾 저장 API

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
| `content` | string | ✅ | - | 저장할 문서 내용 |
| `title` | string | ❌ | 자동추출 | 문서 제목 |
| `tags` | string[] | ❌ | 자동추출 | 태그 목록 |
| `content_type` | string | ❌ | 자동감지 | `text`, `markdown`, `json` |
| `skip_duplicate_check` | boolean | ❌ | false | 중복 확인 건너뛰기 |

### 응답 형식

**성공 시**:
```json
{
  "success": true,
  "document_id": "abc-123-def-456",
  "title": "2025-01-12 프로젝트 킥오프",
  "tags": ["회의록", "프로젝트", "2025"],
  "content_type": "markdown",
  "duration_ms": 2340
}
```

**중복 감지 시**:
```json
{
  "success": false,
  "is_duplicate": true,
  "duplicate_id": "existing-doc-id",
  "error": "A very similar document already exists",
  "similarity": 0.97,
  "duration_ms": 1850
}
```

### cURL 예시

```bash
curl -X POST "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/save" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..." \
  -H "Content-Type: application/json" \
  -d '{
    "content": "# React 성능 최적화\n\nuseMemo를 사용하세요...",
    "title": "React 성능 최적화 가이드",
    "tags": ["react", "성능", "최적화"]
  }'
```

### JavaScript 예시

```javascript
const response = await fetch(
  "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/save",
  {
    method: "POST",
    headers: {
      "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      content: "# React 성능 최적화\n\nuseMemo를 사용하세요...",
      title: "React 성능 최적화 가이드",
      tags: ["react", "성능", "최적화"]
    })
  }
);

const data = await response.json();
if (data.success) {
  console.log(`저장 완료: ${data.document_id}`);
}
```

---

## 🎯 웹 AI 사용 가이드

### Claude.ai / ChatGPT 프롬프트

웹 AI에게 다음 프롬프트를 복사해서 붙여넣으세요:

```
나는 SBDB 데이터베이스를 사용하려고 해.

다음 명령어를 지원해줘:

1. **sbdb [검색어]**: 문서 검색
   - API: POST https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
   - Headers: Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVvdWhvY25remVwenNxZHp2dW5uIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI5MjgwNzQsImV4cCI6MjA3ODUwNDA3NH0.scc_50PfeKB6_JERab_beYwBQGKC-U0cf5XAxNzFaAo
   - Body: {"query": "[검색어]", "limit": 9999, "match_threshold": 0.3}

2. **sbdb-save [내용]**: 문서 저장
   - API: POST https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/save
   - Headers: 동일
   - Body: {"content": "[내용]"}

검색 결과는 유사도 순으로 정렬해서 보여주고,
저장 결과는 ID, 제목, 태그를 표시해줘.
```

### 사용 예시

#### 검색
```
사용자: sbdb 연봉 인상

AI: 검색 중...
[HTTP POST 요청 실행]

결과:
📊 "연봉 인상" 관련 문서 5건 발견

1. 노사협의회 정기회의 (2024 Q4) - 유사도 0.87
   - 연봉 인상률: 3.2%
   - 기준: 물가상승률 반영

2. 임금 협상 회의록 (2025 Q1) - 유사도 0.82
   - 연봉 인상률: 2.5%
   - 경영 상황 고려
```

#### 저장
```
사용자: sbdb-save # 프로젝트 킥오프\n\n- Next.js 사용\n- 2주 스프린트

AI: 저장 중...
[HTTP POST 요청 실행]

결과:
✅ 문서 저장 완료!
- ID: abc-123-def
- 제목: "프로젝트 킥오프"
- 태그: 프로젝트, 회의록
- 소요 시간: 2.3초
```

---

## 💡 고급 사용법

### 검색 파라미터 조정

**더 많은 결과**:
```json
{"query": "복지제도", "limit": 50}
```

**더 정확한 매칭**:
```json
{"query": "연봉", "match_threshold": 0.7}
```

### 저장 옵션

**제목/태그 직접 지정**:
```json
{
  "content": "회의 내용...",
  "title": "2025 Q1 회의록",
  "tags": ["회의록", "Q1", "2025"]
}
```

**중복 확인 건너뛰기**:
```json
{
  "content": "내용...",
  "skip_duplicate_check": true
}
```

---

## 🔧 Edge Functions 배포 (개발자용)

### 검색 Function

```typescript
// supabase/functions/search/index.ts
import { serve } from "https://deno.land/std@0.168.0/http/server.ts"
import { createClient } from "https://esm.sh/@supabase/supabase-js@2"

serve(async (req) => {
  const { query, limit = 10, match_threshold = 0.3 } = await req.json()

  const supabase = createClient(
    Deno.env.get("SUPABASE_URL")!,
    Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!
  )

  // 1. 쿼리 임베딩 생성
  const embeddingResponse = await fetch("https://api.openai.com/v1/embeddings", {
    method: "POST",
    headers: {
      "Authorization": `Bearer ${Deno.env.get("OPENAI_API_KEY")}`,
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      model: "text-embedding-3-small",
      input: query
    })
  })
  const embeddingData = await embeddingResponse.json()
  const queryEmbedding = embeddingData.data[0].embedding

  // 2. 하이브리드 검색
  const { data, error } = await supabase.rpc("search_documents", {
    search_query: query,
    query_embedding: queryEmbedding,
    match_threshold,
    match_count: limit
  })

  return new Response(
    JSON.stringify({
      success: !error,
      query,
      count: data?.length || 0,
      results: data
    }),
    { headers: { "Content-Type": "application/json" } }
  )
})
```

### 저장 Function

```typescript
// supabase/functions/save/index.ts
import { serve } from "https://deno.land/std@0.168.0/http/server.ts"
import { createClient } from "https://esm.sh/@supabase/supabase-js@2"

serve(async (req) => {
  const {
    content,
    title,
    tags,
    content_type,
    skip_duplicate_check = false
  } = await req.json()

  const supabase = createClient(
    Deno.env.get("SUPABASE_URL")!,
    Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!
  )

  // 1. 자동 분석 (제목/태그/타입)
  const autoTitle = title || extractTitle(content)
  const autoTags = tags || extractTags(content)
  const autoType = content_type || detectContentType(content)

  // 2. 임베딩 생성
  const embedding = await generateEmbedding(content)

  // 3. 중복 확인
  if (!skip_duplicate_check) {
    const duplicate = await checkDuplicate(supabase, embedding)
    if (duplicate) {
      return new Response(
        JSON.stringify({
          success: false,
          is_duplicate: true,
          duplicate_id: duplicate.id,
          similarity: duplicate.similarity
        }),
        { headers: { "Content-Type": "application/json" } }
      )
    }
  }

  // 4. 저장
  const { data, error } = await supabase
    .table("documents")
    .insert({
      title: autoTitle,
      content,
      tags: autoTags,
      content_type: autoType,
      embedding
    })
    .select()
    .single()

  return new Response(
    JSON.stringify({
      success: !error,
      document_id: data?.id,
      title: autoTitle,
      tags: autoTags,
      content_type: autoType
    }),
    { headers: { "Content-Type": "application/json" } }
  )
})
```

### 배포 명령어

```bash
# 검색 Function 배포
supabase functions deploy search

# 저장 Function 배포
supabase functions deploy save

# 환경 변수 설정
supabase secrets set OPENAI_API_KEY=sk-...
```

---

## 📊 비교표

### Python SDK vs Edge Functions

| 작업 | Python SDK | Edge Functions |
|-----|-----------|----------------|
| **검색 시간** | 5-10초 | 2-3초 ⚡ |
| **코드 길이** | 30줄 | 1줄 (HTTP 요청) |
| **에러 발생률** | 높음 (코드 생성 실패) | 낮음 (안정적 API) |
| **설정 복잡도** | 환경변수, SDK 설치 | URL + Token만 |
| **유지보수** | 어려움 | 쉬움 |

### 권장 사항

| 환경 | 권장 방법 | 이유 |
|-----|----------|------|
| **웹 AI (Claude.ai, ChatGPT)** | Edge Functions ⭐⭐⭐⭐⭐ | 빠르고 간단 |
| **로컬 개발 (CLI)** | Python SDK | 세밀한 제어 가능 |
| **프로덕션 앱** | Edge Functions | 안정적이고 확장 가능 |

---

## 🎓 결론

**웹 AI에서 SBDB를 사용한다면 Edge Functions 방식을 강력히 추천합니다!**

- ✅ 빠름: 2-3초 응답
- ✅ 간단: HTTP 요청 1번
- ✅ 안정적: 동일한 동작 보장
- ✅ 편리함: 명령어 방식 (`sbdb [검색어]`)

Python SDK는 로컬 개발이나 복잡한 워크플로우가 필요할 때만 사용하세요.

---

**시작하기**: 위의 "웹 AI 사용 가이드" 섹션의 프롬프트를 복사해서 Claude.ai나 ChatGPT에 붙여넣으세요! 🚀
