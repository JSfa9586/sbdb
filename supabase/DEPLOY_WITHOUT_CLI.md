# Supabase Dashboard에서 직접 배포하기 (CLI 없이)

Supabase CLI 설치 없이 웹 인터페이스로 Edge Function을 배포하는 방법입니다.

## 🚀 배포 단계 (5분 소요)

### 1단계: 벡터 검색 함수 생성

1. **Supabase SQL Editor 열기**:
   👉 https://supabase.com/dashboard/project/uouhocnkzepzsqdzvunn/sql/new

2. **다음 SQL 실행**:

```sql
-- 벡터 유사도 검색 함수 생성
CREATE OR REPLACE FUNCTION match_documents (
  query_embedding vector(1536),
  match_threshold float DEFAULT 0.5,
  match_count int DEFAULT 10
)
RETURNS TABLE (
  id uuid,
  title text,
  content text,
  content_type text,
  tags text[],
  created_at timestamptz,
  updated_at timestamptz,
  similarity float
)
LANGUAGE plpgsql
AS $$
BEGIN
  RETURN QUERY
  SELECT
    documents.id,
    documents.title,
    documents.content,
    documents.content_type,
    documents.tags,
    documents.created_at,
    documents.updated_at,
    1 - (documents.embedding <=> query_embedding) as similarity
  FROM documents
  WHERE 1 - (documents.embedding <=> query_embedding) > match_threshold
  ORDER BY documents.embedding <=> query_embedding
  LIMIT match_count;
END;
$$;
```

3. **Run 버튼 클릭**

4. **"Success" 메시지 확인**

### 2단계: Edge Function 생성

1. **Edge Functions 페이지 열기**:
   👉 https://supabase.com/dashboard/project/uouhocnkzepzsqdzvunn/functions

2. **"Create a new function" 클릭**

3. **Function 이름 입력**: `search`

4. **"Create function" 클릭**

### 3단계: Edge Function 코드 입력

1. **생성된 함수 클릭**

2. **Editor 탭에서 기존 코드 삭제**

3. **다음 코드 붙여넣기**:

```typescript
import { serve } from "https://deno.land/std@0.168.0/http/server.ts"
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2'

const corsHeaders = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
}

interface SearchRequest {
  query: string
  limit?: number
  match_threshold?: number
}

// OpenAI로 임베딩 생성
async function generateEmbedding(text: string): Promise<number[]> {
  const openaiApiKey = Deno.env.get('OPENAI_API_KEY')

  if (!openaiApiKey) {
    throw new Error('OPENAI_API_KEY not set')
  }

  const response = await fetch('https://api.openai.com/v1/embeddings', {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${openaiApiKey}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      model: 'text-embedding-3-small',
      input: text,
      encoding_format: 'float'
    }),
  })

  if (!response.ok) {
    const error = await response.text()
    throw new Error(`OpenAI API error: ${error}`)
  }

  const data = await response.json()
  return data.data[0].embedding
}

serve(async (req) => {
  // CORS preflight 처리
  if (req.method === 'OPTIONS') {
    return new Response('ok', { headers: corsHeaders })
  }

  try {
    // Supabase 클라이언트 생성
    const supabaseClient = createClient(
      Deno.env.get('SUPABASE_URL') ?? '',
      Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? ''
    )

    // 요청 파라미터 파싱
    const { query, limit = 10, match_threshold = 0.5 }: SearchRequest = await req.json()

    if (!query || query.trim().length === 0) {
      return new Response(
        JSON.stringify({ error: 'Query parameter is required' }),
        { status: 400, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
      )
    }

    console.log(`Searching for: "${query}" with limit: ${limit}`)

    // OpenAI로 쿼리 임베딩 생성
    const queryEmbedding = await generateEmbedding(query)
    console.log(`Generated embedding with ${queryEmbedding.length} dimensions`)

    // 벡터 유사도 검색 수행
    const { data: documents, error } = await supabaseClient.rpc('match_documents', {
      query_embedding: queryEmbedding,
      match_threshold: match_threshold,
      match_count: limit
    })

    if (error) {
      console.error('Supabase RPC error:', error)
      throw error
    }

    console.log(`Found ${documents?.length || 0} matching documents`)

    // 결과 반환
    return new Response(
      JSON.stringify({
        success: true,
        query: query,
        results: documents || [],
        count: documents?.length || 0
      }),
      {
        headers: { ...corsHeaders, 'Content-Type': 'application/json' },
        status: 200,
      }
    )
  } catch (error) {
    console.error('Error:', error)
    return new Response(
      JSON.stringify({
        success: false,
        error: error.message || 'Internal server error'
      }),
      {
        headers: { ...corsHeaders, 'Content-Type': 'application/json' },
        status: 500,
      }
    )
  }
})
```

4. **"Save" 또는 "Deploy" 버튼 클릭**

### 4단계: OpenAI API 키 설정

1. **Settings 탭 클릭**

2. **"Add secret" 클릭**

3. **Secret 추가**:
   - Name: `OPENAI_API_KEY`
   - Value: `your-openai-api-key-here`

4. **"Save" 클릭**

5. **함수 재배포**: "Deploy" 버튼 다시 클릭

## ✅ 배포 완료!

Edge Function URL:
```
https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
```

## 🧪 테스트

### PowerShell에서 테스트:

```powershell
$body = @{
    query = "연봉 인상"
    limit = 5
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search" `
  -Body $body `
  -ContentType "application/json"
```

### Claude 웹에서 테스트:

```
이 API로 노사협의회 회의록 검색해줘:
https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search

검색어: "출산장려금"
```

## 🎉 완료!

이제 Claude 웹에서 언제든지 SBDB 검색을 사용할 수 있습니다!

## 📊 모니터링

**로그 확인**:
👉 https://supabase.com/dashboard/project/uouhocnkzepzsqdzvunn/logs/edge-functions

**사용량 확인**:
👉 https://supabase.com/dashboard/project/uouhocnkzepzsqdzvunn/settings/billing

## 🔄 업데이트

코드 수정이 필요하면:
1. Edge Functions 페이지에서 함수 클릭
2. Editor 탭에서 코드 수정
3. "Deploy" 버튼 클릭

---

CLI 설치 없이 웹 인터페이스만으로 완료! 🚀
