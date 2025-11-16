import { serve } from "https://deno.land/std@0.168.0/http/server.ts"
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2'

const corsHeaders = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
}

// ===================================================================
// 타입 정의
// ===================================================================

interface SaveRequest {
  content: string
  title?: string
  tags?: string[]
  content_type?: 'text' | 'markdown' | 'json'
  skip_duplicate_check?: boolean
}

interface SaveResponse {
  success: boolean
  document_id?: string
  title?: string
  tags?: string[]
  content_type?: string
  is_duplicate?: boolean
  duplicate_id?: string
  error?: string
  duration_ms?: number
}

interface LogContext {
  requestId: string
  [key: string]: any
}

// ===================================================================
// 유틸리티: 구조화된 로깅
// ===================================================================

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
// 유틸리티: 재시도 로직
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
      return await fn()
    } catch (error) {
      lastError = error as Error

      if (attempt === maxRetries - 1) {
        log('error', `All ${maxRetries} attempts failed`, {
          requestId,
          error: lastError.message
        })
        throw lastError
      }

      const delay = baseDelay * Math.pow(2, attempt)
      log('warn', `Attempt ${attempt + 1} failed, retrying in ${delay}ms`, {
        requestId,
        error: lastError.message
      })

      await sleep(delay)
    }
  }

  throw lastError || new Error('Retry failed')
}

// ===================================================================
// OpenAI 임베딩 생성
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
// 제목 추출
// ===================================================================

function extractTitle(content: string, providedTitle?: string): string {
  if (providedTitle && providedTitle.trim().length > 0) {
    return providedTitle.trim()
  }

  // Markdown 헤더에서 추출 (# 제목)
  const headerMatch = content.match(/^#\s+(.+)$/m)
  if (headerMatch) {
    return headerMatch[1].trim()
  }

  // YAML frontmatter에서 추출
  const frontmatterMatch = content.match(/^---\n[\s\S]*?title:\s*["']?(.+?)["']?\n[\s\S]*?---/m)
  if (frontmatterMatch) {
    return frontmatterMatch[1].trim()
  }

  // 첫 번째 비어있지 않은 줄 사용
  const firstLine = content.split('\n').find(line => line.trim().length > 0)
  if (firstLine) {
    // Markdown 기호 제거
    const cleaned = firstLine.replace(/^[#\-*>\s]+/, '').trim()
    if (cleaned.length > 0) {
      return cleaned.substring(0, 100) // 최대 100자
    }
  }

  // 첫 50자 사용
  return content.substring(0, 50).trim() || '제목 없음'
}

// ===================================================================
// 태그 추출
// ===================================================================

function extractTags(content: string, providedTags?: string[]): string[] {
  const tags = new Set<string>(providedTags || [])

  // YAML frontmatter에서 태그 추출
  const frontmatterMatch = content.match(/^---\n([\s\S]*?)\n---/m)
  if (frontmatterMatch) {
    const frontmatter = frontmatterMatch[1]

    // tags: [tag1, tag2] 형식
    const arrayMatch = frontmatter.match(/tags:\s*\[([^\]]+)\]/)
    if (arrayMatch) {
      arrayMatch[1].split(',').forEach(tag => {
        const cleaned = tag.trim().replace(/["']/g, '')
        if (cleaned) tags.add(cleaned)
      })
    }

    // tags:
    //   - tag1
    //   - tag2
    const listMatch = frontmatter.match(/tags:\s*\n((?:\s*-\s*.+\n?)+)/)
    if (listMatch) {
      listMatch[1].split('\n').forEach(line => {
        const tag = line.replace(/^\s*-\s*/, '').trim().replace(/["']/g, '')
        if (tag) tags.add(tag)
      })
    }
  }

  // 해시태그 추출 (#태그)
  const hashtagMatches = content.matchAll(/#([가-힣a-zA-Z0-9_-]+)/g)
  for (const match of hashtagMatches) {
    tags.add(match[1])
  }

  // 내용 기반 자동 태그
  const lowerContent = content.toLowerCase()

  if (lowerContent.includes('```')) {
    tags.add('코드')
  }

  if (/\d{4}[-./]\d{1,2}[-./]\d{1,2}/.test(content)) {
    tags.add('날짜기록')
  }

  if (/회의|미팅|meeting/i.test(content)) {
    tags.add('회의록')
  }

  if (/todo|할일|task/i.test(content)) {
    tags.add('할일')
  }

  if (/메모|노트|note/i.test(content)) {
    tags.add('메모')
  }

  return Array.from(tags)
}

// ===================================================================
// 콘텐츠 타입 감지
// ===================================================================

function detectContentType(content: string, providedType?: string): string {
  if (providedType) {
    return providedType
  }

  // JSON 감지
  try {
    JSON.parse(content)
    return 'json'
  } catch {
    // JSON 아님
  }

  // Markdown 감지
  if (
    content.includes('#') ||
    content.includes('```') ||
    content.includes('- ') ||
    content.includes('* ') ||
    content.includes('[') && content.includes('](')
  ) {
    return 'markdown'
  }

  return 'text'
}

// ===================================================================
// 요약 생성
// ===================================================================

function generateSummary(content: string): string {
  // Markdown 포매팅 제거
  let cleaned = content
    .replace(/^---[\s\S]*?---\n/m, '') // YAML frontmatter 제거
    .replace(/^#+\s+/gm, '') // 헤더 제거
    .replace(/```[\s\S]*?```/g, '') // 코드 블록 제거
    .replace(/\[([^\]]+)\]\([^\)]+\)/g, '$1') // 링크 제거
    .replace(/[*_`]/g, '') // 포매팅 제거
    .trim()

  // 첫 200자
  if (cleaned.length <= 200) {
    return cleaned
  }

  // 문장 경계에서 자르기
  const truncated = cleaned.substring(0, 200)
  const lastPeriod = Math.max(
    truncated.lastIndexOf('.'),
    truncated.lastIndexOf('!'),
    truncated.lastIndexOf('?'),
    truncated.lastIndexOf('。')
  )

  if (lastPeriod > 100) {
    return truncated.substring(0, lastPeriod + 1)
  }

  return truncated + '...'
}

// ===================================================================
// 중복 문서 확인
// ===================================================================

async function checkDuplicate(
  supabaseClient: any,
  embedding: number[],
  requestId: string
): Promise<{ isDuplicate: boolean; duplicateId?: string }> {
  try {
    log('info', 'Checking for duplicate documents', { requestId })

    const { data: similar, error } = await supabaseClient.rpc('match_documents', {
      query_embedding: embedding,
      query_text: '',
      match_threshold: 0.95, // 95% 이상 유사도
      match_count: 1
    })

    if (error) {
      log('warn', 'Duplicate check failed, proceeding', {
        requestId,
        error: error.message
      })
      return { isDuplicate: false }
    }

    if (similar && similar.length > 0 && similar[0].similarity >= 0.95) {
      log('info', 'Duplicate document found', {
        requestId,
        duplicateId: similar[0].id,
        similarity: similar[0].similarity
      })
      return {
        isDuplicate: true,
        duplicateId: similar[0].id
      }
    }

    return { isDuplicate: false }
  } catch (error) {
    log('warn', 'Duplicate check error, proceeding', {
      requestId,
      error: error.message
    })
    return { isDuplicate: false }
  }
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
    log('info', 'Save request received', { requestId, method: req.method })

    // Supabase 클라이언트 생성
    const supabaseClient = createClient(
      Deno.env.get('SUPABASE_URL') ?? '',
      Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? ''
    )

    // 요청 파라미터 파싱
    const {
      content,
      title: providedTitle,
      tags: providedTags,
      content_type: providedType,
      skip_duplicate_check = false
    }: SaveRequest = await req.json()

    log('info', 'Save parameters parsed', {
      requestId,
      hasTitle: !!providedTitle,
      tagsCount: providedTags?.length || 0,
      contentLength: content?.length || 0
    })

    // 콘텐츠 검증
    if (!content || content.trim().length === 0) {
      const errorResponse: SaveResponse = {
        success: false,
        error: 'Content is required',
        duration_ms: Date.now() - startTime
      }

      return new Response(
        JSON.stringify(errorResponse),
        { status: 400, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
      )
    }

    // 1. 메타데이터 추출
    log('info', 'Extracting metadata', { requestId })
    const title = extractTitle(content, providedTitle)
    const tags = extractTags(content, providedTags)
    const contentType = detectContentType(content, providedType)
    const summary = generateSummary(content)

    log('info', 'Metadata extracted', {
      requestId,
      title,
      tagsCount: tags.length,
      contentType,
      summaryLength: summary.length
    })

    // 2. 임베딩 생성
    log('info', 'Generating embedding', { requestId })
    const embeddingText = `${title}\n\n${content}`
    const embedding = await generateEmbedding(embeddingText, requestId)

    log('info', 'Embedding generated', {
      requestId,
      dimensions: embedding.length
    })

    // 3. 중복 문서 확인
    if (!skip_duplicate_check) {
      const duplicateCheck = await checkDuplicate(supabaseClient, embedding, requestId)

      if (duplicateCheck.isDuplicate) {
        log('warn', 'Duplicate document detected', {
          requestId,
          duplicateId: duplicateCheck.duplicateId
        })

        const response: SaveResponse = {
          success: false,
          is_duplicate: true,
          duplicate_id: duplicateCheck.duplicateId,
          error: 'A very similar document already exists',
          duration_ms: Date.now() - startTime
        }

        return new Response(
          JSON.stringify(response),
          {
            headers: { ...corsHeaders, 'Content-Type': 'application/json' },
            status: 409, // Conflict
          }
        )
      }
    }

    // 4. 문서 저장
    log('info', 'Saving document', { requestId })

    const { data: document, error: insertError } = await supabaseClient
      .from('documents')
      .insert({
        title,
        content,
        content_type: contentType,
        summary,
        embedding
      })
      .select()
      .single()

    if (insertError) {
      log('error', 'Document insert failed', {
        requestId,
        error: insertError.message
      })
      throw insertError
    }

    const documentId = document.id

    log('info', 'Document saved', { requestId, documentId })

    // 5. 태그 저장
    if (tags.length > 0) {
      log('info', 'Saving tags', { requestId, tagsCount: tags.length })

      for (const tagName of tags) {
        // 태그 생성 또는 가져오기
        const { data: tag, error: tagError } = await supabaseClient
          .from('tags')
          .upsert({ name: tagName }, { onConflict: 'name' })
          .select()
          .single()

        if (!tagError && tag) {
          // 문서-태그 연결
          await supabaseClient
            .from('document_tags')
            .insert({
              document_id: documentId,
              tag_id: tag.id
            })
        }
      }

      log('info', 'Tags saved', { requestId })
    }

    const duration = Date.now() - startTime

    log('info', 'Save completed successfully', {
      requestId,
      documentId,
      duration
    })

    // 성공 응답
    const response: SaveResponse = {
      success: true,
      document_id: documentId,
      title,
      tags,
      content_type: contentType,
      duration_ms: duration
    }

    return new Response(
      JSON.stringify(response),
      {
        headers: { ...corsHeaders, 'Content-Type': 'application/json' },
        status: 201, // Created
      }
    )
  } catch (error) {
    const duration = Date.now() - startTime
    const errorMessage = error.message || 'Internal server error'

    log('error', 'Save failed', {
      requestId,
      error: errorMessage,
      duration
    })

    const errorResponse: SaveResponse = {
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
