import { serve } from "https://deno.land/std@0.168.0/http/server.ts"
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2'

const corsHeaders = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
}

// ===================================================================
// 타입 정의 (타입 안전성 개선)
// ===================================================================

interface SearchRequest {
  query: string
  limit?: number
  match_threshold?: number
}

interface SearchResult {
  id: string
  title: string
  content: string
  content_type: string
  created_at: string
  updated_at: string
  similarity: number
  tag_match: boolean
  keyword_match: boolean
  matched_tags: string[]
}

interface SearchResponse {
  success: boolean
  query: string
  results: SearchResult[]
  count: number
  stats: {
    tag_matches: number
    keyword_matches: number
    total: number
  }
  duration_ms?: number
}

interface ErrorResponse {
  success: false
  error: string
  query?: string
  duration_ms?: number
}

// ===================================================================
// 유틸리티: 구조화된 로깅
// ===================================================================

interface LogContext {
  requestId: string
  query?: string
  duration?: number
  success?: boolean
  error?: string
  resultCount?: number
  [key: string]: any
}

function log(level: 'info' | 'error' | 'warn', message: string, context?: LogContext) {
  const timestamp = new Date().toISOString()
  const logEntry = {
    timestamp,
    level,
    message,
    ...context
  }
  console.log(JSON.stringify(logEntry))
}

// ===================================================================
// 유틸리티: 지수 백오프를 사용한 재시도 로직
// ===================================================================

async function sleep(ms: number): Promise<void> {
  return new Promise(resolve => setTimeout(resolve, ms))
}

async function retryWithBackoff<T>(
  fn: () => Promise<T>,
  maxRetries: number = 3,
  baseDelay: number = 1000,
  requestId: string = 'unknown'
): Promise<T> {
  let lastError: Error | null = null

  for (let attempt = 0; attempt < maxRetries; attempt++) {
    try {
      log('info', `Attempt ${attempt + 1}/${maxRetries}`, { requestId, attempt: attempt + 1 })
      return await fn()
    } catch (error) {
      lastError = error as Error

      // 마지막 시도면 바로 에러 던지기
      if (attempt === maxRetries - 1) {
        log('error', `All ${maxRetries} attempts failed`, {
          requestId,
          error: lastError.message
        })
        throw lastError
      }

      // 지수 백오프 계산 (1초, 2초, 4초...)
      const delay = baseDelay * Math.pow(2, attempt)
      log('warn', `Attempt ${attempt + 1} failed, retrying in ${delay}ms`, {
        requestId,
        attempt: attempt + 1,
        error: lastError.message,
        nextRetryIn: delay
      })

      await sleep(delay)
    }
  }

  throw lastError || new Error('Retry failed')
}

// ===================================================================
// OpenAI API: 타임아웃과 재시도 로직 포함
// ===================================================================

async function generateEmbedding(
  text: string,
  requestId: string,
  timeout: number = 10000
): Promise<number[]> {
  const openaiApiKey = Deno.env.get('OPENAI_API_KEY')

  if (!openaiApiKey) {
    throw new Error('OPENAI_API_KEY not set')
  }

  // 재시도 로직으로 래핑
  return await retryWithBackoff(async () => {
    const controller = new AbortController()
    const timeoutId = setTimeout(() => controller.abort(), timeout)

    try {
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
        signal: controller.signal
      })

      clearTimeout(timeoutId)

      if (!response.ok) {
        const error = await response.text()
        throw new Error(`OpenAI API error (${response.status}): ${error}`)
      }

      const data = await response.json()
      return data.data[0].embedding
    } catch (error) {
      clearTimeout(timeoutId)

      if (error.name === 'AbortError') {
        throw new Error(`OpenAI API timeout after ${timeout}ms`)
      }

      throw error
    }
  }, 3, 1000, requestId)
}

// ===================================================================
// 메인 핸들러
// ===================================================================

serve(async (req) => {
  const startTime = Date.now()
  const requestId = crypto.randomUUID()

  // CORS preflight 처리
  if (req.method === 'OPTIONS') {
    return new Response('ok', { headers: corsHeaders })
  }

  try {
    log('info', 'Search request received', { requestId, method: req.method })

    // Supabase 클라이언트 생성
    const supabaseClient = createClient(
      Deno.env.get('SUPABASE_URL') ?? '',
      Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? ''
    )

    // 요청 파라미터 파싱
    const { query, limit = 10, match_threshold = 0.3 }: SearchRequest = await req.json()

    log('info', 'Search parameters parsed', {
      requestId,
      query,
      limit,
      match_threshold
    })

    // 쿼리 검증
    if (!query || query.trim().length === 0) {
      log('warn', 'Empty query received', { requestId })

      const errorResponse: ErrorResponse = {
        success: false,
        error: 'Query parameter is required',
        duration_ms: Date.now() - startTime
      }

      return new Response(
        JSON.stringify(errorResponse),
        { status: 400, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
      )
    }

    // OpenAI로 쿼리 임베딩 생성 (재시도 로직 포함)
    log('info', 'Generating embedding', { requestId, query })
    const queryEmbedding = await generateEmbedding(query, requestId)
    log('info', 'Embedding generated', {
      requestId,
      dimensions: queryEmbedding.length
    })

    // 태그 기반 하이브리드 검색 수행
    log('info', 'Executing search query', { requestId })
    const { data: documents, error } = await supabaseClient.rpc('match_documents', {
      query_embedding: queryEmbedding,
      query_text: query,
      match_threshold: match_threshold,
      match_count: limit
    })

    if (error) {
      log('error', 'Supabase RPC error', { requestId, error: error.message })
      throw error
    }

    // 타입 안전성: any 대신 명시적 타입 사용
    const typedDocuments = (documents || []) as SearchResult[]

    // 통계 계산
    const tagMatches = typedDocuments.filter(d => d.tag_match).length
    const keywordMatches = typedDocuments.filter(d => d.keyword_match).length

    const duration = Date.now() - startTime

    log('info', 'Search completed successfully', {
      requestId,
      query,
      resultCount: typedDocuments.length,
      tagMatches,
      keywordMatches,
      duration
    })

    // 성공 응답
    const response: SearchResponse = {
      success: true,
      query: query,
      results: typedDocuments,
      count: typedDocuments.length,
      stats: {
        tag_matches: tagMatches,
        keyword_matches: keywordMatches,
        total: typedDocuments.length
      },
      duration_ms: duration
    }

    return new Response(
      JSON.stringify(response),
      {
        headers: { ...corsHeaders, 'Content-Type': 'application/json' },
        status: 200,
      }
    )
  } catch (error) {
    const duration = Date.now() - startTime
    const errorMessage = error.message || 'Internal server error'

    log('error', 'Search failed', {
      requestId,
      error: errorMessage,
      duration
    })

    const errorResponse: ErrorResponse = {
      success: false,
      error: errorMessage,
      duration_ms: duration
    }

    return new Response(
      JSON.stringify(errorResponse),
      {
        headers: { ...corsHeaders, 'Content-Type': 'application/json' },
        status: 500,
      }
    )
  }
})
