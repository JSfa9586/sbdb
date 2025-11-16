# Supabase Dashboard를 통한 배포 가이드

> **배포 방법**: Supabase Dashboard에서 직접 Edge Functions 생성 및 배포

---

## 📋 배포 순서

### 1단계: Google Vision API Key 등록 (OCR용)

1. **Supabase Dashboard** 접속: https://supabase.com/dashboard
2. 프로젝트 선택: `uouhocnkzepzsqdzvunn`
3. 좌측 메뉴에서 **Project Settings** (톱니바퀴 아이콘) 클릭
4. **Edge Functions** → **Secrets** 탭 클릭
5. "New Secret" 버튼 클릭
6. 다음 내용 입력:
   - **Name**: `GOOGLE_VISION_API_KEY`
   - **Value**: `AIzaSy...` (본인의 Google Vision API Key)
7. "Save" 버튼 클릭

**Google Vision API Key 발급 방법** (아직 없다면):
- Google Cloud Console: https://console.cloud.google.com
- API 및 서비스 → 라이브러리
- "Cloud Vision API" 검색 및 활성화
- 사용자 인증 정보 → API 키 만들기

---

### 2단계: Update Function 배포

1. 좌측 메뉴에서 **Edge Functions** 클릭
2. 우측 상단 **"Create a new function"** 버튼 클릭
3. Function 설정:
   - **Name**: `update`
   - **Verify JWT**: **체크 해제** (중요!)
4. **Code 에디터**에 다음 코드 복사/붙여넣기:

```typescript
/**
 * Update Edge Function
 * 문서 업데이트 (제목/내용/태그 수정)
 */

import { createClient } from 'https://esm.sh/@supabase/supabase-js@2'

// CORS 헤더
const corsHeaders = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
}

// OpenAI API 호출 (임베딩 생성)
async function generateEmbedding(text: string, apiKey: string): Promise<number[]> {
  const response = await fetch('https://api.openai.com/v1/embeddings', {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${apiKey}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      model: 'text-embedding-3-small',
      input: text,
    }),
  })

  if (!response.ok) {
    const error = await response.text()
    throw new Error(`OpenAI API error: ${error}`)
  }

  const data = await response.json()
  return data.data[0].embedding
}

// 로깅 유틸리티
function log(level: string, message: string, data?: any) {
  const logEntry = {
    timestamp: new Date().toISOString(),
    level,
    message,
    ...data
  }
  console.log(JSON.stringify(logEntry))
}

Deno.serve(async (req) => {
  // CORS preflight 처리
  if (req.method === 'OPTIONS') {
    return new Response(null, { headers: corsHeaders })
  }

  const startTime = Date.now()

  try {
    // 요청 파싱
    const {
      document_id,
      title,
      content,
      tags,
      regenerate_embedding
    } = await req.json()

    log('info', 'Update request received', {
      document_id,
      has_title: !!title,
      has_content: !!content,
      has_tags: !!tags,
      regenerate_embedding
    })

    // 필수 파라미터 검증
    if (!document_id) {
      return new Response(
        JSON.stringify({
          success: false,
          error: 'document_id is required'
        }),
        {
          status: 400,
          headers: { ...corsHeaders, 'Content-Type': 'application/json' }
        }
      )
    }

    // 업데이트할 내용이 있는지 확인
    if (!title && !content && !tags && !regenerate_embedding) {
      return new Response(
        JSON.stringify({
          success: false,
          error: 'At least one field (title, content, tags) must be provided'
        }),
        {
          status: 400,
          headers: { ...corsHeaders, 'Content-Type': 'application/json' }
        }
      )
    }

    // Supabase 클라이언트 초기화
    const supabaseUrl = Deno.env.get('SUPABASE_URL')!
    const supabaseKey = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!
    const openaiApiKey = Deno.env.get('OPENAI_API_KEY')!

    const supabase = createClient(supabaseUrl, supabaseKey)

    // 기존 문서 조회
    const { data: existingDoc, error: fetchError } = await supabase
      .from('documents')
      .select('*')
      .eq('id', document_id)
      .single()

    if (fetchError || !existingDoc) {
      log('error', 'Document not found', { document_id, error: fetchError })
      return new Response(
        JSON.stringify({
          success: false,
          error: 'Document not found'
        }),
        {
          status: 404,
          headers: { ...corsHeaders, 'Content-Type': 'application/json' }
        }
      )
    }

    log('info', 'Existing document found', {
      title: existingDoc.title,
      content_length: existingDoc.content?.length
    })

    // 업데이트 데이터 준비
    const updateData: any = {
      updated_at: new Date().toISOString()
    }

    if (title !== undefined) {
      updateData.title = title
    }

    if (content !== undefined) {
      updateData.content = content
    }

    // 임베딩 재생성 (내용 변경 시 또는 명시적 요청 시)
    if (regenerate_embedding || content !== undefined) {
      log('info', 'Regenerating embedding')

      const embedTitle = title !== undefined ? title : existingDoc.title
      const embedContent = content !== undefined ? content : existingDoc.content
      const embedText = `${embedTitle}\n\n${embedContent}`

      try {
        const embedding = await generateEmbedding(embedText, openaiApiKey)
        updateData.embedding = embedding
        log('info', 'Embedding regenerated')
      } catch (error: any) {
        log('error', 'Failed to regenerate embedding', { error: error.message })
        return new Response(
          JSON.stringify({
            success: false,
            error: `Failed to regenerate embedding: ${error.message}`
          }),
          {
            status: 500,
            headers: { ...corsHeaders, 'Content-Type': 'application/json' }
          }
        )
      }
    }

    // 문서 업데이트
    const { data: updatedDoc, error: updateError } = await supabase
      .from('documents')
      .update(updateData)
      .eq('id', document_id)
      .select()
      .single()

    if (updateError) {
      log('error', 'Failed to update document', { error: updateError })
      return new Response(
        JSON.stringify({
          success: false,
          error: `Failed to update document: ${updateError.message}`
        }),
        {
          status: 500,
          headers: { ...corsHeaders, 'Content-Type': 'application/json' }
        }
      )
    }

    log('info', 'Document updated successfully')

    // 태그 업데이트 (제공된 경우)
    if (tags && Array.isArray(tags)) {
      log('info', 'Updating tags', { tags })

      // 기존 태그 삭제
      await supabase
        .from('document_tags')
        .delete()
        .eq('document_id', document_id)

      // 새 태그 추가
      for (const tagName of tags) {
        try {
          // 태그 조회 또는 생성
          let { data: tag, error: tagError } = await supabase
            .from('tags')
            .select('id')
            .eq('name', tagName)
            .single()

          if (tagError || !tag) {
            // 태그 생성
            const { data: newTag, error: createError } = await supabase
              .from('tags')
              .insert({ name: tagName })
              .select()
              .single()

            if (createError) {
              log('warn', 'Failed to create tag', { tagName, error: createError })
              continue
            }
            tag = newTag
          }

          // document_tags 연결
          await supabase
            .from('document_tags')
            .insert({
              document_id: document_id,
              tag_id: tag.id
            })

        } catch (error: any) {
          log('warn', 'Failed to process tag', { tagName, error: error.message })
        }
      }

      log('info', 'Tags updated successfully')
    }

    // 최종 문서 조회 (태그 포함)
    const { data: finalDoc } = await supabase
      .from('documents')
      .select(`
        *,
        document_tags (
          tags (
            name
          )
        )
      `)
      .eq('id', document_id)
      .single()

    const finalTags = finalDoc?.document_tags?.map((dt: any) => dt.tags.name) || []

    const duration = Date.now() - startTime
    log('info', 'Update completed', { duration_ms: duration })

    return new Response(
      JSON.stringify({
        success: true,
        document_id: updatedDoc.id,
        title: updatedDoc.title,
        content_type: updatedDoc.content_type,
        tags: finalTags,
        embedding_updated: !!(regenerate_embedding || content !== undefined),
        duration_ms: duration
      }),
      {
        headers: { ...corsHeaders, 'Content-Type': 'application/json' }
      }
    )

  } catch (error: any) {
    const duration = Date.now() - startTime
    log('error', 'Update failed', {
      error: error.message,
      duration_ms: duration
    })

    return new Response(
      JSON.stringify({
        success: false,
        error: error.message,
        duration_ms: duration
      }),
      {
        status: 500,
        headers: { ...corsHeaders, 'Content-Type': 'application/json' }
      }
    )
  }
})
```

5. **"Deploy"** 버튼 클릭
6. 배포 완료 확인 (Status가 "Active"로 변경)

---

### 3단계: Delete Function 배포

1. **Edge Functions** 페이지에서 다시 **"Create a new function"** 클릭
2. Function 설정:
   - **Name**: `delete`
   - **Verify JWT**: **체크 해제**
3. **Code 에디터**에 다음 코드 복사/붙여넣기:

<계속 작성 중... 파일이 너무 길어져서 나누어서 제공하겠습니다>

---

## ⏭️ 다음 단계

위 가이드를 따라서:
1. ✅ Google Vision API Key 등록
2. ✅ Update Function 배포
3. Delete Function 배포 (코드 아래 제공)
4. List Function 배포 (코드 아래 제공)
5. OCR Function 배포 (코드 아래 제공)

각 함수의 전체 코드는 다음 위치에 있습니다:
- Update: `C:\Users\hjj\.claude\skills\sbdb\edge-functions\update\index.ts`
- Delete: `C:\Users\hjj\.claude\skills\sbdb\edge-functions\delete\index.ts`
- List: `C:\Users\hjj\.claude\skills\sbdb\edge-functions\list\index.ts`
- OCR: `C:\Users\hjj\.claude\skills\sbdb\edge-functions\ocr\index.ts`
