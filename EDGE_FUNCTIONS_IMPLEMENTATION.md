# SBDB Edge Functions 구현 가이드

> **웹 AI에서 SBDB를 사용하기 위한 Supabase Edge Functions 구현 방법**

현재 SBDB 시스템을 Edge Functions로 래핑하여 웹 AI(Claude.ai, ChatGPT)에서 간단하게 사용할 수 있게 만듭니다.

---

## 📊 현재 SBDB 시스템 구조

### 데이터베이스 스키마

```sql
-- documents 테이블
CREATE TABLE documents (
    id UUID PRIMARY KEY,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    content_type VARCHAR(50),  -- 'text', 'markdown', 'json'
    summary TEXT,
    embedding VECTOR(1536),    -- OpenAI text-embedding-3-small
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ
);

-- tags 테이블
CREATE TABLE tags (
    id UUID PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    created_at TIMESTAMPTZ
);

-- document_tags 관계 테이블
CREATE TABLE document_tags (
    document_id UUID REFERENCES documents(id),
    tag_id UUID REFERENCES tags(id),
    PRIMARY KEY (document_id, tag_id)
);
```

### 기존 Database Functions

```sql
-- 1. search_documents: 하이브리드 검색
CREATE FUNCTION search_documents(
    search_query TEXT,
    query_embedding VECTOR(1536),
    limit_count INTEGER,
    offset_count INTEGER
) RETURNS TABLE (...);

-- 2. get_documents_by_tag: 태그 검색
CREATE FUNCTION get_documents_by_tag(
    tag_name TEXT
) RETURNS TABLE (...);

-- 3. get_or_create_tag: 태그 생성/조회
CREATE FUNCTION get_or_create_tag(
    tag_name TEXT
) RETURNS UUID;
```

### Python 스크립트 구조

- `save_document.py`: 문서 저장 + 자동 분석
- `search_documents.py`: 하이브리드 검색
- `embeddings.py`: OpenAI 임베딩 생성
- `supabase_client.py`: Supabase 연결

---

## 🚀 Edge Functions 구현

### 1. Search Function (`/search`)

#### 기능
- 사용자 쿼리를 받아 하이브리드 검색 수행
- OpenAI 임베딩 생성 → Database Function 호출
- 태그 정보 로드 및 반환

#### 구현 코드

```typescript
// supabase/functions/search/index.ts
import { serve } from "https://deno.land/std@0.168.0/http/server.ts"
import { createClient } from "https://esm.sh/@supabase/supabase-js@2"
import { corsHeaders } from "../_shared/cors.ts"

serve(async (req) => {
  // CORS 처리
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders })
  }

  try {
    const startTime = Date.now()
    const { query, limit = 9999, match_threshold = 0.3 } = await req.json()

    if (!query || typeof query !== "string") {
      return new Response(
        JSON.stringify({ success: false, error: "Query is required" }),
        { status: 400, headers: { ...corsHeaders, "Content-Type": "application/json" } }
      )
    }

    // Supabase 클라이언트 초기화
    const supabase = createClient(
      Deno.env.get("SUPABASE_URL")!,
      Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!
    )

    // 1. OpenAI 임베딩 생성
    console.log(`Generating embedding for query: "${query}"`)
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

    if (!embeddingResponse.ok) {
      throw new Error(`OpenAI API error: ${embeddingResponse.statusText}`)
    }

    const embeddingData = await embeddingResponse.json()
    const queryEmbedding = embeddingData.data[0].embedding

    // 2. Database Function으로 하이브리드 검색
    console.log(`Searching documents with threshold ${match_threshold}`)
    const { data: documents, error: searchError } = await supabase.rpc("search_documents", {
      search_query: query,
      query_embedding: queryEmbedding,
      limit_count: limit,
      offset_count: 0
    })

    if (searchError) {
      throw searchError
    }

    // 3. 각 문서의 태그 로드
    const results = await Promise.all(
      (documents || []).map(async (doc: any) => {
        const { data: tagData } = await supabase
          .table("document_tags")
          .select("tags(name)")
          .eq("document_id", doc.id)

        const tags = tagData?.map((t: any) => t.tags?.name).filter(Boolean) || []

        return {
          id: doc.id,
          title: doc.title,
          content: doc.content,
          content_type: doc.content_type,
          tags,
          created_at: doc.created_at,
          updated_at: doc.updated_at,
          similarity: doc.similarity_score
        }
      })
    )

    // 4. match_threshold 적용
    const filteredResults = results.filter(
      (doc) => !doc.similarity || doc.similarity >= match_threshold
    )

    const duration = Date.now() - startTime

    return new Response(
      JSON.stringify({
        success: true,
        query,
        count: filteredResults.length,
        results: filteredResults,
        duration_ms: duration
      }),
      {
        headers: { ...corsHeaders, "Content-Type": "application/json" }
      }
    )
  } catch (error) {
    console.error("Search error:", error)
    return new Response(
      JSON.stringify({
        success: false,
        error: error.message || "Internal server error"
      }),
      {
        status: 500,
        headers: { ...corsHeaders, "Content-Type": "application/json" }
      }
    )
  }
})
```

### 2. Save Function (`/save`)

#### 기능
- 문서 내용을 받아 자동 분석 및 저장
- 제목/태그 자동 추출
- OpenAI 임베딩 생성
- 중복 문서 감지

#### 구현 코드

```typescript
// supabase/functions/save/index.ts
import { serve } from "https://deno.land/std@0.168.0/http/server.ts"
import { createClient } from "https://esm.sh/@supabase/supabase-js@2"
import { corsHeaders } from "../_shared/cors.ts"

// 제목 자동 추출
function extractTitle(content: string, providedTitle?: string): string {
  if (providedTitle) return providedTitle.trim()

  const lines = content.split("\n")
  for (const line of lines) {
    const trimmed = line.trim()
    if (trimmed.startsWith("# ")) {
      return trimmed.substring(2).trim()
    }
    if (trimmed && !trimmed.startsWith("#")) {
      return trimmed.substring(0, 100).trim()
    }
  }

  return content.substring(0, 50).trim()
}

// 태그 자동 추출
function extractTags(content: string, title: string): string[] {
  const tags = new Set<string>()

  // Markdown 해시태그 추출
  const hashtags = content.match(/#(\w+)/g) || []
  hashtags.forEach((tag) => {
    const cleaned = tag.substring(1).toLowerCase()
    if (cleaned.length > 2) tags.add(cleaned)
  })

  // YAML frontmatter 태그 추출
  const frontmatterMatch = content.match(/^---\s*\n(.*?)\n---/s)
  if (frontmatterMatch) {
    const tagsMatch = frontmatterMatch[1].match(/tags:\s*\[(.*?)\]/)
    if (tagsMatch) {
      const yamlTags = tagsMatch[1].split(",")
      yamlTags.forEach((tag) => {
        const cleaned = tag.trim().replace(/['"]/g, "").toLowerCase()
        if (cleaned) tags.add(cleaned)
      })
    }
  }

  // 콘텐츠 기반 태그
  if (content.includes("```")) tags.add("코드")
  if (/\d{4}-\d{2}-\d{2}/.test(title)) tags.add("날짜기록")
  if (/(meeting|미팅|회의)/i.test(content)) tags.add("회의록")
  if (/(todo|task|할일)/i.test(content)) tags.add("할일")
  if (/(memo|note|메모|노트)/i.test(content)) tags.add("메모")

  return Array.from(tags)
}

// 콘텐츠 타입 감지
function detectContentType(content: string): string {
  const trimmed = content.trim()

  // JSON 체크
  if (trimmed.startsWith("{") || trimmed.startsWith("[")) {
    try {
      JSON.parse(trimmed)
      return "json"
    } catch {}
  }

  // Markdown 체크
  if (/^#+ |^- |^\* |^```|!\[|]\(/.test(trimmed)) {
    return "markdown"
  }

  return "text"
}

// 중복 문서 확인
async function checkDuplicate(
  supabase: any,
  embedding: number[],
  threshold = 0.95
): Promise<{ id: string; similarity: number } | null> {
  const { data } = await supabase.rpc("search_documents", {
    search_query: "",
    query_embedding: embedding,
    limit_count: 1,
    offset_count: 0
  })

  if (data && data.length > 0 && data[0].similarity_score >= threshold) {
    return {
      id: data[0].id,
      similarity: data[0].similarity_score
    }
  }

  return null
}

serve(async (req) => {
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders })
  }

  try {
    const startTime = Date.now()
    const {
      content,
      title: providedTitle,
      tags: providedTags,
      content_type: providedType,
      skip_duplicate_check = false
    } = await req.json()

    if (!content || typeof content !== "string") {
      return new Response(
        JSON.stringify({ success: false, error: "Content is required" }),
        { status: 400, headers: { ...corsHeaders, "Content-Type": "application/json" } }
      )
    }

    const supabase = createClient(
      Deno.env.get("SUPABASE_URL")!,
      Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!
    )

    // 1. 자동 분석
    console.log("Analyzing document...")
    const title = extractTitle(content, providedTitle)
    const tags = providedTags || extractTags(content, title)
    const contentType = providedType || detectContentType(content)
    const summary = content.substring(0, 200).trim()

    // 2. 임베딩 생성
    console.log("Generating embedding...")
    const embeddingResponse = await fetch("https://api.openai.com/v1/embeddings", {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${Deno.env.get("OPENAI_API_KEY")}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        model: "text-embedding-3-small",
        input: title + "\n\n" + content
      })
    })

    if (!embeddingResponse.ok) {
      throw new Error(`OpenAI API error: ${embeddingResponse.statusText}`)
    }

    const embeddingData = await embeddingResponse.json()
    const embedding = embeddingData.data[0].embedding

    // 3. 중복 확인
    if (!skip_duplicate_check) {
      console.log("Checking for duplicates...")
      const duplicate = await checkDuplicate(supabase, embedding)
      if (duplicate) {
        const duration = Date.now() - startTime
        return new Response(
          JSON.stringify({
            success: false,
            is_duplicate: true,
            duplicate_id: duplicate.id,
            similarity: duplicate.similarity,
            error: "A very similar document already exists",
            duration_ms: duration
          }),
          {
            status: 409,
            headers: { ...corsHeaders, "Content-Type": "application/json" }
          }
        )
      }
    }

    // 4. 문서 저장
    console.log("Saving document...")
    const { data: document, error: docError } = await supabase
      .table("documents")
      .insert({
        title,
        content,
        content_type: contentType,
        summary,
        embedding
      })
      .select()
      .single()

    if (docError) throw docError

    // 5. 태그 저장
    console.log(`Saving ${tags.length} tags...`)
    for (const tagName of tags) {
      const { data: tag } = await supabase.rpc("get_or_create_tag", {
        tag_name: tagName
      })

      if (tag) {
        await supabase.table("document_tags").insert({
          document_id: document.id,
          tag_id: tag
        })
      }
    }

    const duration = Date.now() - startTime

    return new Response(
      JSON.stringify({
        success: true,
        document_id: document.id,
        title,
        tags,
        content_type: contentType,
        duration_ms: duration
      }),
      {
        headers: { ...corsHeaders, "Content-Type": "application/json" }
      }
    )
  } catch (error) {
    console.error("Save error:", error)
    return new Response(
      JSON.stringify({
        success: false,
        error: error.message || "Internal server error"
      }),
      {
        status: 500,
        headers: { ...corsHeaders, "Content-Type": "application/json" }
      }
    )
  }
})
```

### 3. CORS 설정 (`_shared/cors.ts`)

```typescript
// supabase/functions/_shared/cors.ts
export const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type"
}
```

---

## 🔧 배포 및 설정

### 환경 변수 설정

```bash
# Supabase secrets 설정
supabase secrets set OPENAI_API_KEY=sk-...
supabase secrets set SUPABASE_URL=https://your-project.supabase.co
supabase secrets set SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
```

### 함수 배포

```bash
# Search function 배포
supabase functions deploy search --no-verify-jwt

# Save function 배포
supabase functions deploy save --no-verify-jwt
```

**주의**: `--no-verify-jwt`를 사용하면 anon key로도 호출 가능합니다.
보안이 중요한 경우 JWT 검증을 활성화하세요.

### 엔드포인트 URL

배포 후 다음 URL로 접근할 수 있습니다:

```
https://your-project.supabase.co/functions/v1/search
https://your-project.supabase.co/functions/v1/save
```

---

## 📊 API 스펙

### Search API

**Endpoint**: `POST /functions/v1/search`

**Request**:
```json
{
  "query": "검색어",
  "limit": 9999,
  "match_threshold": 0.3
}
```

**Response**:
```json
{
  "success": true,
  "query": "검색어",
  "count": 5,
  "results": [
    {
      "id": "uuid",
      "title": "문서 제목",
      "content": "문서 내용",
      "content_type": "markdown",
      "tags": ["태그1", "태그2"],
      "created_at": "2025-01-12T10:00:00Z",
      "updated_at": "2025-01-12T10:00:00Z",
      "similarity": 0.87
    }
  ],
  "duration_ms": 2340
}
```

### Save API

**Endpoint**: `POST /functions/v1/save`

**Request**:
```json
{
  "content": "저장할 내용",
  "title": "문서 제목 (선택)",
  "tags": ["태그1", "태그2"],
  "content_type": "markdown",
  "skip_duplicate_check": false
}
```

**Response (성공)**:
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

**Response (중복)**:
```json
{
  "success": false,
  "is_duplicate": true,
  "duplicate_id": "existing-doc-id",
  "similarity": 0.97,
  "error": "A very similar document already exists",
  "duration_ms": 1850
}
```

---

## 🧪 테스트

### cURL로 테스트

```bash
# 검색 테스트
curl -X POST "https://your-project.supabase.co/functions/v1/search" \
  -H "Authorization: Bearer YOUR_ANON_KEY" \
  -H "Content-Type: application/json" \
  -d '{"query": "연봉 인상", "limit": 10}'

# 저장 테스트
curl -X POST "https://your-project.supabase.co/functions/v1/save" \
  -H "Authorization: Bearer YOUR_ANON_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "content": "# 테스트 문서\n\n이것은 테스트입니다.",
    "tags": ["테스트"]
  }'
```

---

## 💰 비용 및 성능

### OpenAI API 비용
- **Embedding**: ~$0.02 / 1M 토큰
- 문서 저장: ~500 토큰 → $0.00001
- 검색 쿼리: ~10 토큰 → $0.0000002

### Supabase Edge Functions
- **무료 플랜**: 500,000 호출/월
- **Pro 플랜**: $25/월 (2,000,000 호출)

### 예상 응답 시간
- **검색**: 2-3초 (임베딩 생성 + DB 조회)
- **저장**: 2-4초 (분석 + 임베딩 + DB 저장)

---

## 🔒 보안 고려사항

### 1. JWT 검증 활성화

프로덕션 환경에서는 JWT 검증을 활성화하세요:

```typescript
// JWT 검증 코드 추가
import { createClient } from "https://esm.sh/@supabase/supabase-js@2"

serve(async (req) => {
  const authHeader = req.headers.get("Authorization")
  if (!authHeader) {
    return new Response("Unauthorized", { status: 401 })
  }

  const supabase = createClient(
    Deno.env.get("SUPABASE_URL")!,
    Deno.env.get("SUPABASE_ANON_KEY")!,
    { global: { headers: { Authorization: authHeader } } }
  )

  const { data: { user }, error } = await supabase.auth.getUser()
  if (error || !user) {
    return new Response("Unauthorized", { status: 401 })
  }

  // ... 나머지 로직
})
```

### 2. Rate Limiting

과도한 호출을 방지하기 위한 Rate Limiting:

```typescript
// Supabase Edge Functions에 내장된 rate limiting 사용
// 또는 Upstash Redis를 사용한 커스텀 rate limiting
```

### 3. 입력 검증

```typescript
// 입력 크기 제한
if (content.length > 1000000) {  // 1MB
  return new Response("Content too large", { status: 413 })
}

// SQL Injection 방지 (Supabase가 자동으로 처리하지만 추가 검증)
if (/<script|javascript:/i.test(content)) {
  return new Response("Invalid content", { status: 400 })
}
```

---

## 📈 모니터링

### Supabase 대시보드

- Edge Functions → Logs
- Database → Query Performance
- API → Usage Stats

### 커스텀 로깅

```typescript
console.log(`[${new Date().toISOString()}] Search query: "${query}"`)
console.log(`[${new Date().toISOString()}] Results: ${results.length}`)
console.log(`[${new Date().toISOString()}] Duration: ${duration}ms`)
```

---

## 🚀 다음 단계

1. **Edge Functions 배포**
   ```bash
   supabase functions deploy search
   supabase functions deploy save
   ```

2. **웹 AI 지침 업데이트**
   - CLAUDE_WEB_INSTRUCTIONS.md에 실제 엔드포인트 URL 추가
   - API 테스트 후 예시 업데이트

3. **성능 최적화**
   - 임베딩 캐싱 구현
   - 검색 결과 캐싱
   - Database 인덱스 최적화

4. **기능 확장**
   - OCR 처리 Edge Function 추가
   - 문서 업데이트/삭제 Edge Function 추가
   - 태그 관리 Edge Function 추가

---

이 가이드를 따라 Edge Functions를 배포하면 웹 AI에서 간단한 HTTP 요청만으로 SBDB를 사용할 수 있습니다! 🎉
