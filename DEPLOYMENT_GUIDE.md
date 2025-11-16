# SBDB Edge Functions 배포 가이드

> **목적**: 새로 구현한 4개의 Edge Functions (update, delete, list, ocr)를 Supabase에 배포하는 방법

---

## 📋 배포 전 체크리스트

### ✅ 이미 완료된 것
- [x] Search Edge Function (배포됨)
- [x] Save Edge Function (배포됨)

### 🆕 새로 배포할 Functions
- [ ] Update Edge Function
- [ ] Delete Edge Function
- [ ] List Edge Function
- [ ] OCR Edge Function

### 🔑 필수 환경 변수

다음 Secrets가 Supabase에 등록되어 있어야 합니다:

```bash
OPENAI_API_KEY=sk-...
SUPABASE_URL=https://uouhocnkzepzsqdzvunn.supabase.co
SUPABASE_SERVICE_ROLE_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
GOOGLE_VISION_API_KEY=AIzaSy...  # OCR용 (새로 추가 필요)
```

---

## 🚀 배포 단계

### 1. 파일 구조 확인

현재 구조:
```
edge-functions/
├── _shared/
│   └── cors.ts          # CORS 헤더 (기존)
├── search/
│   └── index.ts         # ✅ 배포됨
├── save/
│   └── index.ts         # ✅ 배포됨
├── update/
│   └── index.ts         # 🆕 새로 구현
├── delete/
│   └── index.ts         # 🆕 새로 구현
├── list/
│   └── index.ts         # 🆕 새로 구현
└── ocr/
    └── index.ts         # 🆕 새로 구현
```

### 2. Google Vision API Key 등록 (OCR용)

```bash
# Google Vision API Key를 Supabase Secrets에 등록
supabase secrets set GOOGLE_VISION_API_KEY=AIzaSy...
```

**Google Vision API Key 발급 방법**:
1. Google Cloud Console (https://console.cloud.google.com) 접속
2. 프로젝트 선택 또는 생성
3. "API 및 서비스" → "라이브러리"
4. "Cloud Vision API" 검색 및 활성화
5. "사용자 인증 정보" → "사용자 인증 정보 만들기" → "API 키"
6. API 키 복사

### 3. Edge Functions 배포

#### 3.1 Update Function 배포

```bash
supabase functions deploy update --no-verify-jwt
```

**예상 출력**:
```
Deploying Function update...
✓ Function update deployed successfully
URL: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/update
```

#### 3.2 Delete Function 배포

```bash
supabase functions deploy delete --no-verify-jwt
```

#### 3.3 List Function 배포

```bash
supabase functions deploy list --no-verify-jwt
```

#### 3.4 OCR Function 배포

```bash
supabase functions deploy ocr --no-verify-jwt
```

### 4. 배포 검증

각 함수가 배포되었는지 확인:

```bash
supabase functions list
```

**예상 출력**:
```
┌────────┬─────────────┬─────────────┬──────────┐
│ NAME   │ STATUS      │ VERSION     │ UPDATED  │
├────────┼─────────────┼─────────────┼──────────┤
│ search │ active      │ v1          │ 2025-... │
│ save   │ active      │ v1          │ 2025-... │
│ update │ active      │ v1          │ 2025-... │
│ delete │ active      │ v1          │ 2025-... │
│ list   │ active      │ v1          │ 2025-... │
│ ocr    │ active      │ v1          │ 2025-... │
└────────┴─────────────┴─────────────┴──────────┘
```

---

## 🧪 배포 후 테스트

### Test 1: Update API

```bash
curl -X POST "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/update" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVvdWhvY25remVwenNxZHp2dW5uIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI5MjgwNzQsImV4cCI6MjA3ODUwNDA3NH0.scc_50PfeKB6_JERab_beYwBQGKC-U0cf5XAxNzFaAo" \
  -H "Content-Type: application/json" \
  -d '{
    "document_id": "기존-문서-ID",
    "title": "테스트 제목 수정"
  }'
```

**예상 응답**:
```json
{
  "success": true,
  "document_id": "기존-문서-ID",
  "title": "테스트 제목 수정",
  "embedding_updated": false,
  "duration_ms": 450
}
```

### Test 2: Delete API

```bash
curl -X POST "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/delete" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..." \
  -H "Content-Type: application/json" \
  -d '{
    "document_id": "삭제할-문서-ID",
    "confirm": true
  }'
```

**예상 응답**:
```json
{
  "success": true,
  "deleted_document": {
    "id": "삭제할-문서-ID",
    "title": "삭제된 문서"
  },
  "message": "Document deleted successfully. This action cannot be undone.",
  "duration_ms": 320
}
```

### Test 3: List API

```bash
curl -X POST "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/list" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..." \
  -H "Content-Type: application/json" \
  -d '{
    "limit": 5,
    "order_by": "created_at",
    "ascending": false
  }'
```

**예상 응답**:
```json
{
  "success": true,
  "documents": [...],
  "pagination": {
    "limit": 5,
    "offset": 0,
    "count": 5,
    "total_count": 147,
    "has_more": true
  },
  "duration_ms": 280
}
```

### Test 4: OCR API (간단한 이미지)

**주의**: Base64 이미지는 매우 길므로, 실제로는 작은 테스트 이미지를 사용하세요.

```bash
# 파일을 Base64로 변환 (Linux/Mac)
base64 -i test-image.png -o test-image.base64

# API 호출
curl -X POST "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/ocr" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..." \
  -H "Content-Type: application/json" \
  -d "{
    \"images\": \"$(cat test-image.base64)\",
    \"title\": \"OCR 테스트\",
    \"auto_save\": false
  }"
```

**예상 응답**:
```json
{
  "success": true,
  "extracted_text": "추출된 텍스트...",
  "pages": [
    {
      "page": 1,
      "text_length": 234,
      "has_text": true
    }
  ],
  "stats": {
    "total_pages": 1,
    "total_characters": 234,
    "successful_pages": 1
  },
  "duration_ms": 1850
}
```

---

## 🔍 배포 후 로그 확인

### 로그 보기

```bash
# Update Function 로그
supabase functions logs update --tail

# Delete Function 로그
supabase functions logs delete --tail

# List Function 로그
supabase functions logs list --tail

# OCR Function 로그
supabase functions logs ocr --tail
```

### 로그 필터링

```bash
# 에러만 보기
supabase functions logs ocr | grep '"level":"error"'

# 특정 시간대 로그
supabase functions logs update --since=1h
```

---

## 🐛 문제 해결

### 1. 배포 실패

**증상**: `Error: Failed to deploy function`

**해결방법**:
```bash
# Supabase CLI 업데이트
npm update -g supabase

# 프로젝트 재연결
supabase link --project-ref uouhocnkzepzsqdzvunn

# 재배포
supabase functions deploy update --no-verify-jwt
```

### 2. CORS 에러

**증상**: 브라우저에서 `CORS policy` 에러

**해결방법**:
- `_shared/cors.ts` 파일 확인
- `'Access-Control-Allow-Origin': '*'` 설정 확인
- Function 재배포

### 3. Google Vision API 에러 (OCR)

**증상**: `Google Vision API key not configured`

**해결방법**:
```bash
# Secret 확인
supabase secrets list

# Secret 재설정
supabase secrets set GOOGLE_VISION_API_KEY=AIzaSy...

# OCR Function 재배포
supabase functions deploy ocr --no-verify-jwt
```

### 4. OpenAI API 에러

**증상**: `OpenAI API error` (Update/Save에서)

**해결방법**:
```bash
# OpenAI API Key 확인
supabase secrets list | grep OPENAI

# 재설정
supabase secrets set OPENAI_API_KEY=sk-...

# Function 재배포
supabase functions deploy update --no-verify-jwt
```

---

## 📊 성능 모니터링

### Supabase Dashboard에서 확인

1. **Supabase Dashboard** (https://supabase.com/dashboard) 접속
2. 프로젝트 선택: `uouhocnkzepzsqdzvunn`
3. **Edge Functions** 메뉴
4. 각 함수별 통계 확인:
   - 호출 횟수
   - 평균 응답 시간
   - 에러율
   - 최근 로그

### 예상 성능 지표

| Function | 평균 응답 시간 | 비고 |
|----------|--------------|------|
| Search | 2-3초 | OpenAI 임베딩 생성 포함 |
| Save | 2-4초 | 임베딩 + 중복 체크 |
| Update | 1-3초 | 임베딩 재생성 시 더 길어짐 |
| Delete | 200-500ms | Database 삭제만 |
| List | 300-600ms | Database 쿼리 + 태그 로딩 |
| OCR | 2-5초/페이지 | Google Vision API 의존 |

---

## 💰 예상 비용 업데이트

### 무료 한도

| 항목 | 무료 한도 |
|-----|----------|
| Supabase Edge Functions | 500,000 호출/월 |
| OpenAI Embeddings | 없음 (종량제) |
| Google Vision OCR | 1,000 requests/월 |

### 예상 월 비용 (중간 사용)

**가정**: 100건 저장 + 500회 검색 + 20회 업데이트 + 10회 OCR

| 항목 | 계산 | 비용 |
|-----|------|------|
| OpenAI Embeddings (Save) | 100건 × ~$0.001 | $0.10 |
| OpenAI Embeddings (Search) | 500회 × ~$0.0002 | $0.10 |
| OpenAI Embeddings (Update) | 20회 × ~$0.001 | $0.02 |
| Google Vision OCR | 10회 (무료 한도 내) | $0 |
| Supabase Edge Functions | 630회 (무료 한도 내) | $0 |
| **총계** | | **$0.22/월** |

---

## ✅ 배포 완료 체크리스트

배포 후 다음 항목들을 확인하세요:

- [ ] 모든 4개 Functions이 `active` 상태
- [ ] Update API 테스트 성공
- [ ] Delete API 테스트 성공
- [ ] List API 테스트 성공
- [ ] OCR API 테스트 성공 (Google Vision API Key 등록 후)
- [ ] 로그에 에러 없음
- [ ] DEPLOYED_API_GUIDE.md 확인
- [ ] CLAUDE_WEB_INSTRUCTIONS.md 업데이트 확인
- [ ] 웹 AI (Claude.ai/ChatGPT)에서 테스트

---

## 🎓 다음 단계

1. **웹 AI 테스트**: CLAUDE_WEB_INSTRUCTIONS.md를 Claude.ai에 제공하고 새 명령어 테스트
2. **문서 업데이트**: README_WEB.md 확인
3. **성능 모니터링**: Supabase Dashboard에서 사용량 확인
4. **보안 강화** (선택): JWT 검증, Rate Limiting 구현

---

**🎉 배포 완료!** 모든 SBDB 기능이 이제 웹에서 사용 가능합니다!
