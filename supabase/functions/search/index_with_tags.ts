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
    const { query, limit = 10, match_threshold = 0.3 }: SearchRequest = await req.json()

    if (!query || query.trim().length === 0) {
      return new Response(
        JSON.stringify({ error: 'Query parameter is required' }),
        { status: 400, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
      )
    }

    console.log(`Searching for: "${query}" with limit: ${limit}, threshold: ${match_threshold}`)

    // OpenAI로 쿼리 임베딩 생성
    const queryEmbedding = await generateEmbedding(query)
    console.log(`Generated embedding with ${queryEmbedding.length} dimensions`)

    // 태그 기반 하이브리드 검색 수행
    const { data: documents, error } = await supabaseClient.rpc('match_documents', {
      query_embedding: queryEmbedding,
      query_text: query,
      match_threshold: match_threshold,
      match_count: limit
    })

    if (error) {
      console.error('Supabase RPC error:', error)
      throw error
    }

    console.log(`Found ${documents?.length || 0} matching documents`)

    // 태그 매칭, 키워드 매칭 통계
    const tagMatches = documents?.filter((d: any) => d.tag_match).length || 0
    const keywordMatches = documents?.filter((d: any) => d.keyword_match).length || 0
    console.log(`Tag matches: ${tagMatches}, Keyword matches: ${keywordMatches}`)

    // 결과 반환
    return new Response(
      JSON.stringify({
        success: true,
        query: query,
        results: documents || [],
        count: documents?.length || 0,
        stats: {
          tag_matches: tagMatches,
          keyword_matches: keywordMatches,
          total: documents?.length || 0
        }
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
